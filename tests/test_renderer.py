"""Tests for all 6 tickerbar themes, sub-pixel scrolling, alpha transparency, and edge cases."""

from __future__ import annotations

import numpy as np
import pytest

from tickerbar.models import ChapterMarker, ThemeId, TickerConfig, TickerItem
from tickerbar.renderer import TickerRenderer, render_frame
from tickerbar.themes import THEMES, get_theme, list_themes


@pytest.mark.parametrize("theme_id", list(THEMES.keys()))
def test_all_six_themes_render_rgba(theme_id: ThemeId) -> None:
    cfg = TickerConfig(theme=theme_id, width=1280, height=96, duration=2.0)
    frame = render_frame(cfg, t=0.5)
    assert frame.mode == "RGBA"
    assert frame.size == (1280, 96)
    arr = np.array(frame)
    # Non-trivial visual content rendered
    assert arr[:, :, 3].max() > 200
    assert arr[:, :, :3].std() > 5.0


def test_unknown_theme_raises() -> None:
    with pytest.raises(ValueError, match="Unknown theme"):
        get_theme("nonexistent-theme")


def test_list_themes_has_six() -> None:
    assert len(list_themes()) == 6


def test_zero_speed_keeps_the_strip_stationary() -> None:
    config = TickerConfig(theme="minimal-dark", width=1000, height=84, scroll_speed=0, show_clock=False)
    renderer = TickerRenderer(config)
    assert renderer.render_frame(0.0).tobytes() == renderer.render_frame(0.5).tobytes()


def test_subpixel_scrolling_advances_frames() -> None:
    cfg = TickerConfig(theme="bloomberg-tape", width=1000, height=84, scroll_speed=150.0)
    ren = TickerRenderer(cfg)
    f0 = np.array(ren.render_frame(0.0))
    f1 = np.array(ren.render_frame(0.02))  # 3px shift
    f2 = np.array(ren.render_frame(0.50))  # 75px shift
    assert not np.array_equal(f0, f1)
    assert not np.array_equal(f0, f2)


def test_broadcast_news_alert_wipe_changes_frame() -> None:
    cfg_on = TickerConfig(theme="broadcast-news", width=1000, height=88, alert_flash=True, alert_interval=3.0)
    cfg_off = TickerConfig(theme="broadcast-news", width=1000, height=88, alert_flash=False, alert_interval=3.0)
    f_on = np.array(TickerRenderer(cfg_on).render_frame(0.30))
    f_off = np.array(TickerRenderer(cfg_off).render_frame(0.30))
    assert not np.array_equal(f_on, f_off)


def test_transparent_canvas_overlay_preserves_alpha() -> None:
    cfg = TickerConfig(
        theme="minimal-dark",
        width=1280,
        height=76,
        canvas_height=300,
        position="bottom",
        transparent=True,
    )
    frame = render_frame(cfg, t=0.0)
    assert frame.size == (1280, 300)
    arr = np.array(frame)
    # Top region above the bar must be completely transparent
    assert arr[:100, :, 3].max() == 0
    # Bottom region containing the bar must be opaque/translucent
    assert arr[-50:, :, 3].mean() > 180


def test_top_position_canvas_overlay() -> None:
    cfg = TickerConfig(
        theme="sport-scorebug",
        width=1280,
        height=84,
        canvas_height=300,
        position="top",
        transparent=True,
    )
    frame = render_frame(cfg, t=0.2)
    arr = np.array(frame)
    assert arr[:40, :, 3].mean() > 180
    assert arr[-100:, :, 3].max() == 0


def test_chapter_progress_animates_across_chapters() -> None:
    cfg = TickerConfig(
        theme="chapter-progress",
        width=1280,
        height=110,
        duration=4.0,
        animate_progress=True,
        progress_start=0.05,
        progress_end=0.95,
        chapters=[
            ChapterMarker("01 Start", 0, 100),
            ChapterMarker("02 Middle", 100, 200),
            ChapterMarker("03 End", 200, 300),
        ],
    )
    ren = TickerRenderer(cfg)
    f_start = np.array(ren.render_frame(0.0))
    f_end = np.array(ren.render_frame(3.9))
    assert not np.array_equal(f_start, f_end)


def test_history_chronicle_renders_custom_milestones() -> None:
    cfg = TickerConfig(
        theme="history-chronicle",
        width=1400,
        height=116,
        badge_text="EDO PERIOD",
        sub_badge="1603 – 1868",
        progress=0.65,
        animate_progress=False,
        chapters=[
            ChapterMarker("Sekigahara", 0, 50, era="FOUNDING", year="1600"),
            ChapterMarker("Genroku", 50, 150, era="GOLDEN AGE", year="1688"),
            ChapterMarker("Meiji", 150, 265, era="RESTORATION", year="1868"),
        ],
    )
    frame = render_frame(cfg, t=0.0)
    assert frame.size == (1400, 116)
    assert np.array(frame)[:, :, 3].max() > 200


def test_cjk_items_render_cleanly() -> None:
    cfg = TickerConfig(
        theme="broadcast-news",
        width=1280,
        height=92,
        badge_text="速報",
        sub_badge="LIVE",
        items=[TickerItem("日経平均株価が史上最高値を更新", category="経済")],
    )
    frame = render_frame(cfg, t=0.0)
    assert frame.size == (1280, 92)
    assert np.array(frame)[:, :, :3].std() > 5.0
