"""Export pipeline for PNG, GIF, transparent-alpha WebM (VP9), and MP4 (H.264)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from PIL import Image

from tickerbar._output import gif_delays, staged_output
from tickerbar.models import TickerConfig
from tickerbar.renderer import TickerRenderer


def export_png(config: TickerConfig, output_path: str | Path, time_sec: float = 0.0) -> Path:
    """Render a single RGBA frame at time_sec and save as PNG."""
    final = Path(output_path)
    with staged_output(final) as out:
        renderer = TickerRenderer(config)
        frame = renderer.render_frame(time_sec)
        frame.save(out, format="PNG", optimize=True)
        return final


def _require_ffmpeg() -> str:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg is required on PATH for video export.")
    return ffmpeg


def export_gif(config: TickerConfig, output_path: str | Path) -> Path:
    """Render an animated GIF with crisp palette quantization."""
    final = Path(output_path)
    with staged_output(final) as out:
        renderer = TickerRenderer(config)
        total = config.total_frames
        fps = config.fps

        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            # High-quality palettegen/paletteuse via rawvideo pipe
            w, h = config.width, config.output_height
            vf = (
                "split[s0][s1];"
                "[s0]palettegen=max_colors=256:stats_mode=diff:reserve_transparent=1[p];"
                "[s1][p]paletteuse=dither=sierra2_4a:alpha_threshold=128"
            )
            cmd = [
                ffmpeg,
                "-y",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgba",
                "-s",
                f"{w}x{h}",
                "-r",
                str(fps),
                "-i",
                "-",
                "-vf",
                vf,
                "-loop",
                "0",
                str(out),
            ]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
            assert proc.stdin is not None
            try:
                for idx in range(total):
                    frame = renderer.render_frame(idx / fps)
                    proc.stdin.write(frame.tobytes())
                proc.stdin.close()
                stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
                ret = proc.wait()
                if ret != 0:
                    raise RuntimeError(f"ffmpeg GIF export failed (exit {ret}): {stderr[-400:]}")
            finally:
                if proc.stdin and not proc.stdin.closed:
                    proc.stdin.close()
            return final

        # Pure Pillow fallback
        frames: list[Image.Image] = [renderer.render_frame(i / fps) for i in range(total)]
        duration_ms = gif_delays(len(frames), fps)
        frames[0].save(
            out,
            format="GIF",
            save_all=True,
            append_images=frames[1:],
            duration=duration_ms,
            loop=0,
            disposal=2,
        )
        return final


def export_webm(
    config: TickerConfig,
    output_path: str | Path,
    *,
    crf: int = 24,
    bitrate: str = "0",
) -> Path:
    """Export transparent-alpha VP9 WebM (yuva420p) via FFmpeg."""
    ffmpeg = _require_ffmpeg()
    final = Path(output_path)
    with staged_output(final) as out:
        renderer = TickerRenderer(config)
        w, h = config.width, config.output_height
        fps = config.fps
        total = config.total_frames

        pix_fmt = "yuva420p" if config.transparent else "yuv420p"
        cmd = [
            ffmpeg,
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            f"{w}x{h}",
            "-r",
            str(fps),
            "-i",
            "-",
            "-c:v",
            "libvpx-vp9",
            "-pix_fmt",
            pix_fmt,
            "-auto-alt-ref",
            "0",
            "-crf",
            str(crf),
            "-b:v",
            bitrate,
            "-deadline",
            "good",
            "-cpu-used",
            "4",
            str(out),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        assert proc.stdin is not None
        try:
            for idx in range(total):
                frame = renderer.render_frame(idx / fps)
                proc.stdin.write(frame.tobytes())
            proc.stdin.close()
            stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
            ret = proc.wait()
            if ret != 0:
                raise RuntimeError(f"ffmpeg WebM export failed (exit {ret}): {stderr[-400:]}")
        finally:
            if proc.stdin and not proc.stdin.closed:
                proc.stdin.close()
        return final


def export_mp4(
    config: TickerConfig,
    output_path: str | Path,
    *,
    crf: int = 18,
) -> Path:
    """Export H.264 MP4 (yuv420p) composited onto config.bg_color."""
    ffmpeg = _require_ffmpeg()
    final = Path(output_path)
    with staged_output(final) as out:
        # Ensure opaque matte background for H.264
        opaque_cfg = TickerConfig.from_dict({**config.to_dict(), "transparent": False})
        renderer = TickerRenderer(opaque_cfg)
        w, h = opaque_cfg.width, opaque_cfg.output_height
        # H.264 requires even dimensions
        pad_w = w + (w % 2)
        pad_h = h + (h % 2)
        fps = opaque_cfg.fps
        total = opaque_cfg.total_frames

        cmd = [
            ffmpeg,
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            f"{w}x{h}",
            "-r",
            str(fps),
            "-i",
            "-",
            "-vf",
            f"pad={pad_w}:{pad_h}:0:0:color={opaque_cfg.bg_color}",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            str(crf),
            "-preset",
            "medium",
            "-movflags",
            "+faststart",
            str(out),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        assert proc.stdin is not None
        try:
            for idx in range(total):
                frame = renderer.render_frame(idx / fps)
                proc.stdin.write(frame.tobytes())
            proc.stdin.close()
            stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
            ret = proc.wait()
            if ret != 0:
                raise RuntimeError(f"ffmpeg MP4 export failed (exit {ret}): {stderr[-400:]}")
        finally:
            if proc.stdin and not proc.stdin.closed:
                proc.stdin.close()
        return final


def export_animation(
    config: TickerConfig,
    output_path: str | Path,
    *,
    fmt: str | None = None,
    time_sec: float = 0.0,
) -> Path:
    """Dispatch export based on explicit fmt or file extension."""
    out = Path(output_path)
    chosen = (fmt or out.suffix.lstrip(".") or "png").lower()
    if chosen == "png":
        return export_png(config, out, time_sec=time_sec)
    if chosen == "gif":
        return export_gif(config, out)
    if chosen == "webm":
        return export_webm(config, out)
    if chosen == "mp4":
        return export_mp4(config, out)
    raise ValueError(f"Unsupported export format: {chosen!r}. Choose png, gif, webm, or mp4.")
