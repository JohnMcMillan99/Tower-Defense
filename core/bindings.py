"""Named input actions. Defaults live in BINDINGS_CONFIG; Settings edits a copy."""
from __future__ import annotations

import json
import os
from typing import Dict, List, Optional, Tuple

from config import BINDINGS_CONFIG

ACTION_META: List[Tuple[str, str]] = [
    ("pause", "Pause / back"),
    ("confirm", "Confirm (merge / Compile)"),
    ("cancel", "Cancel selection"),
    ("next_wave", "Next wave"),
    ("auto", "Toggle Auto"),
    ("reroll", "Reroll shop / offer"),
    ("rotate_ccw", "Rotate tile left"),
    ("rotate_cw", "Rotate tile right"),
    ("loot_1", "Loot slot 1"),
    ("loot_2", "Loot slot 2"),
    ("loot_3", "Loot slot 3"),
    ("loot_4", "Loot slot 4"),
    ("cycle_target", "Cycle tower targeting"),
]

_ALIASES = {
    "esc": "escape",
    "enter": "return",
    "ret": "return",
}


def default_bindings_path() -> str:
    return os.path.normpath(
        os.path.join(os.path.dirname(__file__), "..", "saves", "bindings.json")
    )


def normalize_key_name(name: str) -> str:
    raw = (name or "").strip().lower()
    return _ALIASES.get(raw, raw)


def defaults() -> Dict[str, str]:
    return {action: normalize_key_name(str(BINDINGS_CONFIG.get(action, ""))) for action, _ in ACTION_META}


def pygame_key_name(key_code: int) -> str:
    import pygame

    return normalize_key_name(pygame.key.name(int(key_code)))


class BindingsStore:
    """In-memory map. Optional JSON path so Settings survives a restart."""

    def __init__(self, path: Optional[str] = None):
        self.path = path
        self.mapping: Dict[str, str] = defaults()
        if path:
            self.load()

    def key_for(self, action: str) -> str:
        return self.mapping.get(action, "") or ""

    def action_for_name(self, key_name: str) -> Optional[str]:
        want = normalize_key_name(key_name)
        if not want:
            return None
        for action, bound in self.mapping.items():
            if bound == want:
                return action
        return None

    def action_for_key(self, key_code: int) -> Optional[str]:
        return self.action_for_name(pygame_key_name(key_code))

    def rebind(self, action: str, key_name: str) -> Optional[str]:
        """Bind action to key. Steals the key from another action. Returns stolen id."""
        if action not in self.mapping:
            return None
        want = normalize_key_name(key_name)
        stolen = None
        for other, bound in list(self.mapping.items()):
            if other != action and bound == want:
                self.mapping[other] = ""
                stolen = other
        self.mapping[action] = want
        self.persist()
        return stolen

    def reset(self) -> None:
        self.mapping = defaults()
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
        for action, _ in ACTION_META:
            if action in data:
                self.mapping[action] = normalize_key_name(str(data.get(action) or ""))

    def persist(self) -> None:
        if not self.path:
            return
        folder = os.path.dirname(self.path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.mapping, fh, indent=2)
        os.replace(tmp, self.path)
