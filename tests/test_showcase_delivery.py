"""Exercise the public demo path on both GIF encoders."""

import shutil
from pathlib import Path

import pytest
from PIL import Image, ImageSequence

from tickerbar import cli, showcase
from tickerbar._output import final_delay


def test_last_delay_matches_the_end_of_each_timeline():
    for fps in range(1, 101):
        for count in range(1, 120):
            last_start = (200 * (count - 1) + fps) // (2 * fps)
            delay = final_delay(count, fps)
            assert delay >= 1
            assert abs((last_start + delay) * fps - count * 100) * 2 <= fps


@pytest.mark.parametrize("fps", [0, 101, float("nan")])
def test_reject_unrepresentable_demo_rate(tmp_path, fps):
    with pytest.raises(ValueError, match="fps"):
        showcase.generate_demo_gif(tmp_path / "x.gif", fps=fps)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("duration", [0, -1, float("inf"), float("nan")])
def test_invalid_length(tmp_path, duration):
    with pytest.raises(ValueError, match="duration"):
        showcase.generate_demo_gif(tmp_path / "x.gif", duration=duration)
    assert not list(tmp_path.iterdir())


@pytest.fixture
def fast(monkeypatch):
    class Fake:
        def __init__(self, config):
            self.size = (config.width, config.height)

        def render_bar(self, t):
            return Image.new("RGBA", self.size, (int(200 * t), 50, 80, 255))

    monkeypatch.setattr(showcase, "TickerRenderer", Fake)


@pytest.mark.parametrize("backend", ["pillow", "ffmpeg"])
@pytest.mark.parametrize(("fps", "frames", "ms"), [(24, 6, 250), (30, 2, 70), (8, 1, 120)])
def test_duration(tmp_path, fast, monkeypatch, backend, fps, frames, ms):
    if backend == "pillow":
        monkeypatch.setattr(showcase.shutil, "which", lambda *a: None)
    elif not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg not installed")
    path = tmp_path / "テスト 1" / "ticker.gif"
    result = showcase.generate_demo_gif(path, fps=fps, duration=frames / fps, width=450)
    assert result == path
    with Image.open(result) as im:
        assert im.size == (450, 468)
        assert sum(a.info["duration"] for a in ImageSequence.Iterator(im)) == ms


@pytest.mark.parametrize("encoder", ["ffmpeg", "pillow"])
def test_failed_encode_does_not_publish(tmp_path, fast, monkeypatch, encoder):
    from contextlib import contextmanager

    out = tmp_path / "demo.gif"
    out.write_bytes(b"old")

    def fail(path):
        Path(path).write_bytes(b"partial")
        raise KeyboardInterrupt

    @contextmanager
    def pipe(cmd, size, mode, expected):
        assert size == (450, 468) and mode == "RGBA" and expected == 3
        yield lambda frame: fail(cmd[-1])

    monkeypatch.setattr(showcase, "frame_pipe", pipe)
    monkeypatch.setattr(
        showcase.shutil, "which", lambda *a: "fake" if encoder == "ffmpeg" else None
    )
    monkeypatch.setattr(Image.Image, "save", lambda self, path, *args, **kwargs: fail(path))
    with pytest.raises(KeyboardInterrupt):
        showcase.generate_demo_gif(out, width=450, duration=0.125)
    assert out.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [out]


def test_cli_error_does_not_create_a_partial_file(tmp_path):
    with pytest.raises(SystemExit) as exc:
        cli.main(["demo", "-o", str(tmp_path / "no.gif"), "--fps", "101"])
    assert exc.value.code == 2
    assert not list(tmp_path.iterdir())
