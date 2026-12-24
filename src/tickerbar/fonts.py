"""Smart broadcast & editorial font resolution with graceful CJK and system fallback."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

FONT_SEARCH_ROOTS: tuple[Path, ...] = (
    Path("/usr/share/fonts/truetype/sand-box/google"),
    Path("/usr/share/fonts/opentype/noto"),
    Path("/usr/share/fonts/truetype/dejavu"),
    Path("/usr/share/fonts"),
    Path("/Library/Fonts"),
    Path.home() / ".local/share/fonts",
)

# Role -> ordered candidate filenames
FONT_CANDIDATES: dict[str, tuple[str, ...]] = {
    "sans-regular": (
        "Inter-Regular.ttf",
        "IBMPlexSans-Regular.ttf",
        "PlusJakartaSans-Regular.ttf",
        "Barlow-Regular.ttf",
        "Roboto-Regular.ttf",
        "DejaVuSans.ttf",
    ),
    "sans-medium": (
        "Inter-Medium.ttf",
        "IBMPlexSans-Medium.ttf",
        "PlusJakartaSans-Medium.ttf",
        "Barlow-Medium.ttf",
        "Roboto-Medium.ttf",
        "DejaVuSans.ttf",
    ),
    "sans-semibold": (
        "Inter-SemiBold.ttf",
        "IBMPlexSans-SemiBold.ttf",
        "PlusJakartaSans-SemiBold.ttf",
        "Barlow-SemiBold.ttf",
        "Roboto-Medium.ttf",
        "DejaVuSans-Bold.ttf",
    ),
    "sans-bold": (
        "Inter-Bold.ttf",
        "IBMPlexSans-Bold.ttf",
        "PlusJakartaSans-Bold.ttf",
        "Barlow-Bold.ttf",
        "Roboto-Bold.ttf",
        "DejaVuSans-Bold.ttf",
    ),
    "condensed-bold": (
        "BarlowCondensed-Bold.ttf",
        "BarlowCondensed-ExtraBold.ttf",
        "Oswald-Bold.ttf",
        "RobotoCondensed-Bold.ttf",
        "IBMPlexSansCondensed-Bold.ttf",
        "DejaVuSans-Bold.ttf",
    ),
    "condensed-semibold": (
        "BarlowCondensed-SemiBold.ttf",
        "Oswald-SemiBold.ttf",
        "RobotoCondensed-SemiBold.ttf",
        "IBMPlexSansCondensed-SemiBold.ttf",
        "DejaVuSans-Bold.ttf",
    ),
    "mono-regular": (
        "JetBrainsMono-Regular.ttf",
        "IBMPlexMono-Regular.ttf",
        "RobotoMono-Regular.ttf",
        "DejaVuSansMono.ttf",
    ),
    "mono-medium": (
        "JetBrainsMono-Medium.ttf",
        "IBMPlexMono-Medium.ttf",
        "RobotoMono-Medium.ttf",
        "DejaVuSansMono.ttf",
    ),
    "mono-bold": (
        "JetBrainsMono-Bold.ttf",
        "IBMPlexMono-Bold.ttf",
        "RobotoMono-Bold.ttf",
        "DejaVuSansMono-Bold.ttf",
    ),
    "serif-bold": (
        "Cinzel-Bold.ttf",
        "PlayfairDisplay-Bold.ttf",
        "CormorantGaramond-Bold.ttf",
        "IBMPlexSerif-Bold.ttf",
        "DejaVuSerif-Bold.ttf",
    ),
    "serif-semibold": (
        "Cinzel-SemiBold.ttf",
        "PlayfairDisplay-SemiBold.ttf",
        "CormorantGaramond-SemiBold.ttf",
        "IBMPlexSerif-SemiBold.ttf",
        "DejaVuSerif-Bold.ttf",
    ),
    "serif-regular": (
        "CormorantGaramond-Medium.ttf",
        "PlayfairDisplay-Regular.ttf",
        "IBMPlexSerif-Regular.ttf",
        "DejaVuSerif.ttf",
    ),
    "display-bold": (
        "SpaceGrotesk-Bold.ttf",
        "PlusJakartaSans-ExtraBold.ttf",
        "Inter-ExtraBold.ttf",
        "DejaVuSans-Bold.ttf",
    ),
    "cjk-bold": (
        "NotoSansCJK-Bold.ttc",
        "NotoSerifCJK-Bold.ttc",
    ),
    "cjk-regular": (
        "NotoSansCJK-Regular.ttc",
        "NotoSerifCJK-Regular.ttc",
    ),
}


@lru_cache(maxsize=1)
def _build_font_index() -> dict[str, Path]:
    index: dict[str, Path] = {}
    for root in FONT_SEARCH_ROOTS:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if path.is_file() and path.suffix.lower() in (".ttf", ".otf", ".ttc"):
                index.setdefault(path.name, path)
    return index


def contains_cjk(text: str) -> bool:
    """Return True if text contains CJK Unified Ideographs, Hiragana, or Katakana."""
    for ch in text:
        code = ord(ch)
        if (
            0x3040 <= code <= 0x30FF
            or 0x3400 <= code <= 0x4DBF
            or 0x4E00 <= code <= 0x9FFF
            or 0xAC00 <= code <= 0xD7AF
        ):
            return True
    return False


@lru_cache(maxsize=256)
def resolve_font_path(role: str) -> Path | None:
    index = _build_font_index()
    for name in FONT_CANDIDATES.get(role, ()):
        if name in index:
            return index[name]
    for fallback in ("DejaVuSans-Bold.ttf", "DejaVuSans.ttf"):
        if fallback in index:
            return index[fallback]
    return None


@lru_cache(maxsize=512)
def load_font(role: str, size: int, text_hint: str = "") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a FreeType font for a semantic role, switching to CJK font if needed."""
    effective_role = role
    if text_hint and contains_cjk(text_hint):
        effective_role = "cjk-bold" if ("bold" in role or "semibold" in role) else "cjk-regular"
    path = resolve_font_path(effective_role)
    if path is not None:
        try:
            return ImageFont.truetype(str(path), size=max(8, int(size)))
        except OSError:
            pass
    return ImageFont.load_default()


def measure_text(
    text: str, font: ImageFont.FreeTypeFont | ImageFont.ImageFont
) -> tuple[int, int]:
    """Return (width, height) in pixels for text using accurate FreeType bounding box."""
    if not text:
        return (0, 0)
    bbox = font.getbbox(text)
    return (max(0, int(bbox[2] - bbox[0])), max(0, int(bbox[3] - bbox[1])))
