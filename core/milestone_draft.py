"""Milestone WaveClear 1-of-3 loot draft.

Mini-boss and boss clears offer one path tile and two unique upgrades.
The player keeps exactly one item. Egrem tile drops stay on the bag path.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, List, Optional


def draft_is_open(game) -> bool:
    draft = getattr(game, "milestone_draft", None)
    return isinstance(draft, dict) and bool(draft.get("offers"))


def copy_offer(item):
    if isinstance(item, dict):
        return deepcopy(item)
    return item


def serialize_draft(draft) -> Optional[Dict[str, Any]]:
    if not isinstance(draft, dict) or not draft.get("offers"):
        return None
    return {
        "wave": int(draft.get("wave", 0) or 0),
        "kind": str(draft.get("kind") or "mini_boss"),
        "offers": [copy_offer(item) for item in (draft.get("offers") or [])],
        "pending_victory": bool(draft.get("pending_victory", False)),
    }


def restore_draft(blob) -> Optional[Dict[str, Any]]:
    return serialize_draft(blob)


def offer_label(item) -> str:
    if isinstance(item, dict) and item.get("name"):
        return str(item["name"])
    from data.upgrades import UPGRADE_DEFS
    upgrade = UPGRADE_DEFS.get(item, {})
    return str(upgrade.get("name") or item or "Reward")


def usable_upgrade_index(game, offers: List[Any]) -> Optional[int]:
    eco = getattr(game, "economy", None)
    if eco is None:
        return None
    towers = list(getattr(game, "towers", None) or [])
    for idx, item in enumerate(offers):
        if not isinstance(item, str):
            continue
        for tower in towers:
            if eco.can_apply_upgrade(tower, item):
                return idx
    return None


def tile_offer_index(offers: List[Any]) -> Optional[int]:
    for idx, item in enumerate(offers):
        if isinstance(item, dict) and item.get("name"):
            return idx
    return None


def bot_pick_index(game) -> Optional[int]:
    """Usable upgrade if one is offered, otherwise the path tile."""
    draft = getattr(game, "milestone_draft", None)
    if not isinstance(draft, dict):
        return None
    offers = list(draft.get("offers") or [])
    if not offers:
        return None
    upgrade_idx = usable_upgrade_index(game, offers)
    if upgrade_idx is not None:
        return upgrade_idx
    tile_idx = tile_offer_index(offers)
    if tile_idx is not None:
        return tile_idx
    return 0
