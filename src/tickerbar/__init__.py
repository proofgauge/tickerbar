"""tickerbar — Broadcast scrolling tickers, breaking-news crawlers, stat ribbons, and chapter progress bars."""

from tickerbar.export import export_animation, export_png
from tickerbar.models import (
    ChapterMarker,
    RenderSpec,
    ThemeId,
    TickerConfig,
    TickerItem,
)
from tickerbar.renderer import TickerRenderer, render_frame
from tickerbar.themes import THEMES, get_theme, list_themes

__version__ = "1.0.0"

__all__ = [
    "__version__",
    "ChapterMarker",
    "RenderSpec",
    "THEMES",
    "ThemeId",
    "TickerConfig",
    "TickerItem",
    "TickerRenderer",
    "export_animation",
    "export_png",
    "get_theme",
    "list_themes",
    "render_frame",
]
