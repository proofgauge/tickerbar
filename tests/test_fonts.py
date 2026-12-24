"""Tests for font discovery, CJK detection, and text measurement."""

from __future__ import annotations

from tickerbar.fonts import contains_cjk, load_font, measure_text, resolve_font_path


def test_contains_cjk_detection() -> None:
    assert contains_cjk("東京株式市場") is True
    assert contains_cjk("ひらがな") is True
    assert contains_cjk("カタカナ") is True
    assert contains_cjk("NVDA +3.42%") is False


def test_resolve_and_load_roles() -> None:
    for role in ("sans-bold", "mono-bold", "condensed-bold", "serif-bold", "display-bold"):
        path = resolve_font_path(role)
        assert path is not None and path.exists()
        font = load_font(role, 24)
        w, h = measure_text("TICKER 123.45", font)
        assert w > 20 and h > 10


def test_cjk_font_fallback_measures() -> None:
    font = load_font("sans-bold", 24, text_hint="速報：日経平均")
    w, h = measure_text("速報：日経平均", font)
    assert w > 40 and h > 10


def test_measure_empty_text() -> None:
    font = load_font("sans-regular", 20)
    assert measure_text("", font) == (0, 0)
