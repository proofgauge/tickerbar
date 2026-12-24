"""Tests for PNG, GIF, transparent-alpha WebM (VP9), and MP4 export."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from tickerbar.export import export_animation, export_gif, export_mp4, export_png, export_webm
from tickerbar.models import TickerConfig


def test_export_png(tmp_path: Path) -> None:
    cfg = TickerConfig(theme="bloomberg-tape", width=800, height=84, transparent=True)
    out = export_png(cfg, tmp_path / "frame.png", time_sec=0.4)
    assert out.exists() and out.stat().st_size > 1000
    with Image.open(out) as img:
        assert img.mode == "RGBA"
        assert img.size == (800, 84)


def test_export_gif(tmp_path: Path) -> None:
    cfg = TickerConfig(theme="sport-scorebug", width=640, height=76, fps=10, duration=0.6)
    out = export_gif(cfg, tmp_path / "out.gif")
    assert out.exists() and out.stat().st_size > 1000
    with Image.open(out) as img:
        assert getattr(img, "is_animated", False) is True
        assert getattr(img, "n_frames", 1) >= 4


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_export_webm_transparent_alpha(tmp_path: Path) -> None:
    cfg = TickerConfig(
        theme="minimal-dark",
        width=640,
        height=72,
        canvas_height=120,
        position="bottom",
        fps=10,
        duration=0.5,
        transparent=True,
    )
    out = export_webm(cfg, tmp_path / "alpha.webm")
    assert out.exists() and out.stat().st_size > 500
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        res = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=codec_name,pix_fmt:stream_tags=alpha_mode",
                "-of",
                "default=noprint_wrappers=1",
                str(out),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        assert "vp9" in res.stdout
        assert "alpha_mode=1" in res.stdout or "yuva420p" in res.stdout


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_export_mp4(tmp_path: Path) -> None:
    cfg = TickerConfig(theme="chapter-progress", width=640, height=96, fps=10, duration=0.5)
    out = export_mp4(cfg, tmp_path / "out.mp4")
    assert out.exists() and out.stat().st_size > 1000


def test_export_unsupported_format_raises(tmp_path: Path) -> None:
    cfg = TickerConfig(theme="minimal-dark", width=640, height=72)
    with pytest.raises(ValueError, match="Unsupported export format"):
        export_animation(cfg, tmp_path / "out.avi")
