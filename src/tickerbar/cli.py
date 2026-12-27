"""Command-line interface for tickerbar."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from tickerbar import __version__
from tickerbar.export import export_animation
from tickerbar.models import TickerConfig, TickerItem
from tickerbar.showcase import generate_demo_gif, generate_proof_sheet
from tickerbar.studio import run_studio
from tickerbar.themes import THEMES, list_themes


def _parse_item_arg(raw: str) -> TickerItem:
    """Parse 'LABEL|VALUE|DELTA|DIR|CATEGORY' shorthand into a TickerItem."""
    parts = [p.strip() for p in raw.split("|")]
    label = parts[0] if len(parts) > 0 else ""
    value = parts[1] if len(parts) > 1 else ""
    delta = parts[2] if len(parts) > 2 else ""
    direction = parts[3].lower() if len(parts) > 3 and parts[3] else "flat"
    if direction not in ("up", "down", "flat"):
        if delta.startswith("+"):
            direction = "up"
        elif delta.startswith("-"):
            direction = "down"
        else:
            direction = "flat"
    elif direction == "flat" and delta:
        if delta.startswith("+"):
            direction = "up"
        elif delta.startswith("-"):
            direction = "down"
    category = parts[4] if len(parts) > 4 else ""
    return TickerItem(label=label, value=value, delta=delta, direction=direction, category=category)  # type: ignore[arg-type]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tickerbar",
        description="Render broadcast scrolling tickers, breaking-news crawlers, stat ribbons, and chapter progress bars.",
    )
    parser.add_argument("--version", action="version", version=f"tickerbar {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    # themes
    sub.add_parser("themes", help="List available built-in broadcast and editorial themes")

    # render
    p_render = sub.add_parser("render", help="Render a ticker to PNG, GIF, WebM (alpha), or MP4")
    p_render.add_argument("-o", "--output", required=True, help="Output file path (.png, .gif, .webm, .mp4)")
    p_render.add_argument("--config", help="Load full TickerConfig from a JSON file")
    p_render.add_argument("--theme", choices=list(THEMES.keys()), default="bloomberg-tape")
    p_render.add_argument("--width", type=int, default=1920)
    p_render.add_argument("--height", type=int, default=None, help="Bar height in px (defaults to theme spec)")
    p_render.add_argument("--canvas-height", type=int, default=None, help="Optional full frame height (e.g. 1080)")
    p_render.add_argument("--position", choices=["bar", "bottom", "top"], default="bar")
    p_render.add_argument("--fps", type=int, default=30)
    p_render.add_argument("--duration", type=float, default=6.0)
    p_render.add_argument("--speed", type=float, default=None, help="Scroll speed in px/s")
    p_render.add_argument("--badge", default="", help="Override left badge text")
    p_render.add_argument("--sub-badge", default="", help="Override left sub-badge text")
    p_render.add_argument("--clock", default="", help="Override right clock text")
    p_render.add_argument("--no-clock", action="store_true", help="Hide right clock chip")
    p_render.add_argument("--no-alert-flash", action="store_true", help="Disable broadcast alert wipe")
    p_render.add_argument("--progress", type=float, default=None, help="Static progress 0.0-1.0 for timeline modes")
    p_render.add_argument("--time", type=float, default=0.0, help="Timestamp in seconds for PNG frame render")
    p_render.add_argument("--opaque", action="store_true", help="Disable transparent alpha background")
    p_render.add_argument("--bg", default="#0B0E14", help="Background matte hex color when opaque or MP4")
    p_render.add_argument(
        "--item",
        action="append",
        default=[],
        help="Add ticker item as 'LABEL|VALUE|DELTA|DIR|CATEGORY' (repeatable)",
    )

    # proof-sheet
    p_proof = sub.add_parser("proof-sheet", help="Generate the 6-theme showcase proof sheet PNG")
    p_proof.add_argument("-o", "--output", default="docs/proof-sheet.png")
    p_proof.add_argument("--width", type=int, default=1920)

    # demo
    p_demo = sub.add_parser("demo", help="Generate the animated multi-ribbon demo GIF")
    p_demo.add_argument("-o", "--output", default="docs/demo.gif")
    p_demo.add_argument("--width", type=int, default=1200)
    p_demo.add_argument("--fps", type=int, default=24)
    p_demo.add_argument("--duration", type=float, default=4.0)

    # studio
    p_studio = sub.add_parser("studio", help="Launch local dark-mode Web UI for live preview & export")
    p_studio.add_argument("--host", default="127.0.0.1")
    p_studio.add_argument("--port", type=int, default=8765)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "themes":
        for t in list_themes():
            print(f"{t.id:<20} [{t.mode:<8}]  {t.name} — {t.tagline}")
        return 0

    if args.command == "proof-sheet":
        try:
            out = generate_proof_sheet(args.output, width=args.width)
        except (ValueError, RuntimeError, OSError) as exc:
            parser.error(str(exc))
        print(f"Wrote proof sheet: {out}")
        return 0

    if args.command == "demo":
        try:
            out = generate_demo_gif(args.output, width=args.width, fps=args.fps, duration=args.duration)
        except (ValueError, RuntimeError, OSError) as exc:
            parser.error(str(exc))
        print(f"Wrote demo GIF: {out}")
        return 0

    if args.command == "studio":
        run_studio(host=args.host, port=args.port)
        return 0

    if args.command == "render":
        dest = Path(args.output)
        try:
            if args.config:
                source = Path(args.config)
                # Resolve missing parent/.. segments before the hard-link check.
                target = dest.resolve()
                if source.resolve() == target or (target.exists() and source.samefile(target)):
                    parser.error("--output and --config must be different files")
                cfg = TickerConfig.from_json_file(source)
            else:
                theme = THEMES[args.theme]
                items = [_parse_item_arg(raw) for raw in args.item]
                cfg = TickerConfig(
                    theme=args.theme,
                    width=args.width,
                    height=args.height or theme.default_height,
                    canvas_height=args.canvas_height,
                    position=args.position,
                    fps=args.fps,
                    duration=args.duration,
                    scroll_speed=args.speed if args.speed is not None else theme.default_speed,
                    badge_text=args.badge,
                    sub_badge=args.sub_badge,
                    clock_text=args.clock,
                    show_clock=not args.no_clock,
                    alert_flash=not args.no_alert_flash,
                    progress=args.progress,
                    animate_progress=args.progress is None,
                    transparent=not args.opaque,
                    bg_color=args.bg,
                    items=items,
                )
            out = export_animation(cfg, dest, time_sec=args.time)
        except (ValueError, TypeError, OverflowError, RuntimeError, OSError) as exc:
            parser.error(str(exc))
        print(f"Rendered: {out}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
