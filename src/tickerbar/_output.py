"""Keep the previous export readable until its replacement is ready."""

import math
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


@contextmanager
def staged_output(destination: Path) -> Iterator[Path]:
    """Preserve the extension for encoders and keep rename on one filesystem."""
    destination.parent.mkdir(exist_ok=True, parents=True)
    if destination.is_symlink() or (destination.exists() and not destination.is_file()):
        raise ValueError(f"Choose a regular output file: {destination}")
    with TemporaryDirectory(prefix=".tickerbar-", dir=destination.parent) as directory:
        staged = Path(directory) / destination.name
        yield staged
        if not staged.is_file() or not staged.stat().st_size:
            raise RuntimeError(f"No data produced for {destination.name}")
        if destination.is_file():
            staged.chmod(destination.stat().st_mode & 0o777)
        staged.replace(destination)


def gif_delays(count: int, fps: float) -> list[int]:
    """Round cumulative times to GIF ticks. Pillow takes milliseconds."""
    if not 0 < fps <= 100:
        raise ValueError("GIF frame rate must be positive and at most 100 fps")
    ticks = [round(index * 100 / fps) for index in range(count + 1)]
    return [10 * (end - start) for start, end in zip(ticks[:-1], ticks[1:], strict=True)]


def final_delay(count: int, fps: float) -> int:
    """Hold the last GIF frame to the intended end, measured in centiseconds."""
    if count < 1 or not 1 <= fps <= 100:
        raise ValueError("GIF requires at least one frame at 1 to 100 fps")
    # FFmpeg rounds each timestamp to the nearest tick, with ties rounded up.
    last_start = math.floor((count - 1) * 100 / fps + 0.5)
    return round(count * 100 / fps) - last_start
