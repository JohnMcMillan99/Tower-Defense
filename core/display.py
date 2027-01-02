"""Player display mode. Settings edits a copy; menus and play share it."""
from __future__ import annotations

import json
import os
from typing import Dict, List, Optional, Tuple

from config import DISPLAY_CONFIG

SIZE_CHOICES: List[Tuple[str, str]] = [
    ("desktop", "Desktop"),
    ("1280x720", "1280 × 720"),
    ("1600x900", "1600 × 900"),
    ("1920x1080", "1920 × 1080"),
]

SIZE_PIXELS = {
    "1280x720": (1280, 720),
    "1600x900": (1600, 900),
    "1920x1080": (1920, 1080),
}

_ACTIVE = {
    "fullscreen": bool(DISPLAY_CONFIG.get("fullscreen", True)),
    "size": "desktop",
}
_DESKTOP = None


def default_display_path() -> str:
    return os.path.normpath(
        os.path.join(os.path.dirname(__file__), "..", "saves", "display.json")
    )


def normalize_size(size_id: Optional[str]) -> str:
    raw = str(size_id or "desktop").strip().lower().replace(" ", "").replace("×", "x")
    if raw in SIZE_PIXELS or raw == "desktop":
        return raw
    return "desktop"


def defaults() -> Dict[str, object]:
    return {
        "fullscreen": bool(DISPLAY_CONFIG.get("fullscreen", True)),
        "size": "desktop",
    }


def active_mode() -> Dict[str, object]:
    return dict(_ACTIVE)


def set_active(fullscreen: bool, size: str) -> None:
    _ACTIVE["fullscreen"] = bool(fullscreen)
    _ACTIVE["size"] = normalize_size(size)


def desktop_size(fallback: Tuple[int, int] = (1280, 800)) -> Tuple[int, int]:
    """Cache the first real desktop size so later windowed modes do not shrink it."""
    global _DESKTOP
    if _DESKTOP:
        return _DESKTOP
    try:
        import pygame

        info = pygame.display.Info()
        dw, dh = int(info.current_w or 0), int(info.current_h or 0)
    except Exception:
        dw, dh = 0, 0
    if dw <= 0 or dh <= 0:
        return fallback
    _DESKTOP = (dw, dh)
    return _DESKTOP


def resolve_mode(
    fullscreen: Optional[bool] = None,
    size: Optional[str] = None,
    desktop: Optional[Tuple[int, int]] = None,
    web_mode: bool = False,
) -> Tuple[Optional[Tuple[int, int]], int]:
    """Return (width, height) and pygame flags. Web stays on the page canvas."""
    if web_mode:
        return None, 0
    mode = active_mode()
    use_full = bool(mode["fullscreen"] if fullscreen is None else fullscreen)
    size_id = normalize_size(mode["size"] if size is None else size)
    dw, dh = desktop if desktop is not None else desktop_size()
    dw, dh = max(1, int(dw)), max(1, int(dh))
    if use_full:
        return (dw, dh), _fullscreen_flag()
    if size_id == "desktop":
        # Leave a little room for the window frame so footer buttons stay visible.
        return (max(960, min(dw, dw - 16)), max(640, min(dh, dh - 48))), 0
    want_w, want_h = SIZE_PIXELS[size_id]
    return (max(960, min(want_w, dw)), max(640, min(want_h, dh))), 0


def _fullscreen_flag() -> int:
    try:
        import pygame

        return int(pygame.FULLSCREEN)
    except Exception:
        return 0


class DisplayStore:
    """In-memory display mode. Optional JSON path so Settings survives a restart."""

    def __init__(self, path: Optional[str] = None):
        self.path = path
        mode = defaults()
        self.fullscreen = bool(mode["fullscreen"])
        self.size = str(mode["size"])
        self.auto_merge = False
        if path:
            self.load()
        self.apply_active()

    def apply_active(self) -> None:
        set_active(self.fullscreen, self.size)

    def set_fullscreen(self, fullscreen: bool) -> None:
        self.fullscreen = bool(fullscreen)
        self.apply_active()
        self.persist()

    def toggle_fullscreen(self) -> bool:
        self.set_fullscreen(not self.fullscreen)
        return self.fullscreen

    def set_size(self, size_id: str) -> None:
        self.size = normalize_size(size_id)
        # Picking a window size leaves fullscreen so the choice is visible.
        self.fullscreen = False
        self.apply_active()
        self.persist()

    def set_auto_merge(self, on: bool) -> None:
        self.auto_merge = bool(on)
        self.persist()

    def reset(self) -> None:
        mode = defaults()
        self.fullscreen = bool(mode["fullscreen"])
        self.size = str(mode["size"])
        self.apply_active()
        self.persist()

    def load(self) -> None:
        if not self.path or not os.path.isfile(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(data, dict):
            return
        self.auto_merge = data.get("auto_merge") is True
        if "fullscreen" in data:
            self.fullscreen = bool(data.get("fullscreen"))
        if "size" in data:
            self.size = normalize_size(str(data.get("size") or "desktop"))

    def persist(self) -> None:
        if not self.path:
            return
        folder = os.path.dirname(self.path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            data = {"fullscreen": self.fullscreen, "size": self.size}
            if self.auto_merge:
                data["auto_merge"] = True
            json.dump(data, fh, indent=2)
        os.replace(tmp, self.path)
