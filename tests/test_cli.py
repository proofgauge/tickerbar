"""Tests for the tickerbar CLI entry point."""

from __future__ import annotations

from pathlib import Path

from tickerbar.cli import _parse_item_arg, main


def test_parse_item_arg_shorthand() -> None:
    it = _parse_item_arg("NVDA|148.92|+3.42%")
    assert it.label == "NVDA"
    assert it.value == "148.92"
    assert it.delta == "+3.42%"
    assert it.direction == "up"

    it2 = _parse_item_arg("USD/JPY|153.42|-0.38%||FX")
    assert it2.direction == "down"
    assert it2.category == "FX"


def test_cli_themes_lists_all_six(capsys) -> None:
    rc = main(["themes"])
    assert rc == 0
    out = capsys.readouterr().out
    for tid in (
        "bloomberg-tape",
        "broadcast-news",
        "history-chronicle",
        "chapter-progress",
        "sport-scorebug",
        "minimal-dark",
    ):
        assert tid in out


def test_cli_render_png(tmp_path: Path) -> None:
    out = tmp_path / "cli_out.png"
    rc = main(
        [
            "render",
            "--theme",
            "bloomberg-tape",
            "--width",
            "800",
            "--item",
            "AAPL|242.10|+1.25%|up",
            "-o",
            str(out),
        ]
    )
    assert rc == 0
    assert out.exists() and out.stat().st_size > 1000


def test_cli_proof_sheet(tmp_path: Path) -> None:
    out = tmp_path / "sheet.png"
    rc = main(["proof-sheet", "--width", "1280", "-o", str(out)])
    assert rc == 0
    assert out.exists() and out.stat().st_size > 10_000
