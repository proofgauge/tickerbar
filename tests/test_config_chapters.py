"""Regression coverage for config preservation and chapter overlays."""

import json
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from PIL import Image

from tickerbar import ChapterMarker, TickerConfig, TickerItem, renderer
from tickerbar.cli import main
from tickerbar.export import export_png, export_webm


def _config():
    return TickerConfig(
        theme="minimal-dark",
        width=640,
        height=72,
        canvas_height=360,
        position="bottom",
        margin_x=16,
        margin_y=12,
        duration=0.5,
        fps=20,
        show_clock=False,
        badge_text="Arcs",
        items=[TickerItem("Arc window", "32"), TickerItem("Sectors", "17")],
        chapters=[
            ChapterMarker("Plan", 0, 98),
            ChapterMarker("Shapes", 98, 99),
            ChapterMarker("Finish", 99, 100),
        ],
    )


@pytest.mark.parametrize("alias", ["config", "nested/../config", "link.png", "nested/../link.png"])
def test_render_cannot_replace_its_input(tmp_path, alias):
    source = tmp_path / "config"
    _config().to_json_file(source)
    original = source.read_bytes()
    dest = tmp_path / alias
    if dest.name == "link.png":
        try:
            (tmp_path / "link.png").hardlink_to(source)
        except OSError:
            pytest.skip("Hard links unavailable")
    with pytest.raises(SystemExit) as error:
        main(["render", "--config", str(source), "-o", str(dest)])
    assert error.value.code == 2
    assert source.read_bytes() == original
    assert not (tmp_path / "nested").exists()
    if dest.name == "link.png":
        assert source.samefile(tmp_path / "link.png")


@pytest.mark.parametrize("fail", [True, False])
def test_failed_or_short_json_write_preserves_config(tmp_path, monkeypatch, fail):
    source = tmp_path / "config.json"
    original = _config()
    original.to_json_file(source)
    copy = TickerConfig.from_json_file(source)
    assert copy == original
    copy.duration = 2
    write = Path.write_text

    def partial(path, text, **kwargs):
        count = write(path, text[:64], **kwargs)
        if fail:
            raise OSError("No space left")
        return count

    monkeypatch.setattr(Path, "write_text", partial)
    with pytest.raises(OSError):
        copy.to_json_file(source)
    assert TickerConfig.from_json_file(source) == original
    assert list(tmp_path.iterdir()) == [source]


def test_invalid_input_preserves_previous_export(tmp_path, capsys):
    cfg = _config()
    cfg.theme = "chapter-progress"
    cfg.chapters[1].start_sec = 95
    path, out = tmp_path / "plan.json", tmp_path / "overlay.png"
    cfg.to_json_file(path)
    export_png(_config(), out)
    old = out.read_bytes()
    with pytest.raises(SystemExit) as error:
        main(["render", "--config", str(path), "-o", str(out)])
    assert error.value.code == 2
    assert "non-overlapping" in capsys.readouterr().err
    assert out.read_bytes() == old


@pytest.mark.parametrize(
    "setting",
    [
        {"width": 320, "margin_x": 16},
        {"height": 72, "canvas_height": 76, "position": "top", "margin_y": 5},
        {"duration": float("inf")},
        {"progress_start": float("nan")},
        {"chapters": ["incomplete"]},
        {"items": [None]},
    ],
)
def test_unrenderable_config_is_rejected(setting):
    with pytest.raises(ValueError):
        TickerConfig.from_dict(setting)


@pytest.mark.parametrize("width", [320, 400, 520, 640])
@pytest.mark.parametrize("theme", ["chapter-progress", "history-chronicle"])
def test_short_final_chapters_and_narrow_rails(tmp_path, width, theme):
    cfg = TickerConfig(
        theme=theme,
        width=width,
        height=72,
        duration=1,
        progress_start=0,
        progress_end=1,
        chapters=_config().chapters,
    )
    for t in (0, 0.98, 1):
        png = export_png(cfg, tmp_path / "overlay.png", time_sec=t)
        with Image.open(png) as frame:
            assert frame.size == (width, 72)
            assert frame.mode == "RGBA"
            assert np.asarray(frame)[..., :3].std() > 5


def test_dense_rail_and_real_gaps_stay_in_bounds():
    for chapters in (
        _config().chapters,
        [ChapterMarker(str(i), i, i + 1) for i in range(600)],
    ):
        spans = renderer._chapter_segments(chapters, 48, 592, 10, 2)
        assert spans[0][0] == 48
        assert spans[-1][1] == pytest.approx(592)
        assert all(48 <= left < right <= 592 for left, right in spans)
        assert all(a[1] <= b[0] + 1e-9 for a, b in zip(spans, spans[1:], strict=False))
    separated = [ChapterMarker("A", 10, 11), ChapterMarker("B", 13, 14)]
    left, right = renderer._chapter_segments(separated, 48, 592, 10, 2)
    assert right[0] - left[1] > 260


@pytest.mark.parametrize(("time", "index"), [(0.4, 1), (0.5, 2), (1.0, 2)])
def test_subsecond_timeline_switches_at_the_cut(time, index):
    cfg = TickerConfig(
        theme="chapter-progress",
        width=640,
        height=72,
        duration=1,
        progress_start=0,
        progress_end=1,
        chapters=[ChapterMarker("First", 4, 4.25), ChapterMarker("Next", 4.25, 4.5)],
    )
    with patch.object(renderer, "_draw_text_y", wraps=renderer._draw_text_y) as text:
        renderer.render_frame(cfg, time)
    assert text.call_args_list[0].args[3] == f"CH {index:02d} / 02"


def test_decimal_cut_does_not_round_back_to_previous_chapter():
    cfg = TickerConfig(
        theme="chapter-progress",
        width=640,
        progress=0.29,
        animate_progress=False,
        chapters=[ChapterMarker("First", 0, 29), ChapterMarker("Next", 29, 100)],
    )
    with patch.object(renderer, "_draw_text_y", wraps=renderer._draw_text_y) as text:
        renderer.render_frame(cfg)
    assert text.call_args_list[0].args[3] == "CH 02 / 02"


@pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg tools required"
)
def test_webm_timing_placement_and_blending_match_png(tmp_path):
    cfg = _config()
    video = export_webm(cfg, tmp_path / "overlay.webm")
    info = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "frame=best_effort_timestamp_time:format=duration",
                "-of",
                "json",
                str(video),
            ],
            timeout=30,
        )
    )
    times = [float(f["best_effort_timestamp_time"]) for f in info["frames"]]
    assert times == pytest.approx([n / 20 for n in range(10)], abs=0.001)
    assert float(info["format"]["duration"]) == pytest.approx(0.5, abs=0.001)
    data = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-c:v",
            "libvpx-vp9",
            "-i",
            str(video),
            "-vsync",
            "0",
            "-pix_fmt",
            "rgba",
            "-f",
            "rawvideo",
            "-",
        ],
        timeout=30,
    )
    frames = np.frombuffer(data, dtype=np.uint8).reshape((10, 360, 640, 4))

    def blend(pixels):
        alpha = pixels[..., 3:4] / 255.0
        return pixels[..., :3] * alpha + (71, 142, 199) * (1 - alpha)

    for index in (0, 5, 9):
        still = export_png(cfg, tmp_path / "frame.png", time_sec=times[index])
        with Image.open(still) as image:
            expected = np.asarray(image)
        actual = frames[index]
        for pixels in (expected, actual):
            y, x = np.where(pixels[..., 3] >= 128)
            assert (x.min(), y.min(), x.max(), y.max()) == (16, 276, 623, 347)
        alpha = expected[..., 3]
        semi = (alpha > 24) & (alpha < 239)
        assert semi.sum() > 100
        error = np.abs(blend(expected) - blend(actual))
        assert error[semi].mean() < 6
        assert error[alpha > 24].mean() < 6
        if index == 9:
            previous = np.abs(blend(expected) - blend(frames[index - 1]))
            assert error[alpha > 24].mean() < previous[alpha > 24].mean()
