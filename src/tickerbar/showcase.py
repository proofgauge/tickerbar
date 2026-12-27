"""Proof-sheet and animated demo.gif generators for tickerbar."""

from __future__ import annotations

import math
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from tickerbar._encoder import frame_pipe
from tickerbar._output import final_delay, gif_delays, staged_output
from tickerbar.fonts import load_font, measure_text
from tickerbar.models import ThemeId, TickerConfig
from tickerbar.renderer import TickerRenderer
from tickerbar.themes import list_themes


def _draw_text(
    draw: ImageDraw.ImageDraw,
    x: float,
    y: float,
    text: str,
    font,
    fill: tuple[int, int, int, int],
) -> None:
    bbox = font.getbbox(text)
    draw.text((x - bbox[0], y - bbox[1]), text, font=font, fill=fill)


def generate_proof_sheet(output_path: str | Path, width: int = 1920) -> Path:
    """Generate a high-resolution 6-panel museum-grade proof sheet showcasing all 6 themes."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    pad_x = 64
    header_h = 148
    panel_gap = 28
    footer_h = 56
    bar_w = width - 2 * pad_x - 48  # 24px inset inside each card

    themes = list_themes()
    card_heights = [t.default_height + 92 for t in themes]
    total_h = header_h + sum(card_heights) + panel_gap * (len(themes) - 1) + footer_h

    canvas = Image.new("RGBA", (width, total_h), (9, 12, 18, 255))
    draw = ImageDraw.Draw(canvas)

    # Subtle architectural background dot grid
    for gx in range(32, width, 48):
        for gy in range(32, total_h, 48):
            draw.point((gx, gy), fill=(255, 255, 255, 16))

    # Header accent bar
    draw.rectangle([0, 0, width, 4], fill=(56, 189, 248, 255))

    f_kicker = load_font("mono-bold", 15)
    f_h1 = load_font("display-bold", 38)
    f_sub = load_font("sans-regular", 19)
    f_meta = load_font("mono-medium", 14)

    _draw_text(draw, pad_x, 32, "PROOFGAUGE  /  TICKERBAR v1.0.0", f_kicker, (56, 189, 248, 255))
    _draw_text(
        draw,
        pad_x,
        58,
        "Broadcast Tickers, Crawlers, Stat Ribbons & Chapter Progress Bars",
        f_h1,
        (244, 247, 252, 255),
    )
    _draw_text(
        draw,
        pad_x,
        112,
        "CPU-only 2x supersampled RGBA renderer  •  Sub-pixel seamless loop scrolling  •  PNG / GIF / VP9 Alpha WebM / MP4",
        f_sub,
        (148, 163, 184, 255),
    )

    # Right header spec badge
    spec_txt = "6 THEMES  •  1920px BROADCAST SPEC"
    sw = measure_text(spec_txt, f_meta)[0]
    draw.rounded_rectangle(
        [width - pad_x - sw - 28, 22, width - pad_x, 50],
        radius=8,
        fill=(22, 28, 40, 255),
        outline=(56, 189, 248, 110),
        width=1,
    )
    _draw_text(draw, width - pad_x - sw - 14, 29, spec_txt, f_meta, (186, 230, 253, 255))

    # Render each theme panel
    f_name = load_font("sans-bold", 20)
    f_tag = load_font("sans-regular", 15)
    f_id = load_font("mono-bold", 13)

    sample_times: dict[ThemeId, float] = {
        "bloomberg-tape": 0.0,
        "broadcast-news": 0.0,
        "history-chronicle": 0.0,
        "chapter-progress": 0.0,
        "sport-scorebug": 0.0,
        "minimal-dark": 0.0,
    }
    sample_progress: dict[ThemeId, float] = {
        "history-chronicle": 0.56,
        "chapter-progress": 0.44,
    }

    y = header_h
    for idx, theme in enumerate(themes):
        ch = card_heights[idx]
        x0, x1 = pad_x, width - pad_x

        # Card surface
        draw.rounded_rectangle(
            [x0, y, x1, y + ch],
            radius=14,
            fill=(15, 19, 28, 255),
            outline=(255, 255, 255, 22),
            width=1,
        )

        # Card header row
        num_str = f"0{idx + 1}"
        _draw_text(draw, x0 + 24, y + 18, num_str, f_id, theme.accent)
        _draw_text(draw, x0 + 54, y + 15, theme.name, f_name, (242, 245, 250, 255))

        name_w = measure_text(theme.name, f_name)[0]
        _draw_text(draw, x0 + 70 + name_w, y + 19, f"—  {theme.tagline}", f_tag, (148, 163, 184, 255))

        # Mode / theme-id pill on right
        pill_txt = f"--theme {theme.id}"
        pw = measure_text(pill_txt, f_id)[0] + 22
        draw.rounded_rectangle(
            [x1 - 24 - pw, y + 14, x1 - 24, y + 40],
            radius=6,
            fill=(24, 30, 44, 255),
            outline=(theme.accent[0], theme.accent[1], theme.accent[2], 120),
            width=1,
        )
        _draw_text(draw, x1 - 24 - pw + 11, y + 20, pill_txt, f_id, (226, 232, 240, 255))

        # Subtle dark backdrop well behind the bar to show transparency & shadow cleanly
        bar_y = y + 58
        bar_x = x0 + 24
        draw.rounded_rectangle(
            [bar_x - 6, bar_y - 6, bar_x + bar_w + 6, bar_y + theme.default_height + 6],
            radius=8,
            fill=(7, 9, 14, 255),
            outline=(255, 255, 255, 12),
            width=1,
        )

        cfg = TickerConfig(
            theme=theme.id,
            width=bar_w,
            height=theme.default_height,
            transparent=True,
            progress=sample_progress.get(theme.id),
            animate_progress=False,
        )
        bar_img = TickerRenderer(cfg).render_bar(sample_times.get(theme.id, 0.0))

        # Drop shadow under bar
        shadow_a = bar_img.split()[3].point(lambda a: int(a * 0.45))
        shadow = Image.new("RGBA", bar_img.size, (0, 0, 0, 0))
        shadow.putalpha(shadow_a)
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=5))
        canvas.alpha_composite(shadow, (bar_x, bar_y + 4))
        canvas.alpha_composite(bar_img, (bar_x, bar_y))

        y += ch + panel_gap

    # Footer
    _draw_text(
        draw,
        pad_x,
        total_h - 36,
        "MIT License  •  github.com/proofgauge/tickerbar  •  Run 'tickerbar studio' for interactive live preview & export",
        f_meta,
        (100, 116, 139, 255),
    )

    with staged_output(out) as path:
        canvas.convert("RGB").save(path, format="PNG", optimize=True)
    return out


def generate_demo_gif(
    output_path: str | Path,
    *,
    width: int = 1200,
    fps: int = 24,
    duration: float = 4.0,
) -> Path:
    """Generate a smooth animated multi-ribbon demo GIF showing live scrolling & chapter progress."""
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("GIF duration must be positive and finite")
    if not 1 <= fps <= 100:
        raise ValueError("Choose 1 to 100 fps for a GIF")
    out = Path(output_path)

    pad_x = 36
    bar_w = width - 2 * pad_x
    height = 468

    r_bloomberg = TickerRenderer(
        TickerConfig(
            theme="bloomberg-tape",
            width=bar_w,
            height=78,
            fps=fps,
            duration=duration,
            scroll_speed=150.0,
        )
    )
    r_news = TickerRenderer(
        TickerConfig(
            theme="broadcast-news",
            width=bar_w,
            height=82,
            fps=fps,
            duration=duration,
            scroll_speed=135.0,
            alert_flash=True,
            alert_interval=2.4,
        )
    )
    r_chapters = TickerRenderer(
        TickerConfig(
            theme="chapter-progress",
            width=bar_w,
            height=102,
            fps=fps,
            duration=duration,
            animate_progress=True,
            progress_start=0.12,
            progress_end=0.88,
        )
    )

    # Static studio backdrop
    base = Image.new("RGBA", (width, height), (9, 12, 18, 255))
    bd = ImageDraw.Draw(base)
    bd.rectangle([0, 0, width, 3], fill=(56, 189, 248, 255))
    f_hdr = load_font("mono-bold", 13)
    f_lbl = load_font("mono-medium", 12)
    _draw_text(bd, pad_x, 16, "TICKERBAR  //  LIVE ANIMATED SHOWCASE", f_hdr, (56, 189, 248, 255))
    _draw_text(
        bd,
        width - pad_x - measure_text("SUB-PIXEL SCROLL  •  ALERT WIPE  •  CHAPTER PROGRESS", f_lbl)[0],
        18,
        "SUB-PIXEL SCROLL  •  ALERT WIPE  •  CHAPTER PROGRESS",
        f_lbl,
        (148, 163, 184, 255),
    )

    slots = [
        ("01  BLOOMBERG TAPE  —  Financial live ticker with up/down delta pills", 52, r_bloomberg),
        ("02  BROADCAST NEWS  —  Breaking-news crawler with diagonal alert wipe", 174, r_news),
        ("03  CHAPTER PROGRESS  —  Segmented YouTube chapter timeline bar", 300, r_chapters),
    ]
    for caption, sy, _ in slots:
        _draw_text(bd, pad_x, sy, caption, f_lbl, (165, 180, 208, 255))

    total_frames = max(1, int(round(duration * fps)))
    ffmpeg = shutil.which("ffmpeg")

    def render_composite(idx: int) -> Image.Image:
        t = idx / fps
        frame = base.copy()
        for _, sy, ren in slots:
            bar = ren.render_bar(t)
            frame.alpha_composite(bar, (pad_x, sy + 22))
        return frame

    with staged_output(out) as path:
        if ffmpeg:
            vf = (
                "split[s0][s1];"
                "[s0]palettegen=max_colors=256:stats_mode=diff[p];"
                "[s1][p]paletteuse=dither=sierra2_4a"
            )
            cmd = [
                ffmpeg,
                "-y",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgba",
                "-s",
                f"{width}x{height}",
                "-r",
                str(fps),
                "-i",
                "-",
                "-vf",
                vf,
                "-loop",
                "0",
                "-final_delay",
                str(final_delay(total_frames, fps)),
                str(path),
            ]
            with frame_pipe(cmd, (width, height), "RGBA", total_frames) as send:
                for i in range(total_frames):
                    send(render_composite(i))
        else:
            frames = [render_composite(i).convert("RGB") for i in range(total_frames)]
            frames[0].save(
                path,
                format="GIF",
                save_all=True,
                append_images=frames[1:],
                duration=gif_delays(total_frames, fps),
                loop=0,
            )
    return out
