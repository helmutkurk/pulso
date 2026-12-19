import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pulso.api import create_app, theme


def rounding(value: str) -> Callable[[], str]:
    return lambda: value


def no_hyprland() -> str:
    raise FileNotFoundError("hyprctl")


def write_colors(folder: Path, text: str) -> None:
    (folder / "colors.toml").write_text(text, encoding="utf-8")


def test_reads_accent_and_rounding(tmp_path: Path) -> None:
    write_colors(tmp_path, 'mode = "dark"\naccent = "#82FB9C"\n')
    assert theme.read_theme(tmp_path, rounding('{"int": 8}')) == {
        "accent": "#82FB9C",
        "rounding": 8,
        "source": "omarchy",
    }


@pytest.mark.parametrize("text", [None, "not toml [", 'accent = "red; }"', "accent = 3"])
def test_unusable_theme_falls_back(tmp_path: Path, text: str | None) -> None:
    if text is not None:
        write_colors(tmp_path, text)
    assert theme.read_theme(tmp_path, no_hyprland) == {
        "accent": "#FFD60A",
        "rounding": None,
        "source": "fallback",
    }


@pytest.mark.parametrize("output", ["", "{}", "[]", '{"int": -1}', '{"int": "8"}'])
def test_unusable_rounding_is_none(output: str) -> None:
    assert theme.read_rounding(rounding(output)) is None


def test_slow_hyprctl_is_ignored() -> None:
    def hang() -> str:
        raise subprocess.TimeoutExpired("hyprctl", 1)

    assert theme.read_rounding(hang) is None


def test_endpoint_reads_at_request_time(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(theme, "THEME_DIR", tmp_path)
    client = TestClient(
        create_app(tmp_path / "p.db", web_dist=tmp_path), base_url="http://127.0.0.1"
    )
    assert client.get("/api/theme").json()["source"] == "fallback"
    write_colors(tmp_path, 'accent = "#112233"')
    assert client.get("/api/theme").json()["accent"] == "#112233"
