"""Read-only view of the desktop theme: the Omarchy accent and Hyprland's corner rounding."""

import json
import re
import subprocess
import tomllib
from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter

THEME_DIR = Path("~/.local/state/omarchy/current/theme")
FALLBACK_ACCENT = "#FFD60A"
_HEX = re.compile(r"#[0-9A-Fa-f]{6}")

router = APIRouter()


def read_accent(theme_dir: Path) -> str | None:
    """``accent`` from the theme's colors.toml, or None if absent or not ``#RRGGBB``."""
    try:
        text = (theme_dir / "colors.toml").read_text(encoding="utf-8")
        accent = tomllib.loads(text).get("accent")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    return accent if isinstance(accent, str) and _HEX.fullmatch(accent) else None


def hyprctl_rounding() -> str:
    command = ["hyprctl", "getoption", "decoration:rounding", "-j"]
    return subprocess.run(command, capture_output=True, text=True, timeout=1, check=True).stdout


def read_rounding(query: Callable[[], str]) -> int | None:
    """Effective window rounding in px, or None when Hyprland cannot be asked."""
    try:
        value = json.loads(query())["int"]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None
    return value if isinstance(value, int) and 0 <= value <= 100 else None


def read_theme(
    theme_dir: Path, query: Callable[[], str] = hyprctl_rounding
) -> dict[str, str | int | None]:
    accent = read_accent(theme_dir)
    return {
        "accent": accent or FALLBACK_ACCENT,
        "rounding": read_rounding(query),
        "source": "omarchy" if accent else "fallback",
    }


@router.get("/api/theme")
def get_theme() -> dict[str, str | int | None]:
    return read_theme(THEME_DIR.expanduser())
