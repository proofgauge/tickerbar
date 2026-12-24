"""Seamless sub-pixel horizontal ticker strip builder and viewport sampler."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from tickerbar.fonts import load_font, measure_text
from tickerbar.models import TickerItem
from tickerbar.themes import RGBA, ThemeSpec


def parse_hex_color(hex_color: str, alpha: int = 255) -> RGBA:
    """Parse '#RRGGBB' or '#RRGGBBAA' into an RGBA tuple."""
    s = hex_color.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) == 6:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), alpha)
    if len(s) == 8:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), int(s[6:8], 16))
    return (245, 158, 11, alpha)


def _draw_triangle(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    size: float,
    direction: str,
    color: RGBA,
) -> None:
    half = size * 0.52
    h = size * 0.44
    if direction == "up":
        pts = [(cx, cy - h), (cx - half, cy + h), (cx + half, cy + h)]
    else:
        pts = [(cx, cy + h), (cx - half, cy - h), (cx + half, cy - h)]
    draw.polygon(pts, fill=color)


def _draw_diamond(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    radius: float,
    color: RGBA,
) -> None:
    pts = [
        (cx, cy - radius),
        (cx + radius, cy),
        (cx, cy + radius),
        (cx - radius, cy),
    ]
    draw.polygon(pts, fill=color)


def _draw_text_centered_y(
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


class HorizontalStrip:
    """Pre-rendered seamless tileable horizontal ticker strip with sub-pixel scrolling."""

    def __init__(self, tile: Image.Image, viewport_width: int) -> None:
        self.tile = tile
        self.tile_width = max(1, tile.width)
        self.height = tile.height
        self.viewport_width = max(1, viewport_width)
        # Repeat tile enough times so any [offset, offset + viewport_width + 2] fits cleanly.
        repeats = max(2, (self.viewport_width // self.tile_width) + 3)
        self._canvas = Image.new("RGBA", (self.tile_width * repeats, self.height), (0, 0, 0, 0))
        for i in range(repeats):
            self._canvas.paste(self.tile, (i * self.tile_width, 0))

    def sample(self, offset_px: float) -> Image.Image:
        """Extract a viewport-wide slice at an arbitrary sub-pixel offset."""
        wrapped = float(offset_px) % self.tile_width
        return self._canvas.transform(
            (self.viewport_width, self.height),
            Image.Transform.AFFINE,
            (1.0, 0.0, wrapped, 0.0, 1.0, 0.0),
            resample=Image.Resampling.BICUBIC,
        )


def build_ticker_strip(
    items: list[TickerItem],
    theme: ThemeSpec,
    bar_height: int,
    viewport_width: int,
) -> HorizontalStrip:
    """Render all items onto a 2x-supersampled seamless tile strip and downsample cleanly."""
    scale = 2
    sh = bar_height * scale
    cy = sh / 2.0

    # Typography sizes proportional to bar height
    label_sz = max(16, int(round(bar_height * 0.27))) * scale
    value_sz = max(15, int(round(bar_height * 0.26))) * scale
    delta_sz = max(13, int(round(bar_height * 0.21))) * scale
    cat_sz = max(11, int(round(bar_height * 0.175))) * scale

    if theme.id == "broadcast-news":
        label_sz = max(16, int(round(bar_height * 0.265))) * scale
    elif theme.id == "sport-scorebug":
        label_sz = max(18, int(round(bar_height * 0.30))) * scale
        value_sz = max(17, int(round(bar_height * 0.28))) * scale
    elif theme.id == "minimal-dark":
        label_sz = max(14, int(round(bar_height * 0.235))) * scale
        value_sz = max(13, int(round(bar_height * 0.21))) * scale

    gap_sm = int(round(bar_height * 0.13)) * scale
    item_pad = int(round(bar_height * 0.48)) * scale

    # First pass: measure total strip width
    segments: list[dict] = []
    total_w = 0
    for item in items:
        f_label = load_font(theme.font_label, label_sz, item.label)
        f_value = load_font(theme.font_value, value_sz, item.value)
        f_delta = load_font("mono-bold", delta_sz, item.delta)
        f_cat = load_font(theme.font_badge, cat_sz, item.category)

        cat_w = measure_text(item.category.upper(), f_cat)[0] if item.category else 0
        cat_pill_w = (cat_w + int(18 * scale)) if item.category else 0
        lbl_w = measure_text(item.label, f_label)[0] if item.label else 0
        val_w = measure_text(item.value, f_value)[0] if item.value else 0
        dlt_w = measure_text(item.delta, f_delta)[0] if item.delta else 0
        tri_w = int(delta_sz * 0.65) if (item.delta and item.direction in ("up", "down")) else 0
        dlt_pill_w = (dlt_w + tri_w + (gap_sm // 2 if tri_w else 0) + int(18 * scale)) if item.delta else 0

        w = 0
        if cat_pill_w:
            w += cat_pill_w + gap_sm
        if lbl_w:
            w += lbl_w
        if val_w:
            w += (gap_sm if w else 0) + val_w
        if dlt_pill_w:
            w += (gap_sm if w else 0) + dlt_pill_w

        seg_w = w + item_pad
        segments.append(
            {
                "item": item,
                "f_label": f_label,
                "f_value": f_value,
                "f_delta": f_delta,
                "f_cat": f_cat,
                "cat_pill_w": cat_pill_w,
                "lbl_w": lbl_w,
                "val_w": val_w,
                "dlt_w": dlt_w,
                "tri_w": tri_w,
                "dlt_pill_w": dlt_pill_w,
                "seg_w": seg_w,
            }
        )
        total_w += seg_w

    total_w = max(total_w, 64 * scale)
    strip_hi = Image.new("RGBA", (total_w, sh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(strip_hi)

    pill_h = int(round(bar_height * 0.42)) * scale
    cat_h = int(round(bar_height * 0.34)) * scale
    pill_r = max(4, int(round(bar_height * 0.08)) * scale)

    x = float(item_pad // 2)
    for seg in segments:
        item: TickerItem = seg["item"]
        cur_x = x

        # Optional category badge
        if seg["cat_pill_w"]:
            cat_w = seg["cat_pill_w"]
            cat_y0 = cy - cat_h / 2.0
            cat_y1 = cy + cat_h / 2.0
            if theme.id == "broadcast-news":
                cat_bg = (
                    parse_hex_color(item.accent, 255)
                    if item.accent
                    else (250, 204, 21, 255)
                )
                cat_fg = (12, 16, 26, 255)
            elif theme.id == "sport-scorebug":
                cat_bg = (
                    parse_hex_color(item.accent, 255)
                    if item.accent
                    else (34, 211, 238, 42)
                )
                cat_fg = theme.accent
            elif theme.id == "minimal-dark":
                cat_bg = (255, 255, 255, 18)
                cat_fg = theme.text_muted
            else:
                cat_bg = theme.surface
                cat_fg = theme.accent

            if theme.id == "sport-scorebug":
                skew = int(6 * scale)
                poly = [
                    (cur_x + skew, cat_y0),
                    (cur_x + cat_w, cat_y0),
                    (cur_x + cat_w - skew, cat_y1),
                    (cur_x, cat_y1),
                ]
                draw.polygon(poly, fill=cat_bg, outline=(34, 211, 238, 120))
            else:
                draw.rounded_rectangle(
                    [cur_x, cat_y0, cur_x + cat_w, cat_y1],
                    radius=max(3, pill_r // 2),
                    fill=cat_bg,
                )
            txt = item.category.upper()
            tw = measure_text(txt, seg["f_cat"])[0]
            _draw_text_centered_y(draw, cur_x + (cat_w - tw) / 2.0, cy, txt, seg["f_cat"], cat_fg)
            cur_x += cat_w + gap_sm

        # Label
        if item.label:
            lbl_color = theme.text_primary
            if theme.id == "bloomberg-tape":
                lbl_color = (248, 250, 252, 255)
            _draw_text_centered_y(draw, cur_x, cy, item.label, seg["f_label"], lbl_color)
            cur_x += seg["lbl_w"]

        # Value
        if item.value:
            if item.label:
                cur_x += gap_sm
            val_color = theme.text_primary
            if theme.id == "bloomberg-tape":
                val_color = (203, 213, 225, 255)
            elif theme.id == "sport-scorebug":
                val_color = (255, 255, 255, 255)
            elif theme.id == "minimal-dark":
                val_color = theme.accent
            _draw_text_centered_y(draw, cur_x, cy, item.value, seg["f_value"], val_color)
            cur_x += seg["val_w"]

        # Delta pill (Bloomberg / Sport / Minimal)
        if item.delta:
            cur_x += gap_sm
            dw = seg["dlt_pill_w"]
            dy0 = cy - pill_h / 2.0
            dy1 = cy + pill_h / 2.0
            if item.direction == "up":
                bg_c = theme.up_bg
                fg_c = theme.up_color
            elif item.direction == "down":
                bg_c = theme.down_bg
                fg_c = theme.down_color
            else:
                bg_c = (148, 163, 184, 30)
                fg_c = theme.text_muted

            outline_c = (fg_c[0], fg_c[1], fg_c[2], 95)
            draw.rounded_rectangle(
                [cur_x, dy0, cur_x + dw, dy1],
                radius=pill_r,
                fill=bg_c,
                outline=outline_c,
                width=max(1, scale // 2),
            )
            inner_x = cur_x + int(9 * scale)
            if seg["tri_w"] > 0:
                _draw_triangle(
                    draw,
                    inner_x + seg["tri_w"] * 0.45,
                    cy,
                    seg["tri_w"] * 0.9,
                    item.direction,
                    fg_c,
                )
                inner_x += seg["tri_w"] + gap_sm // 2
            _draw_text_centered_y(draw, inner_x, cy, item.delta, seg["f_delta"], fg_c)
            cur_x += dw

        # Divider after segment
        div_x = x + seg["seg_w"] - item_pad / 2.0
        if theme.id == "bloomberg-tape":
            draw.line(
                [(div_x, cy - bar_height * 0.22 * scale), (div_x, cy + bar_height * 0.22 * scale)],
                fill=(255, 255, 255, 34),
                width=max(1, scale),
            )
        elif theme.id == "broadcast-news":
            _draw_diamond(draw, div_x, cy, 4.5 * scale, (220, 38, 38, 220))
        elif theme.id == "sport-scorebug":
            skew = 5 * scale
            draw.line(
                [
                    (div_x + skew, cy - bar_height * 0.24 * scale),
                    (div_x - skew, cy + bar_height * 0.24 * scale),
                ],
                fill=(34, 211, 238, 95),
                width=max(2, scale),
            )
        else:
            r = 2.5 * scale
            draw.ellipse([div_x - r, cy - r, div_x + r, cy + r], fill=(255, 255, 255, 55))

        x += seg["seg_w"]

    # Downsample 2x -> 1x with LANCZOS for broadcast-grade antialiasing
    tile_1x = strip_hi.resize((max(1, total_w // scale), bar_height), Image.Resampling.LANCZOS)
    return HorizontalStrip(tile_1x, viewport_width)


def apply_horizontal_edge_fade(img: Image.Image, fade_left: int, fade_right: int) -> Image.Image:
    """Multiply alpha channel smoothly at left and right edges so scrolling text glides behind badges."""
    arr = np.array(img, dtype=np.uint8)
    w = arr.shape[1]
    alpha = arr[:, :, 3].astype(np.float32)

    if fade_left > 0:
        fl = min(fade_left, w)
        ramp = np.linspace(0.0, 1.0, fl, dtype=np.float32)
        alpha[:, :fl] *= ramp[None, :]
    if fade_right > 0:
        fr = min(fade_right, w)
        ramp = np.linspace(1.0, 0.0, fr, dtype=np.float32)
        alpha[:, w - fr :] *= ramp[None, :]

    arr[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGBA")
