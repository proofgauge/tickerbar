"""Core data models for tickerbar."""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

from tickerbar._output import staged_output

ThemeId = Literal[
    "bloomberg-tape",
    "broadcast-news",
    "history-chronicle",
    "chapter-progress",
    "sport-scorebug",
    "minimal-dark",
]

Direction = Literal["up", "down", "flat"]
Position = Literal["bar", "bottom", "top"]


@dataclass(slots=True)
class TickerItem:
    """A single ticker entry for scrolling tapes, news crawlers, or stat ribbons."""

    label: str
    value: str = ""
    delta: str = ""
    direction: Direction = "flat"
    category: str = ""
    accent: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TickerItem:
        direction = data.get("direction", "flat")
        if direction not in ("up", "down", "flat"):
            direction = "flat"
        return cls(
            label=str(data.get("label", "")),
            value=str(data.get("value", "")),
            delta=str(data.get("delta", "")),
            direction=direction,
            category=str(data.get("category", "")),
            accent=data.get("accent"),
        )


@dataclass(slots=True)
class ChapterMarker:
    """A milestone or chapter marker for timeline and segmented progress bars."""

    title: str
    start_sec: float
    end_sec: float
    era: str = ""
    year: str = ""
    subtitle: str = ""

    @property
    def duration(self) -> float:
        return max(0.001, self.end_sec - self.start_sec)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ChapterMarker:
        return cls(
            title=str(data.get("title", "")),
            start_sec=float(data.get("start_sec", 0.0)),
            end_sec=float(data.get("end_sec", 10.0)),
            era=str(data.get("era", "")),
            year=str(data.get("year", "")),
            subtitle=str(data.get("subtitle", "")),
        )


@dataclass(slots=True)
class TickerConfig:
    """Complete configuration for a tickerbar render."""

    theme: ThemeId = "bloomberg-tape"
    width: int = 1920
    height: int = 96
    canvas_height: int | None = None
    position: Position = "bar"
    fps: int = 30
    duration: float = 6.0
    scroll_speed: float = 140.0
    badge_text: str = ""
    sub_badge: str = ""
    clock_text: str = ""
    show_clock: bool = True
    alert_flash: bool = True
    alert_interval: float = 4.0
    progress: float | None = None
    animate_progress: bool = True
    progress_start: float = 0.08
    progress_end: float = 0.92
    transparent: bool = True
    bg_color: str = "#0B0E14"
    margin_x: int = 0
    margin_y: int = 0
    items: list[TickerItem] = field(default_factory=list)
    chapters: list[ChapterMarker] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.width < 320:
            raise ValueError("width must be at least 320px")
        if self.height < 48:
            raise ValueError("height must be at least 48px")
        if self.fps < 1 or self.fps > 120:
            raise ValueError("fps must be between 1 and 120")
        if not math.isfinite(self.duration) or self.duration <= 0:
            raise ValueError("duration must be finite and positive")
        values = (self.progress, self.progress_start, self.progress_end)
        if any(p is not None and not math.isfinite(p) for p in values):
            raise ValueError("progress values must be finite")
        if self.canvas_height is not None and self.canvas_height < self.height:
            raise ValueError("canvas_height must be >= height")
        if self.margin_x < 0 or self.width - 2 * self.margin_x < 320:
            raise ValueError("margin_x must be non-negative and leave at least 320px for the bar")
        if self.margin_y < 0 or (
            self.position in ("top", "bottom") and self.height + self.margin_y > self.output_height
        ):
            raise ValueError("margin_y must be non-negative and fit the bar within the canvas")

    @property
    def output_height(self) -> int:
        if self.canvas_height is not None:
            return self.canvas_height
        return self.height

    @property
    def total_frames(self) -> int:
        return max(1, int(round(self.duration * self.fps)))

    def to_dict(self) -> dict[str, Any]:
        return {
            "theme": self.theme,
            "width": self.width,
            "height": self.height,
            "canvas_height": self.canvas_height,
            "position": self.position,
            "fps": self.fps,
            "duration": self.duration,
            "scroll_speed": self.scroll_speed,
            "badge_text": self.badge_text,
            "sub_badge": self.sub_badge,
            "clock_text": self.clock_text,
            "show_clock": self.show_clock,
            "alert_flash": self.alert_flash,
            "alert_interval": self.alert_interval,
            "progress": self.progress,
            "animate_progress": self.animate_progress,
            "progress_start": self.progress_start,
            "progress_end": self.progress_end,
            "transparent": self.transparent,
            "bg_color": self.bg_color,
            "margin_x": self.margin_x,
            "margin_y": self.margin_y,
            "items": [item.to_dict() for item in self.items],
            "chapters": [ch.to_dict() for ch in self.chapters],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TickerConfig:
        raw_items = data.get("items", [])
        raw_chapters = data.get("chapters", [])
        for key, entries in (("items", raw_items), ("chapters", raw_chapters)):
            if not isinstance(entries, list) or any(not isinstance(e, dict) for e in entries):
                raise ValueError(f"{key} must be an array of objects")
        return cls(
            theme=data.get("theme", "bloomberg-tape"),
            width=int(data.get("width", 1920)),
            height=int(data.get("height", 96)),
            canvas_height=(
                int(data["canvas_height"]) if data.get("canvas_height") is not None else None
            ),
            position=data.get("position", "bar"),
            fps=int(data.get("fps", 30)),
            duration=float(data.get("duration", 6.0)),
            scroll_speed=float(data.get("scroll_speed", 140.0)),
            badge_text=str(data.get("badge_text", "")),
            sub_badge=str(data.get("sub_badge", "")),
            clock_text=str(data.get("clock_text", "")),
            show_clock=bool(data.get("show_clock", True)),
            alert_flash=bool(data.get("alert_flash", True)),
            alert_interval=float(data.get("alert_interval", 4.0)),
            progress=float(data["progress"]) if data.get("progress") is not None else None,
            animate_progress=bool(data.get("animate_progress", True)),
            progress_start=float(data.get("progress_start", 0.08)),
            progress_end=float(data.get("progress_end", 0.92)),
            transparent=bool(data.get("transparent", True)),
            bg_color=str(data.get("bg_color", "#0B0E14")),
            margin_x=int(data.get("margin_x", 0)),
            margin_y=int(data.get("margin_y", 0)),
            items=[TickerItem.from_dict(it) for it in raw_items],
            chapters=[ChapterMarker.from_dict(ch) for ch in raw_chapters],
        )

    @classmethod
    def from_json_file(cls, path: str | Path) -> TickerConfig:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("Expected a JSON object for the ticker configuration")
        return cls.from_dict(payload)

    def to_json_file(self, path: str | Path) -> None:
        """Save complete JSON beside the destination before replacing the previous file."""
        text = json.dumps(self.to_dict(), indent=2, ensure_ascii=False, allow_nan=False)
        with staged_output(Path(path)) as staged:
            if staged.write_text(text, encoding="utf-8") != len(text):
                raise OSError("Incomplete configuration write")


@dataclass(slots=True)
class RenderSpec:
    """Output specification for file export."""

    output_path: Path
    format: Literal["png", "gif", "webm", "mp4"] = "png"
    time_sec: float = 0.0
    crf: int = 24
    bitrate: str = "4M"
