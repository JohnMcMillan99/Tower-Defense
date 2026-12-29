"""Replace a fully soaked tower with a Nanite Swarm. No gold cost and no wave noise."""
from __future__ import annotations

from typing import List, Optional


def egrem_source_types(tower) -> List[str]:
    parents = [str(p) for p in (getattr(tower, "parents", None) or []) if p]
    if len(parents) >= 2:
        return parents[-2:]
    base = str(getattr(tower, "base_type", "Neural Processor") or "Neural Processor")
    return [base, base]


def tower_is_soaking(game, tower) -> bool:
    if game is None or tower is None:
        return False
    pos = (int(getattr(tower, "x", 0)), int(getattr(tower, "y", 0)))
    for enemy in getattr(game, "enemies", None) or []:
        if not getattr(enemy, "alive", False) or getattr(enemy, "leaked", False):
            continue
        if getattr(enemy, "is_latched", False) and tuple(getattr(enemy, "latch_target", ()) or ()) == pos:
            return True
    return False


def convert_tower_to_swarm(game, tower) -> Optional[object]:
    """Swap a latched tower for a Nanite Swarm on the same tile."""
    if game is None or tower is None:
        return None
    if getattr(tower, "get_merge_type", lambda: "")() == "egrem":
        return None
    towers = getattr(game, "towers", None)
    if not isinstance(towers, list) or tower not in towers:
        return None

    from models.tower import Tower

    swarm = Tower(int(tower.x), int(tower.y), "Nanite Swarm")
    swarm.merge_generation = int(getattr(tower, "merge_generation", 0) or 0)
    swarm.egrem_source_types = egrem_source_types(tower)
    swarm.game = game
    swarm._configure_egrem_spawning()
    swarm.gold_invested = int(getattr(tower, "gold_invested", 0) or 0)
    towers[towers.index(tower)] = swarm
    grid = getattr(game, "grid", None)
    if grid and 0 <= swarm.y < len(grid) and 0 <= swarm.x < len(grid[swarm.y]):
        grid[swarm.y][swarm.x] = swarm.base_type[0]
    if getattr(game, "inspector_tower", None) is tower:
        game.inspector_tower = swarm
    if getattr(game, "selected_tower", None) is tower:
        game.selected_tower = swarm
    if getattr(game, "upgrade_dialog_tower", None) is tower:
        game.upgrade_dialog_tower = None
    _unlatch_tile(game, swarm.x, swarm.y)
    return swarm


def _unlatch_tile(game, x, y) -> None:
    wall_manager = None
    board = getattr(game, "board", None)
    if board is not None:
        wall_manager = getattr(board, "wall_manager", None)
    pos = (int(x), int(y))
    for enemy in list(getattr(game, "enemies", None) or []):
        if getattr(enemy, "is_latched", False) and tuple(getattr(enemy, "latch_target", ()) or ()) == pos:
            enemy.unlatch(wall_manager)
