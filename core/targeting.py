"""Tower targeting modes. Single-target towers pick one enemy by mode."""
from __future__ import annotations

from typing import Iterable, List, Optional, Sequence

TARGET_MODES = ("first", "last", "strongest", "assimilator")
TARGET_LABELS = {
    "first": "First",
    "last": "Last",
    "strongest": "Strong",
    "assimilator": "Assim",
}


def normalize_mode(mode: Optional[str]) -> str:
    raw = (mode or "first").strip().lower()
    return raw if raw in TARGET_MODES else "first"


def next_mode(mode: Optional[str]) -> str:
    current = normalize_mode(mode)
    idx = TARGET_MODES.index(current)
    return TARGET_MODES[(idx + 1) % len(TARGET_MODES)]


def _progress(enemy) -> int:
    return int(getattr(enemy, "position_index", 0) or 0)


def _health(enemy) -> int:
    return int(getattr(enemy, "health", 0) or 0)


def _is_assimilator(enemy) -> bool:
    return getattr(enemy, "enemy_type", "") == "Assimilator"


def rank_enemies(enemies: Sequence, mode: Optional[str]) -> List:
    """Return living enemies ordered by the chosen mode. Best target first."""
    living = [e for e in enemies if getattr(e, "alive", False) and not getattr(e, "leaked", False)]
    mode = normalize_mode(mode)
    if mode == "last":
        living.sort(key=lambda e: (_progress(e), -_health(e)))
    elif mode == "strongest":
        living.sort(key=lambda e: (-_health(e), -_progress(e)))
    elif mode == "assimilator":
        living.sort(key=lambda e: (0 if _is_assimilator(e) else 1, -_progress(e), -_health(e)))
    else:
        living.sort(key=lambda e: (-_progress(e), -_health(e)))
    return living


def pick_target(enemies: Iterable, mode: Optional[str] = "first"):
    ranked = rank_enemies(list(enemies), mode)
    return ranked[0] if ranked else None


def pick_targets(enemies: Iterable, mode: Optional[str], count: int) -> List:
    return rank_enemies(list(enemies), mode)[: max(0, int(count))]
