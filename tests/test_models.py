"""Tests for tickerbar data models and config serialization."""

from __future__ import annotations

from pathlib import Path

import pytest

from tickerbar.models import ChapterMarker, TickerConfig, TickerItem


def test_ticker_item_roundtrip() -> None:
    item = TickerItem("NVDA", "148.92", "+3.42%", "up", category="TECH", accent="#10B981")
    data = item.to_dict()
    rebuilt = TickerItem.from_dict(data)
    assert rebuilt == item


def test_ticker_item_invalid_direction_defaults_flat() -> None:
    rebuilt = TickerItem.from_dict({"label": "SPX", "direction": "sideways"})
    assert rebuilt.direction == "flat"


def test_chapter_marker_duration_and_roundtrip() -> None:
    ch = ChapterMarker("Principate", 10.0, 55.0, era="EARLY EMPIRE", year="27 BCE")
    assert ch.duration == 45.0
    assert ChapterMarker.from_dict(ch.to_dict()) == ch


def test_chapter_marker_zero_duration_clamped() -> None:
    ch = ChapterMarker("Instant", 20.0, 20.0)
    assert ch.duration > 0


def test_config_validation_bounds() -> None:
    with pytest.raises(ValueError, match="width"):
        TickerConfig(width=200)
    with pytest.raises(ValueError, match="height"):
        TickerConfig(height=24)
    with pytest.raises(ValueError, match="fps"):
        TickerConfig(fps=0)
    with pytest.raises(ValueError, match="duration"):
        TickerConfig(duration=0.0)
    with pytest.raises(ValueError, match="canvas_height"):
        TickerConfig(height=100, canvas_height=80)


def test_config_json_file_roundtrip(tmp_path: Path) -> None:
    cfg = TickerConfig(
        theme="broadcast-news",
        width=1280,
        height=90,
        canvas_height=720,
        position="bottom",
        fps=24,
        duration=3.5,
        items=[TickerItem("Headline one", category="WORLD")],
        chapters=[ChapterMarker("Intro", 0, 30)],
    )
    path = tmp_path / "cfg.json"
    cfg.to_json_file(path)
    loaded = TickerConfig.from_json_file(path)
    assert loaded.theme == "broadcast-news"
    assert loaded.output_height == 720
    assert loaded.total_frames == int(round(3.5 * 24))
    assert len(loaded.items) == 1
    assert loaded.items[0].category == "WORLD"
