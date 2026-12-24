"""Six curated broadcast and editorial ticker themes."""

from __future__ import annotations

from dataclasses import dataclass

from tickerbar.models import ChapterMarker, ThemeId, TickerItem

RGBA = tuple[int, int, int, int]


@dataclass(frozen=True, slots=True)
class ThemeSpec:
    id: ThemeId
    name: str
    tagline: str
    mode: str  # "scroll" | "timeline" | "chapters" | "scorebug"
    bg_top: RGBA
    bg_bottom: RGBA
    surface: RGBA
    accent: RGBA
    accent_secondary: RGBA
    text_primary: RGBA
    text_muted: RGBA
    border: RGBA
    up_color: RGBA
    down_color: RGBA
    up_bg: RGBA
    down_bg: RGBA
    badge_bg: RGBA
    badge_text: RGBA
    default_badge: str
    default_sub_badge: str
    default_clock: str
    default_height: int
    default_speed: float
    font_label: str
    font_value: str
    font_badge: str


THEMES: dict[ThemeId, ThemeSpec] = {
    "bloomberg-tape": ThemeSpec(
        id="bloomberg-tape",
        name="Bloomberg Tape",
        tagline="Financial market ticker with live symbol quotes and up/down delta pills",
        mode="scroll",
        bg_top=(11, 14, 20, 246),
        bg_bottom=(7, 9, 13, 250),
        surface=(22, 27, 36, 255),
        accent=(245, 158, 11, 255),       # Terminal amber
        accent_secondary=(56, 189, 248, 255),
        text_primary=(244, 247, 252, 255),
        text_muted=(148, 163, 184, 255),
        border=(245, 158, 11, 210),
        up_color=(16, 185, 129, 255),     # Emerald green
        down_color=(244, 63, 94, 255),    # Crimson red
        up_bg=(16, 185, 129, 38),
        down_bg=(244, 63, 94, 40),
        badge_bg=(245, 158, 11, 255),
        badge_text=(10, 12, 16, 255),
        default_badge="MARKETS",
        default_sub_badge="LIVE TAPE",
        default_clock="16:42:08 EST",
        default_height=88,
        default_speed=155.0,
        font_label="sans-bold",
        font_value="mono-bold",
        font_badge="condensed-bold",
    ),
    "broadcast-news": ThemeSpec(
        id="broadcast-news",
        name="Broadcast News",
        tagline="Breaking-news lower crawler with alert wipe, category tags, and live clock",
        mode="scroll",
        bg_top=(12, 20, 42, 248),
        bg_bottom=(8, 13, 28, 252),
        surface=(23, 35, 68, 255),
        accent=(220, 38, 38, 255),        # Broadcast crimson
        accent_secondary=(250, 204, 21, 255),  # Breaking yellow
        text_primary=(248, 250, 252, 255),
        text_muted=(165, 180, 208, 255),
        border=(220, 38, 38, 240),
        up_color=(34, 197, 94, 255),
        down_color=(239, 68, 68, 255),
        up_bg=(34, 197, 94, 40),
        down_bg=(239, 68, 68, 40),
        badge_bg=(220, 38, 38, 255),
        badge_text=(255, 255, 255, 255),
        default_badge="BREAKING",
        default_sub_badge="LIVE",
        default_clock="UTC 07:42",
        default_height=92,
        default_speed=145.0,
        font_label="sans-semibold",
        font_value="mono-medium",
        font_badge="condensed-bold",
    ),
    "history-chronicle": ThemeSpec(
        id="history-chronicle",
        name="History Chronicle",
        tagline="Archival documentary era timeline ribbon with gold-leaf progress and milestone diamonds",
        mode="timeline",
        bg_top=(23, 19, 15, 246),
        bg_bottom=(14, 11, 9, 252),
        surface=(38, 31, 24, 255),
        accent=(209, 171, 98, 255),       # Brushed antique gold
        accent_secondary=(240, 216, 160, 255),
        text_primary=(244, 236, 222, 255),
        text_muted=(156, 140, 118, 255),
        border=(209, 171, 98, 175),
        up_color=(209, 171, 98, 255),
        down_color=(180, 96, 72, 255),
        up_bg=(209, 171, 98, 36),
        down_bg=(180, 96, 72, 36),
        badge_bg=(34, 27, 20, 255),
        badge_text=(235, 205, 142, 255),
        default_badge="ROMAN EMPIRE",
        default_sub_badge="27 BCE – 476 CE",
        default_clock="IMPERIAL ERA",
        default_height=116,
        default_speed=0.0,
        font_label="serif-bold",
        font_value="mono-medium",
        font_badge="serif-bold",
    ),
    "chapter-progress": ThemeSpec(
        id="chapter-progress",
        name="Chapter Progress",
        tagline="YouTube segmented chapter progress bar with active glow and timecode readout",
        mode="chapters",
        bg_top=(15, 19, 27, 244),
        bg_bottom=(10, 13, 19, 250),
        surface=(30, 39, 54, 255),
        accent=(56, 189, 248, 255),       # Luminous sky cyan
        accent_secondary=(129, 140, 248, 255),
        text_primary=(245, 248, 255, 255),
        text_muted=(148, 163, 184, 255),
        border=(148, 163, 184, 65),
        up_color=(56, 189, 248, 255),
        down_color=(244, 63, 94, 255),
        up_bg=(56, 189, 248, 36),
        down_bg=(244, 63, 94, 36),
        badge_bg=(56, 189, 248, 32),
        badge_text=(125, 211, 252, 255),
        default_badge="CHAPTER",
        default_sub_badge="TIMELINE",
        default_clock="08:42 / 24:15",
        default_height=112,
        default_speed=0.0,
        font_label="display-bold",
        font_value="mono-bold",
        font_badge="mono-bold",
    ),
    "sport-scorebug": ThemeSpec(
        id="sport-scorebug",
        name="Sport Scorebug",
        tagline="High-energy compact broadcast stat and metric ribbon with angled bevel accents",
        mode="scorebug",
        bg_top=(16, 20, 28, 248),
        bg_bottom=(9, 12, 18, 252),
        surface=(26, 33, 46, 255),
        accent=(34, 211, 238, 255),       # Electric cyan
        accent_secondary=(163, 230, 53, 255),  # Neon lime
        text_primary=(250, 252, 255, 255),
        text_muted=(148, 163, 184, 255),
        border=(34, 211, 238, 190),
        up_color=(163, 230, 53, 255),
        down_color=(251, 113, 133, 255),
        up_bg=(163, 230, 53, 34),
        down_bg=(251, 113, 133, 34),
        badge_bg=(34, 211, 238, 255),
        badge_text=(8, 12, 18, 255),
        default_badge="LIVE STATS",
        default_sub_badge="Q4 • 02:18",
        default_clock="FINAL LAP",
        default_height=84,
        default_speed=165.0,
        font_label="condensed-bold",
        font_value="mono-bold",
        font_badge="condensed-bold",
    ),
    "minimal-dark": ThemeSpec(
        id="minimal-dark",
        name="Minimal Dark",
        tagline="Sleek editorial frosted bottom bar with hairline border and serene typography",
        mode="scroll",
        bg_top=(17, 19, 24, 234),
        bg_bottom=(13, 15, 20, 240),
        surface=(28, 31, 39, 245),
        accent=(167, 139, 250, 255),      # Editorial violet
        accent_secondary=(52, 211, 153, 255),
        text_primary=(238, 240, 245, 255),
        text_muted=(142, 148, 162, 255),
        border=(255, 255, 255, 36),
        up_color=(52, 211, 153, 255),
        down_color=(248, 113, 113, 255),
        up_bg=(52, 211, 153, 28),
        down_bg=(248, 113, 113, 28),
        badge_bg=(30, 33, 42, 255),
        badge_text=(226, 230, 240, 255),
        default_badge="EDITION",
        default_sub_badge="NO. 42",
        default_clock="TOKYO 16:40",
        default_height=76,
        default_speed=115.0,
        font_label="sans-medium",
        font_value="mono-regular",
        font_badge="mono-medium",
    ),
}


def get_theme(theme_id: str) -> ThemeSpec:
    """Look up a theme by id, raising ValueError for unknown themes."""
    if theme_id not in THEMES:
        valid = ", ".join(THEMES.keys())
        raise ValueError(f"Unknown theme {theme_id!r}. Valid themes: {valid}")
    return THEMES[theme_id]  # type: ignore[index]


def list_themes() -> list[ThemeSpec]:
    """Return all registered themes in presentation order."""
    return list(THEMES.values())


def default_items_for_theme(theme_id: ThemeId) -> list[TickerItem]:
    """Curated realistic sample items for a theme when none are supplied."""
    if theme_id == "bloomberg-tape":
        return [
            TickerItem("NVDA", "148.92", "+3.42%", "up"),
            TickerItem("SPX", "6,118.40", "+0.64%", "up"),
            TickerItem("NDX", "21,840.15", "+1.18%", "up"),
            TickerItem("USD/JPY", "153.42", "-0.38%", "down"),
            TickerItem("US10Y", "4.28%", "-0.04%", "down"),
            TickerItem("GOLD", "2,742.60", "+0.91%", "up"),
            TickerItem("BTC", "104,280", "+2.15%", "up"),
            TickerItem("NIKKEI", "39,812.50", "+0.77%", "up"),
        ]
    if theme_id == "broadcast-news":
        return [
            TickerItem(
                "Central banks signal coordinated liquidity review ahead of Q1 policy summit",
                category="ECONOMY",
            ),
            TickerItem(
                "Deep-sea fiber consortium completes trans-Pacific 400 Tbps backbone link",
                category="TECH",
            ),
            TickerItem(
                "European Space Agency confirms sample-return trajectory burn nominal",
                category="SCIENCE",
            ),
            TickerItem(
                "Global container freight index eases 4.2% as Suez transit times stabilize",
                category="TRADE",
            ),
        ]
    if theme_id == "sport-scorebug":
        return [
            TickerItem("LAL", "108", "+6", "up", category="NBA"),
            TickerItem("BOS", "102", "-6", "down", category="NBA"),
            TickerItem("FG%", "54.2%", "+3.1%", "up"),
            TickerItem("3PT", "14/31", "45.2%", "up"),
            TickerItem("PACE", "101.4", "+2.8", "up"),
            TickerItem("WIN PROB", "78.4%", "+11.2%", "up"),
        ]
    # minimal-dark (and fallback)
    return [
        TickerItem("THE ANATOMY OF LATE-BRONZE AGE TRADE NETWORKS", value="PART III", category="ESSAY"),
        TickerItem("SOURCES: AMARNA LETTERS, ULU BURUN CARGO MANIFEST", value="ARCHIVAL", category="NOTES"),
        TickerItem("NEXT CHAPTER: THE SEA PEOPLES & SYSTEM COLLAPSE", value="14:20", category="UP NEXT"),
    ]


def default_chapters_for_theme(theme_id: ThemeId) -> list[ChapterMarker]:
    """Curated sample chapters / historical milestones for timeline modes."""
    if theme_id == "history-chronicle":
        return [
            ChapterMarker("Principate", 0, 144, era="EARLY EMPIRE", year="27 BCE", subtitle="Augustus"),
            ChapterMarker("Peak Extent", 144, 340, era="HIGH EMPIRE", year="117 CE", subtitle="Trajan"),
            ChapterMarker("Edict of Milan", 340, 422, era="LATE ANTIQUITY", year="313 CE", subtitle="Constantine"),
            ChapterMarker("Division", 422, 503, era="EAST & WEST", year="395 CE", subtitle="Theodosius"),
            ChapterMarker("Fall of West", 503, 580, era="TRANSITION", year="476 CE", subtitle="Ravenna"),
        ]
    return [
        ChapterMarker("01  The Hook & Stakes", 0, 165),
        ChapterMarker("02  How the Market Broke", 165, 420),
        ChapterMarker("03  Inside the Data Model", 420, 760),
        ChapterMarker("04  The Turning Point", 760, 1110),
        ChapterMarker("05  What Comes Next", 1110, 1455),
    ]
