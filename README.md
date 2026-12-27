# tickerbar

**Broadcast-grade scrolling news/finance/history tickers, breaking-news crawlers, live stat ribbons, and YouTube chapter timeline progress bars — rendered CPU-only in Python.**

![tickerbar live animated showcase](docs/demo.gif)

---

## Six Built-in Themes

![tickerbar 6-theme proof sheet](docs/proof-sheet.png)

| Theme ID | Mode | Description |
|---|---|---|
| `bloomberg-tape` | Scroll | Financial market ticker with amber masthead, tabular prices, green/red `▲`/`▼` delta pills, and live ticking clock |
| `broadcast-news` | Scroll | Breaking-news lower crawler with beveled crimson badge, pulsing live indicator, diagonal alert wipe, and category tags |
| `history-chronicle` | Timeline | Archival documentary era ribbon with double brushed-gold rules, gold-leaf progress fill, and diamond milestone markers |
| `chapter-progress` | Chapters | Segmented YouTube chapter progress bar with active chapter index pill, luminous playhead glow, and tabular timecode |
| `sport-scorebug` | Scorebug | High-energy broadcast stat/metric ribbon with angled bevel accents, condensed numerals, and delta badges |
| `minimal-dark` | Scroll | Sleek frosted-obsidian editorial bottom bar with 1px top highlight and refined typography |

---

## Features

- **2× Supersampled RGBA Rendering**: Crisp anti-aliased vector shapes, diagonal bevels, rounded pills, subtle top glass sheen, and smooth alpha edge-fade masks where scrolling tape glides behind pinned badges.
- **Pixel-Accurate Sub-Pixel Loop Scrolling**: Seamless affine-resampled horizontal strip tiling with zero jitter at any FPS or scroll speed (`px/s`).
- **Broadcast Mechanics**: Breaking-news diagonal alert flash/wipe, pulsing live indicator dots, animated chapter & historical timeline progress fill with milestone ticks.
- **Transparent Alpha Video Export**:
  - **PNG** (single RGBA frame)
  - **GIF** (palette-optimized animated GIF)
  - **WebM** (VP9 with `yuva420p` true alpha transparency for DaVinci Resolve, Premiere Pro, Final Cut, OBS, and FFmpeg overlays)
  - **MP4** (H.264 `yuv420p` composited cleanly over configurable matte background)
- **Local Dark-Mode Web UI (`tickerbar studio`)**: Interactive local HTTP server with theme selector, item/chapter JSON editor, speed/height/resolution/alpha controls, timeline scrubber, live preview, and one-click export.
- **Zero GPU Required**: Pure Python + Pillow + NumPy (+ FFmpeg for video encoding).

---

## Installation

```bash
pip install git+https://github.com/proofgauge/tickerbar.git
```

For development:

```bash
git clone https://github.com/proofgauge/tickerbar.git
cd tickerbar
pip install -e ".[dev]"
```

> **Note**: FFmpeg (`ffmpeg` on `PATH`) is required for WebM and MP4 export and recommended for palette-optimized GIF export.

---

## Quick Start (CLI)

List all built-in themes:

```bash
tickerbar themes
```

Render a transparent-alpha VP9 WebM financial ticker (1920×1080 overlay positioned at bottom):

```bash
tickerbar render \
  --theme bloomberg-tape \
  --width 1920 --height 88 --canvas-height 1080 --position bottom \
  --fps 30 --duration 8 --speed 155 \
  --item "NVDA|148.92|+3.42%|up" \
  --item "SPX|6,118.40|+0.64%|up" \
  --item "USD/JPY|153.42|-0.38%|down" \
  -o market_tape.webm
```

Render a breaking-news crawler with alert wipe to MP4:

```bash
tickerbar render \
  --theme broadcast-news \
  --badge "BREAKING" --clock "UTC 14:30" \
  --item "Central banks review Q1 liquidity framework||||ECONOMY" \
  --item "Trans-Pacific 400 Tbps subsea cable enters service||||TECH" \
  --duration 6 -o breaking.mp4
```

Render a historical documentary timeline or YouTube chapter progress bar from a JSON config:

```bash
tickerbar render --config chapters.json -o chapters.webm
```

Launch the local interactive Studio UI:

```bash
tickerbar studio --port 8765
```

Regenerate the proof sheet and demo GIF:

```bash
tickerbar proof-sheet -o docs/proof-sheet.png
tickerbar demo -o docs/demo.gif
```

---

## Python API

```python
from tickerbar import (
    ChapterMarker,
    TickerConfig,
    TickerItem,
    export_animation,
    render_frame,
)

cfg = TickerConfig(
    theme="chapter-progress",
    width=1920,
    height=112,
    fps=30,
    duration=10.0,
    transparent=True,
    chapters=[
        ChapterMarker("01  Introduction", 0, 120),
        ChapterMarker("02  Core Mechanism", 120, 420),
        ChapterMarker("03  Case Study", 420, 780),
        ChapterMarker("04  Conclusion", 780, 960),
    ],
)

# Render a single RGBA Pillow Image at t = 3.5s
frame = render_frame(cfg, t=3.5)

# Export transparent-alpha VP9 WebM
export_animation(cfg, "chapter_bar.webm")
```

---

## License

MIT License — see [LICENSE](LICENSE).

## Replacing an existing export

For ticker stills and animations, choose a regular file in a writable directory with enough room for a new copy. The exporter prepares the replacement beside the destination. It only replaces the previous file after a successful write and a nonempty result. Symlinks and directory destinations are rejected for these file outputs. A nonempty file can still contain invalid media.

For the Pillow animation path, delays now use rounded cumulative GIF clock ticks (10 ms). A one-second 30 fps animation gets 1000 ms of encoded delays instead of 900 ms. Use a positive rate up to 100 fps. Players can still apply their own minimum delays.

Covered entry points include `export_png`, `export_gif`, `export_mp4`, `export_webm`. Run `python -m pytest -q tests/test_output_commit.py` to exercise interrupted and successful writes.

## Interrupted exports

MP4, WebM and FFmpeg GIF writers check frame dimensions and counts before publishing the output. A rendering exception or keyboard interrupt stops the encoder and leaves any existing export in place. Diagnostics go to a temporary file while frames are sent, so a full error pipe cannot block the render. Only the final 2 KiB are included in encoder errors. Allow space on the temporary volume for logs.

### Encoder time limit

The streaming FFmpeg writer allows 300 seconds for each frame write and
another 300 seconds for the final flush and encoder exit. Rendering time
between writes does not consume this allowance. If the encoder stops reading
or fails to exit in time, the writer stops it and preserves the previous
output. The error identifies the frame or finalization step.

Set `TICKERBAR_ENCODER_TIMEOUT` to a positive number of seconds up to 86400
before starting the process to change this limit. Slow storage and long
finalization steps may need a larger allowance. This setting applies to
the streaming writer only.

### Check a ticker at its original resolution

Use **Actual size** to examine text at native resolution. Scroll within the preview with a pointer or the arrow keys, then toggle it off to fit the frame. A speed of 0 now stops the strip, including in the CLI and Python renderer. Other theme effects may still animate.

Editing settings clears the old preview. Invalid JSON stops a render or export before it reaches the renderer. The browser check covers eight widths, zoom, invalid data, zero speed, a dropped request, retry and a full-width PNG download.

Start Studio on the loopback interface. With Node.js, Playwright and its Chromium
browser installed for testing, run this command in another terminal from the
repository root, substituting the local URL printed by Studio.

```sh
node tests/check-studio.cjs http://127.0.0.1:8000/
```

Set `STUDIO_BROWSER` to `firefox` or `webkit` to run the same test with the
corresponding installed Playwright browser.

## Demo exports

The GIF showcase uses the same checked frame pipe as regular video exports.
An interrupted write leaves the previous GIF or proof sheet in place.
Both the FFmpeg and Pillow paths round to 10 ms units on the GIF clock.
The final FFmpeg frame is held until the rounded end of the timeline.
For example, two frames at 30 fps play for 70 ms. The demo accepts 1 to 100 fps
and a positive, finite duration. Some viewers enforce a minimum frame delay.
The Pillow fallback retains all frames in memory and the FFmpeg palette filter
may buffer the sequence.

Run `python -m pytest -q tests/test_showcase_delivery.py` for the focused export checks.

## Reusable configs and precise chapter cuts

Keep the settings file separate from the rendered file, even if the settings
have no extension. The CLI rejects a shared path or a hard link to the input.
`TickerConfig.to_json_file()` writes a temporary sibling first. A failed or
short write leaves the previous JSON readable. Use a regular file in a
writable directory for both settings and exports.

Save the following as `plan.json` to test two short chapters at the end.

```json
{
  "theme": "chapter-progress",
  "width": 640, "height": 72, "canvas_height": 360, "position": "bottom",
  "margin_x": 16, "margin_y": 12,
  "duration": 1, "fps": 100, "progress_start": 0, "progress_end": 1,
  "chapters": [
    {"title": "Plan", "start_sec": 0, "end_sec": 98},
    {"title": "Shapes", "start_sec": 98, "end_sec": 99},
    {"title": "Finish", "start_sec": 99, "end_sec": 100}
  ]
}
```

```sh
tickerbar render --config plan.json --time 0.98 -o shapes.png
tickerbar render --config plan.json --time 0.99 -o finish.png
```

The one-second animation maps onto 100 seconds of chapter time. The two
images should show chapters 2 and 3 respectively. Use finite, increasing
chapter intervals without overlaps. A shared boundary selects the next
title. Gaps leave space on the rail and retain the preceding title. With
more chapters than available pixels, neighboring marks can merge. Narrow
history bars show the active milestone and year above a compact timeline.

Leave at least 320 px for the bar after both horizontal margins. For top
or bottom placement, the bar height plus the vertical margin must fit
inside the canvas. Use `python -m pytest tests/test_config_chapters.py`
to check these examples and file safety. With FFmpeg, libvpx and ffprobe,
the tests also decode WebM and compare timing, placement and composited
pixels against the corresponding PNG frames.
