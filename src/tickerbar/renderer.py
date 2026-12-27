"""Broadcast and museum-grade frame renderer for all 6 tickerbar themes."""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from tickerbar.fonts import load_font, measure_text
from tickerbar.models import ChapterMarker, TickerConfig, TickerItem
from tickerbar.strip import (
    HorizontalStrip,
    apply_horizontal_edge_fade,
    build_ticker_strip,
    parse_hex_color,
)
from tickerbar.themes import (
    RGBA,
    ThemeSpec,
    default_chapters_for_theme,
    default_items_for_theme,
    get_theme,
)


def _format_timecode(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def _make_vertical_gradient(width: int, height: int, top: RGBA, bottom: RGBA) -> Image.Image:
    t = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    c0 = np.array(top, dtype=np.float32)[None, None, :]
    c1 = np.array(bottom, dtype=np.float32)[None, None, :]
    col = np.clip(c0 * (1.0 - t) + c1 * t, 0, 255).astype(np.uint8)
    grid = np.broadcast_to(col, (height, width, 4)).copy()
    return Image.fromarray(grid, mode="RGBA")


def _draw_text_y(
    draw: ImageDraw.ImageDraw,
    x: float,
    cy: float,
    text: str,
    font,
    fill: RGBA,
) -> int:
    bbox = font.getbbox(text)
    tw = int(bbox[2] - bbox[0])
    th = int(bbox[3] - bbox[1])
    y = cy - th / 2.0 - bbox[1]
    draw.text((x - bbox[0], y), text, font=font, fill=fill)
    return tw


def _fit_label(text: str, font, width: int) -> str:
    """Shorten a display label while leaving the source title intact."""
    if measure_text(text, font)[0] <= width:
        return text
    if measure_text("…", font)[0] > width:
        return ""
    lo, hi = 0, len(text)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if measure_text(text[:mid] + "…", font)[0] <= width:
            lo = mid
        else:
            hi = mid
    return text[:lo] + "…"


def _chapter_segments(
    chapters: list[ChapterMarker], left: int, right: int, gap: int, scale: int,
) -> list[tuple[float, float]]:
    """Map absolute chapter times onto a bounded rail, leaving time gaps visible."""
    start = chapters[0].start_sec
    total = chapters[-1].end_sec - start
    previous_end = start
    for chapter in chapters:
        if not (math.isfinite(total) and previous_end <= chapter.start_sec < chapter.end_sec):
            raise ValueError("Chapter times must be finite, increasing and non-overlapping")
        previous_end = chapter.end_sec

    # Share the space left after reserving a pixel per chapter and at most
    # one quarter of the rail for separators. Subpixel segments may coalesce.
    count = len(chapters)
    span = right - left
    gap = min(gap, span // (4 * count))
    available = span - gap * (count - 1)
    minimum = min(scale, available / count)
    remaining = max(0.0, available - minimum * count)
    segments = []
    for i, chapter in enumerate(chapters):
        offset = left + i * (minimum + gap)
        x0 = offset + (chapter.start_sec - start) / total * remaining
        x1 = offset + minimum + (chapter.end_sec - start) / total * remaining
        segments.append((x0, min(right, x1)))
    return segments


def _rounded_mask(width: int, height: int, radius: int) -> Image.Image:
    scale = 2
    m = Image.new("L", (width * scale, height * scale), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([0, 0, width * scale - 1, height * scale - 1], radius=radius * scale, fill=255)
    return m.resize((width, height), Image.Resampling.LANCZOS)


class TickerRenderer:
    """Stateful high-speed renderer caching pre-built strips and background chrome."""

    def __init__(self, config: TickerConfig) -> None:
        self.config = config
        self.theme: ThemeSpec = get_theme(config.theme)
        self.items: list[TickerItem] = (
            list(config.items) if config.items else default_items_for_theme(config.theme)
        )
        self.chapters: list[ChapterMarker] = (
            list(config.chapters) if config.chapters else default_chapters_for_theme(config.theme)
        )
        self.bar_w = config.width - 2 * config.margin_x
        self.bar_h = config.height
        self._strip: HorizontalStrip | None = None
        self._viewport_bounds: tuple[int, int] = (0, self.bar_w)

        if self.theme.mode in ("scroll", "scorebug"):
            left_w, right_w = self._compute_chrome_widths()
            vp_w = max(120, self.bar_w - left_w - right_w)
            self._viewport_bounds = (left_w, self.bar_w - right_w)
            self._strip = build_ticker_strip(self.items, self.theme, self.bar_h, vp_w)

    def _badge_label(self) -> str:
        return self.config.badge_text or self.theme.default_badge

    def _sub_badge_label(self) -> str:
        return self.config.sub_badge or self.theme.default_sub_badge

    def _clock_label(self, t: float) -> str:
        if self.config.clock_text:
            return self.config.clock_text
        if self.theme.id == "bloomberg-tape":
            # Tick seconds live from default 16:42:08
            base = 16 * 3600 + 42 * 60 + 8 + int(t)
            hh = (base // 3600) % 24
            mm = (base // 60) % 60
            ss = base % 60
            return f"{hh:02d}:{mm:02d}:{ss:02d} EST"
        return self.theme.default_clock

    def _compute_chrome_widths(self) -> tuple[int, int]:
        h = self.bar_h
        badge = self._badge_label()
        sub = self._sub_badge_label()
        f_badge = load_font(self.theme.font_badge, max(13, int(h * 0.27)), badge)
        f_sub = load_font("mono-bold", max(10, int(h * 0.16)), sub)
        bw = measure_text(badge.upper(), f_badge)[0]
        sw = measure_text(sub.upper(), f_sub)[0] if sub else 0

        if self.theme.id == "minimal-dark":
            left_w = max(130, bw + 56)
        elif self.theme.id == "sport-scorebug":
            left_w = max(175, max(bw, sw) + 64)
        else:
            left_w = max(165, max(bw, sw) + 68)

        right_w = 0
        if self.config.show_clock:
            clk = self._clock_label(0.0)
            f_clk = load_font("mono-medium", max(12, int(h * 0.22)), clk)
            cw = measure_text(clk, f_clk)[0]
            right_w = max(135, cw + 46)
        return (left_w, right_w)

    def _progress_at(self, t: float) -> float:
        if self.config.progress is not None and not self.config.animate_progress:
            return float(np.clip(self.config.progress, 0.0, 1.0))
        if self.config.progress is not None and self.config.duration <= 0.001:
            return float(np.clip(self.config.progress, 0.0, 1.0))
        if self.config.progress is not None and t == 0.0:
            return float(np.clip(self.config.progress, 0.0, 1.0))
        frac = min(1.0, max(0.0, t / max(0.001, self.config.duration)))
        # Smooth ease-in-out slightly for natural broadcast pacing
        val = self.config.progress_start + (self.config.progress_end - self.config.progress_start) * frac
        return float(np.clip(val, 0.0, 1.0))

    def render_bar(self, t: float = 0.0) -> Image.Image:
        """Render just the ticker bar itself as an RGBA image of size (bar_w, bar_h)."""
        if self.theme.mode == "timeline":
            return self._render_history_chronicle(t)
        if self.theme.mode == "chapters":
            return self._render_chapter_progress(t)
        return self._render_scrolling_bar(t)

    def render_frame(self, t: float = 0.0) -> Image.Image:
        """Render a full output frame at time t (seconds)."""
        bar = self.render_bar(t)
        out_w = self.config.width
        out_h = self.config.output_height

        if self.config.transparent:
            canvas = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
        else:
            bg_rgba = parse_hex_color(self.config.bg_color, 255)
            canvas = Image.new("RGBA", (out_w, out_h), bg_rgba)

        x = self.config.margin_x
        if self.config.position == "top":
            y = self.config.margin_y
        elif self.config.position == "bottom":
            y = max(0, out_h - self.bar_h - self.config.margin_y)
        else:
            y = max(0, (out_h - self.bar_h) // 2)

        # Subtle soft drop shadow if canvas has room around the bar
        if out_h > self.bar_h + 6:
            shadow_alpha = bar.split()[3].point(lambda a: int(a * 0.35))
            shadow = Image.new("RGBA", bar.size, (0, 0, 0, 0))
            shadow.putalpha(shadow_alpha)
            shadow = shadow.filter(ImageFilter.GaussianBlur(radius=6))
            canvas.alpha_composite(shadow, (x, min(out_h - self.bar_h, y + 4)))

        canvas.alpha_composite(bar, (x, y))
        return canvas

    # ------------------------------------------------------------------
    # Scroll & Scorebug modes: bloomberg-tape, broadcast-news, sport-scorebug, minimal-dark
    # ------------------------------------------------------------------
    def _render_scrolling_bar(self, t: float) -> Image.Image:
        w, h = self.bar_w, self.bar_h
        theme = self.theme
        bar = _make_vertical_gradient(w, h, theme.bg_top, theme.bg_bottom)
        draw = ImageDraw.Draw(bar)

        # Subtle top glass sheen (top 40% slight luminosity)
        sheen_h = max(1, int(h * 0.38))
        sheen = _make_vertical_gradient(w, sheen_h, (255, 255, 255, 14), (255, 255, 255, 0))
        bar.alpha_composite(sheen, (0, 0))

        # Top & bottom broadcast hairline rails
        if theme.id == "bloomberg-tape":
            draw.rectangle([0, 0, w, 2], fill=theme.accent)
            draw.rectangle([0, h - 1, w, h], fill=(255, 255, 255, 26))
        elif theme.id == "broadcast-news":
            draw.rectangle([0, 0, w, 3], fill=theme.accent)
            draw.rectangle([0, h - 2, w, h], fill=(255, 255, 255, 24))
        elif theme.id == "sport-scorebug":
            draw.rectangle([0, 0, w, 2], fill=theme.accent)
            draw.rectangle([0, h - 2, w, h], fill=(34, 211, 238, 70))
        else:
            draw.rectangle([0, 0, w, 1], fill=(255, 255, 255, 38))
            draw.rectangle([0, h - 1, w, h], fill=(255, 255, 255, 18))

        # Composite smoothly scrolling ticker strip inside viewport bounds
        vp_x0, vp_x1 = self._viewport_bounds
        vp_w = vp_x1 - vp_x0
        if self._strip is not None and vp_w > 0:
            speed = self.config.scroll_speed if self.config.scroll_speed >= 0 else theme.default_speed
            slice_img = self._strip.sample(t * speed)
            fade_px = min(52, vp_w // 7)
            slice_img = apply_horizontal_edge_fade(slice_img, fade_px, fade_px if self.config.show_clock else 20)
            bar.alpha_composite(slice_img, (vp_x0, 0))

        # Left pinned masthead badge
        self._draw_left_badge(bar, vp_x0, t)

        # Right pinned clock chip
        if self.config.show_clock and vp_x1 < w:
            self._draw_right_clock(bar, vp_x1, w, t)

        # Animated alert flash / diagonal specular wipe for broadcast-news
        if theme.id == "broadcast-news" and self.config.alert_flash:
            self._apply_alert_wipe(bar, t)

        # Minimal-dark subtle rounded corners if margins exist
        if theme.id == "minimal-dark" and (self.config.margin_x > 0 or self.config.margin_y > 0):
            mask = _rounded_mask(w, h, radius=min(14, h // 4))
            r, g, b, a = bar.split()
            a = Image.fromarray(
                (np.array(a, dtype=np.float32) * (np.array(mask, dtype=np.float32) / 255.0)).astype(np.uint8)
            )
            bar = Image.merge("RGBA", (r, g, b, a))

        return bar

    def _draw_left_badge(self, bar: Image.Image, left_w: int, t: float) -> None:
        h = self.bar_h
        theme = self.theme
        badge = self._badge_label().upper()
        sub = self._sub_badge_label().upper()
        scale = 2
        overlay = Image.new("RGBA", (left_w * scale + 40, h * scale), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        sw = left_w * scale
        sh = h * scale

        pulse = 0.5 + 0.5 * math.sin(t * math.pi * 2.5)

        if theme.id == "bloomberg-tape":
            d.rectangle([0, 0, sw - 10, sh], fill=(20, 25, 35, 255))
            d.rectangle([0, 0, 8 * scale, sh], fill=theme.accent)
            d.line([(sw - 10, 0), (sw - 10, sh)], fill=(245, 158, 11, 140), width=scale)

            f_b = load_font(theme.font_badge, max(14, int(h * 0.29)) * scale, badge)
            f_s = load_font("mono-bold", max(10, int(h * 0.16)) * scale, sub)
            _draw_text_y(d, 22 * scale, sh * 0.36, badge, f_b, theme.accent)
            # Pulsing live indicator + sub-badge
            dot_r = 3.8 * scale
            dot_alpha = int(155 + 100 * pulse)
            d.ellipse(
                [22 * scale, sh * 0.70 - dot_r, 22 * scale + 2 * dot_r, sh * 0.70 + dot_r],
                fill=(16, 185, 129, dot_alpha),
            )
            _draw_text_y(d, 34 * scale, sh * 0.70, sub, f_s, (186, 198, 214, 255))

        elif theme.id == "broadcast-news":
            skew = int(16 * scale)
            # Crimson beveled breaking block
            poly = [(0, 0), (sw, 0), (sw - skew, sh), (0, sh)]
            d.polygon(poly, fill=theme.badge_bg)
            # Bright specular top edge
            d.rectangle([0, 0, sw, 4 * scale], fill=(252, 165, 165, 140))
            # Accent diagonal white hairline
            d.line([(sw - 3, 0), (sw - skew - 3, sh)], fill=(255, 255, 255, 180), width=2 * scale)

            f_b = load_font(theme.font_badge, max(15, int(h * 0.30)) * scale, badge)
            f_s = load_font("mono-bold", max(10, int(h * 0.155)) * scale, sub)
            _draw_text_y(d, 20 * scale, sh * 0.37, badge, f_b, theme.badge_text)
            # Pulsing white/yellow live dot
            dot_r = 4.0 * scale
            dot_c = (255, 255, 255, int(130 + 125 * pulse))
            d.ellipse(
                [20 * scale, sh * 0.71 - dot_r, 20 * scale + 2 * dot_r, sh * 0.71 + dot_r],
                fill=dot_c,
            )
            _draw_text_y(d, 33 * scale, sh * 0.71, sub, f_s, (254, 226, 226, 255))

        elif theme.id == "sport-scorebug":
            skew = int(14 * scale)
            poly = [(0, 0), (sw, 0), (sw - skew, sh), (0, sh)]
            d.polygon(poly, fill=(18, 25, 38, 255))
            # Dual electric cyan + neon lime diagonal stripes
            stripe_w = 8 * scale
            d.polygon(
                [(0, 0), (stripe_w + 4 * scale, 0), (stripe_w, sh), (0, sh)],
                fill=theme.accent,
            )
            d.polygon(
                [
                    (sw - 6 * scale, 0),
                    (sw, 0),
                    (sw - skew, sh),
                    (sw - skew - 6 * scale, sh),
                ],
                fill=theme.accent_secondary,
            )
            f_b = load_font(theme.font_badge, max(15, int(h * 0.31)) * scale, badge)
            f_s = load_font("mono-bold", max(10, int(h * 0.16)) * scale, sub)
            _draw_text_y(d, 22 * scale, sh * 0.37, badge, f_b, (255, 255, 255, 255))
            _draw_text_y(d, 22 * scale, sh * 0.72, sub, f_s, theme.accent_secondary)

        else:  # minimal-dark
            d.rectangle([0, 0, sw - 8, sh], fill=(22, 25, 33, 245))
            d.line([(sw - 8, sh * 0.22), (sw - 8, sh * 0.78)], fill=(255, 255, 255, 38), width=scale)
            dot_r = 4.0 * scale
            d.ellipse(
                [20 * scale, sh * 0.5 - dot_r, 20 * scale + 2 * dot_r, sh * 0.5 + dot_r],
                fill=theme.accent,
            )
            f_b = load_font(theme.font_badge, max(12, int(h * 0.22)) * scale, badge)
            _draw_text_y(d, 35 * scale, sh * 0.5, badge, f_b, theme.badge_text)

        down = overlay.resize((left_w + 20, h), Image.Resampling.LANCZOS)
        bar.alpha_composite(down, (0, 0))

    def _draw_right_clock(self, bar: Image.Image, x0: int, w: int, t: float) -> None:
        h = self.bar_h
        theme = self.theme
        rw = w - x0
        clk = self._clock_label(t)
        scale = 2
        overlay = Image.new("RGBA", (rw * scale, h * scale), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        srw = rw * scale
        sh = h * scale

        if theme.id == "sport-scorebug":
            skew = int(12 * scale)
            d.polygon([(skew, 0), (srw, 0), (srw, sh), (0, sh)], fill=(22, 29, 43, 255))
            d.line([(skew, 0), (0, sh)], fill=(34, 211, 238, 130), width=2 * scale)
        elif theme.id == "minimal-dark":
            d.rectangle([0, 0, srw, sh], fill=(20, 23, 30, 240))
            d.line([(0, sh * 0.22), (0, sh * 0.78)], fill=(255, 255, 255, 34), width=scale)
        else:
            d.rectangle([0, 0, srw, sh], fill=(14, 18, 28, 252))
            d.line([(0, 0), (0, sh)], fill=(255, 255, 255, 36), width=scale)

        f_clk = load_font("mono-bold", max(12, int(h * 0.21)) * scale, clk)
        tw = measure_text(clk, f_clk)[0]
        fg = theme.accent if theme.id == "bloomberg-tape" else theme.text_primary
        if theme.id == "minimal-dark":
            fg = theme.text_muted
        _draw_text_y(d, (srw - tw) / 2.0, sh * 0.5, clk, f_clk, fg)

        down = overlay.resize((rw, h), Image.Resampling.LANCZOS)
        bar.alpha_composite(down, (x0, 0))

    def _apply_alert_wipe(self, bar: Image.Image, t: float) -> None:
        """Render a crisp broadcast diagonal alert specular wipe across the bar periodically."""
        interval = max(1.5, self.config.alert_interval)
        phase = t % interval
        wipe_dur = 0.65
        if phase > wipe_dur:
            return
        u = phase / wipe_dur
        w, h = bar.size
        wipe = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(wipe)
        cx = -160 + (w + 320) * u
        band = 110
        skew = 42
        alpha = int(72 * math.sin(u * math.pi))
        d.polygon(
            [
                (cx - band, 0),
                (cx + band, 0),
                (cx + band - skew, h),
                (cx - band - skew, h),
            ],
            fill=(255, 80, 80, alpha),
        )
        d.polygon(
            [
                (cx - 24, 0),
                (cx + 24, 0),
                (cx + 24 - skew, h),
                (cx - 24 - skew, h),
            ],
            fill=(255, 255, 255, int(alpha * 0.85)),
        )
        wipe = wipe.filter(ImageFilter.GaussianBlur(radius=10))
        bar.alpha_composite(wipe, (0, 0))

    # ------------------------------------------------------------------
    # Mode 3: history-chronicle (Museum documentary timeline ribbon)
    # ------------------------------------------------------------------
    def _render_history_chronicle(self, t: float) -> Image.Image:
        w, h = self.bar_w, self.bar_h
        theme = self.theme
        scale = 2
        sw, sh = w * scale, h * scale

        bar = _make_vertical_gradient(w, h, theme.bg_top, theme.bg_bottom)
        overlay = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)

        gold = theme.accent
        gold_bright = theme.accent_secondary
        gold_dim = (128, 106, 68, 175)

        # Double archival hairline top & bottom rules
        d.rectangle([0, 0, sw, 2 * scale], fill=gold)
        d.rectangle([0, 5 * scale, sw, 6 * scale], fill=(209, 171, 98, 70))
        d.rectangle([0, sh - 2 * scale, sw, sh], fill=(209, 171, 98, 150))

        progress = self._progress_at(t)
        chapters = self.chapters
        active_ch = chapters[0] if chapters else ChapterMarker("Era", 0, 100)
        n_ch = len(chapters)
        for idx_ch, ch in enumerate(chapters):
            m_frac = idx_ch / max(1, n_ch - 1) if n_ch > 1 else 0.5
            if progress >= m_frac - 0.01:
                active_ch = ch

        left_w = max(230, int(w * 0.19)) * scale
        right_w = max(200, int(w * 0.165)) * scale
        pad_x = 46 * scale
        tx0 = left_w + pad_x
        tx1 = sw - right_w - pad_x
        cur_year = active_ch.year or f"{int(progress * 100)}%"
        track_h = max(4, int(h * 0.055)) * scale
        compact = tx1 - tx0 < max(100, (n_ch - 1) * 80) * scale
        if compact:
            # Keep the active milestone and the full rail when side panels
            # would overlap the chapter labels or invert the track bounds.
            tx0, tx1 = 18 * scale, sw - 18 * scale
            track_y = sh * 0.70
            title = active_ch.title
            font_size = max(12, min(24, int(h * 0.22))) * scale
            year_font = load_font("mono-bold", font_size, cur_year)
            title_font = load_font("serif-bold", font_size, title)
            year = _fit_label(cur_year, year_font, (tx1 - tx0) // 3)
            year_x = tx1 - measure_text(year, year_font)[0]
            title = _fit_label(title, title_font, year_x - tx0 - 12 * scale)
            _draw_text_y(d, tx0, sh * 0.32, title, title_font, theme.text_primary)
            _draw_text_y(d, year_x, sh * 0.32, year, year_font, gold_bright)
        else:
            track_y = sh * 0.50
            # Left archival cartouche
            d.rectangle([0, 2 * scale, left_w, sh - 2 * scale], fill=(29, 23, 17, 250))
            d.line([(left_w, 12 * scale), (left_w, sh - 12 * scale)], fill=(209, 171, 98, 130), width=scale)

            badge = self._badge_label().upper()
            sub = self._sub_badge_label().upper()
            f_era = load_font("serif-bold", max(14, int(h * 0.215)) * scale, badge)
            f_sub = load_font("mono-medium", max(10, int(h * 0.135)) * scale, sub)
            _draw_text_y(d, 24 * scale, sh * 0.36, badge, f_era, gold_bright)
            _draw_text_y(d, 24 * scale, sh * 0.68, sub, f_sub, theme.text_muted)

            # Right active milestone readout
            rx0 = sw - right_w
            d.rectangle([rx0, 2 * scale, sw, sh - 2 * scale], fill=(26, 21, 16, 248))
            d.line([(rx0, 12 * scale), (rx0, sh - 12 * scale)], fill=(209, 171, 98, 110), width=scale)

            cur_era = (active_ch.era or active_ch.title).upper()
            f_ry = load_font("serif-bold", max(15, int(h * 0.24)) * scale, cur_year)
            f_re = load_font("mono-medium", max(10, int(h * 0.13)) * scale, cur_era)
            _draw_text_y(d, rx0 + 22 * scale, sh * 0.37, cur_year, f_ry, gold_bright)
            _draw_text_y(d, rx0 + 22 * scale, sh * 0.69, cur_era, f_re, theme.text_muted)

        track_w = tx1 - tx0
        # Track trough
        d.rounded_rectangle(
            [tx0, track_y - track_h / 2, tx1, track_y + track_h / 2],
            radius=track_h // 2,
            fill=(56, 46, 35, 230),
        )

        # Minor archival graduation ticks along track
        num_ticks = 40
        for i in range(num_ticks + 1):
            gx = tx0 + track_w * (i / num_ticks)
            tick_h = (6 if i % 5 == 0 else 3) * scale
            d.line(
                [(gx, track_y - track_h / 2 - tick_h), (gx, track_y - track_h / 2)],
                fill=(209, 171, 98, 65 if i % 5 == 0 else 30),
                width=scale,
            )

        # Gold-leaf animated progress fill
        fill_x = tx0 + track_w * progress
        if fill_x > tx0 + 2:
            d.rounded_rectangle(
                [tx0, track_y - track_h / 2, fill_x, track_y + track_h / 2],
                radius=track_h // 2,
                fill=gold,
            )
            d.line(
                [(tx0 + 2, track_y - track_h / 2 + scale), (fill_x - 2, track_y - track_h / 2 + scale)],
                fill=gold_bright,
                width=scale,
            )

        # Milestone diamond nodes + year (above) + title (below)
        f_yr = load_font("mono-bold", max(11, int(h * 0.14)) * scale)
        f_title = load_font("serif-semibold", max(11, int(h * 0.145)) * scale)

        n = len(chapters)
        for idx, ch in enumerate(chapters):
            frac = idx / max(1, n - 1) if n > 1 else 0.5
            mx = tx0 + track_w * frac
            passed = progress >= frac - 0.005
            is_active = ch is active_ch

            r = (8.5 if is_active else 6.0) * scale
            node_fill = gold_bright if is_active else (gold if passed else (42, 34, 26, 255))
            node_out = gold_bright if passed else gold_dim
            pts = [(mx, track_y - r), (mx + r, track_y), (mx, track_y + r), (mx - r, track_y)]
            d.polygon(pts, fill=node_fill, outline=node_out)

            if compact:
                continue

            # Year above
            yr_text = ch.year or _format_timecode(ch.start_sec)
            yw = measure_text(yr_text, f_yr)[0]
            yr_c = gold_bright if is_active else (theme.text_primary if passed else theme.text_muted)
            _draw_text_y(d, mx - yw / 2.0, sh * 0.21, yr_text, f_yr, yr_c)

            # Milestone title below
            ttl = ch.title
            tw = measure_text(ttl, f_title)[0]
            ttl_c = theme.text_primary if is_active else (theme.text_primary if passed else theme.text_muted)
            _draw_text_y(d, mx - tw / 2.0, sh * 0.78, ttl, f_title, ttl_c)

        # Glowing playhead diamond on top of track
        pr = 7.5 * scale
        glow_r = 13 * scale
        d.ellipse(
            [fill_x - glow_r, track_y - glow_r, fill_x + glow_r, track_y + glow_r],
            fill=(240, 216, 160, 58),
        )
        d.polygon(
            [
                (fill_x, track_y - pr),
                (fill_x + pr, track_y),
                (fill_x, track_y + pr),
                (fill_x - pr, track_y),
            ],
            fill=(255, 248, 225, 255),
            outline=gold,
        )

        down = overlay.resize((w, h), Image.Resampling.LANCZOS)
        bar.alpha_composite(down, (0, 0))
        return bar

    # ------------------------------------------------------------------
    # Mode 4: chapter-progress (YouTube segmented chapter progress bar)
    # ------------------------------------------------------------------
    def _render_chapter_progress(self, t: float) -> Image.Image:
        w, h = self.bar_w, self.bar_h
        theme = self.theme
        scale = 2
        sw, sh = w * scale, h * scale

        bar = _make_vertical_gradient(w, h, theme.bg_top, theme.bg_bottom)
        overlay = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)

        # Subtle top luminous border
        d.rectangle([0, 0, sw, scale], fill=(255, 255, 255, 42))
        d.rectangle([0, sh - scale, sw, sh], fill=(255, 255, 255, 20))

        chapters = self.chapters or default_chapters_for_theme("chapter-progress")
        start_total = chapters[0].start_sec
        pad_x = int(max(24, w * 0.022)) * scale
        gap = max(5, int(w * 0.0045)) * scale
        segments = _chapter_segments(chapters, pad_x, sw - pad_x, gap, scale)
        total_dur = chapters[-1].end_sec - start_total
        progress = self._progress_at(t)
        cur_sec = start_total + progress * total_dur

        # Compare fractions directly. Multiplication can move an exact cut
        # such as 29% of 100 seconds just before the next chapter.
        active_idx = max(
            i for i, ch in enumerate(chapters)
            if (ch.start_sec - start_total) / total_dur <= progress
        )
        active_ch = chapters[active_idx]
        top_cy = sh * 0.31

        # Left chapter index pill: CH 03 / 05
        pill_txt = f"CH {active_idx + 1:02d} / {len(chapters):02d}"
        f_pill = load_font("mono-bold", max(11, int(h * 0.165)) * scale, pill_txt)
        pw = measure_text(pill_txt, f_pill)[0] + 22 * scale
        ph = int(h * 0.28) * scale
        d.rounded_rectangle(
            [pad_x, top_cy - ph / 2, pad_x + pw, top_cy + ph / 2],
            radius=int(ph * 0.32),
            fill=(56, 189, 248, 36),
            outline=(56, 189, 248, 145),
            width=scale,
        )
        _draw_text_y(
            d,
            pad_x + (pw - measure_text(pill_txt, f_pill)[0]) / 2,
            top_cy,
            pill_txt,
            f_pill,
            (125, 211, 252, 255),
        )

        # Reserve the timecode before fitting the chapter title.
        tc_text = f"{_format_timecode(cur_sec - start_total)} / {_format_timecode(total_dur)}"
        f_tc = load_font("mono-bold", max(12, int(h * 0.185)) * scale, tc_text)
        tcw = measure_text(tc_text, f_tc)[0]
        title_x = pad_x + pw + 16 * scale
        title_right = sw - pad_x
        if title_right - tcw - title_x >= 48 * scale:
            _draw_text_y(d, title_right - tcw, top_cy, tc_text, f_tc, theme.text_muted)
            title_right -= tcw + 12 * scale
        f_title = load_font("display-bold", max(14, int(h * 0.22)) * scale, active_ch.title)
        title = _fit_label(active_ch.title, f_title, title_right - title_x)
        _draw_text_y(d, title_x, top_cy, title, f_title, theme.text_primary)

        # Segmented progress bar rail
        rail_y = sh * 0.64
        rail_h = max(8, int(h * 0.115)) * scale
        f_seg = load_font("sans-medium", max(10, int(h * 0.125)) * scale)

        for i, ch in enumerate(chapters):
            seg_x0, seg_x1 = segments[i]
            rail_r = min(rail_h / 2, (seg_x1 - seg_x0) / 2)
            # Base segment trough
            base_fill = (34, 44, 62, 240) if i != active_idx else (42, 56, 80, 255)
            d.rounded_rectangle(
                [seg_x0, rail_y - rail_h / 2, seg_x1, rail_y + rail_h / 2],
                radius=rail_r,
                fill=base_fill,
            )

            # Segment progress fill
            if i < active_idx:
                d.rounded_rectangle(
                    [seg_x0, rail_y - rail_h / 2, seg_x1, rail_y + rail_h / 2],
                    radius=rail_r,
                    fill=(56, 189, 248, 220),
                )
            elif i == active_idx:
                local_p = float(np.clip((cur_sec - ch.start_sec) / (ch.end_sec - ch.start_sec), 0.0, 1.0))
                fill_x1 = seg_x0 + (seg_x1 - seg_x0) * local_p
                if fill_x1 > seg_x0:
                    d.rounded_rectangle(
                        [seg_x0, rail_y - rail_h / 2, fill_x1, rail_y + rail_h / 2],
                        radius=min(rail_r, (fill_x1 - seg_x0) / 2),
                        fill=(56, 189, 248, 255),
                    )
                    # Luminous playhead orb
                    orb_r = rail_h * 0.72
                    d.ellipse(
                        [fill_x1 - orb_r * 1.7, rail_y - orb_r * 1.7, fill_x1 + orb_r * 1.7, rail_y + orb_r * 1.7],
                        fill=(56, 189, 248, 70),
                    )
                    d.ellipse(
                        [fill_x1 - orb_r, rail_y - orb_r, fill_x1 + orb_r, rail_y + orb_r],
                        fill=(240, 249, 255, 255),
                        outline=(56, 189, 248, 255),
                        width=scale,
                    )

            # Subtle chapter label under each segment (if wide enough)
            short_lbl = ch.title.split("  ")[-1]
            lw = measure_text(short_lbl, f_seg)[0]
            if lw < (seg_x1 - seg_x0) - 8 * scale:
                lbl_c = (186, 230, 253, 255) if i == active_idx else (120, 136, 158, 210)
                _draw_text_y(d, seg_x0 + 2 * scale, sh * 0.86, short_lbl, f_seg, lbl_c)

        down = overlay.resize((w, h), Image.Resampling.LANCZOS)
        bar.alpha_composite(down, (0, 0))
        return bar


def render_frame(config: TickerConfig, t: float = 0.0) -> Image.Image:
    """Convenience one-shot helper to render a single frame at time t (seconds)."""
    return TickerRenderer(config).render_frame(t)
