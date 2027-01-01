"""Per-wave Nanite Swarm budget: tier, count, type ceiling, refill."""
from __future__ import annotations

import random

from config import SWARM_SPAWN_CONFIG
from data.upgrades import EGREM_SPAWN_CONFIG

SHOP_LINEAGES = (
    "Neural Processor",
    "Plasma Capacitor",
    "Thermal Regulator",
    "Signal Router",
    "Quantum Field Gen",
    "Interlink Scanner",
)


def swarm_tier_index(tier) -> int:
    return max(0, min(3, int(tier or 0)))


def swarm_budget(tier, wave) -> int:
    counts = SWARM_SPAWN_CONFIG.get("base_count") or {}
    idx = swarm_tier_index(tier)
    raw = counts.get(str(idx), counts.get(idx, (2, 3, 4, 5)[idx]))
    step = max(1, int(SWARM_SPAWN_CONFIG.get("wave_step", 10) or 10))
    wave_n = max(1, int(wave or 1))
    return int(raw) + (wave_n - 1) // step


def swarm_interval() -> int:
    return max(1, int(SWARM_SPAWN_CONFIG.get("interval", 60) or 60))


def ceiling_for_tier(tier):
    table = SWARM_SPAWN_CONFIG.get("ceiling") or {}
    idx = swarm_tier_index(tier)
    rows = table.get(str(idx), table.get(idx))
    if rows:
        return list(rows)
    fallback = (
        ["Drone", "Scout"],
        ["Drone", "Scout", "Harvester"],
        ["Harvester", "Adaptor"],
        ["Adaptor"],
    )
    return list(fallback[idx])


def resolve_shop_lineages(names, loader=None) -> list:
    """Map hybrid result names back to the shop lineages."""
    trees = []
    if loader is None:
        from models.tower import Tower
        loader = getattr(Tower, "_data_loader", None)
    if loader is not None and hasattr(loader, "get_hybrid_trees"):
        trees = list(loader.get_hybrid_trees() or [])
    result_parents = {ht["result"]: list(ht.get("parents") or []) for ht in trees if ht.get("result")}
    out = []

    def walk(name):
        if not name:
            return
        if name in SHOP_LINEAGES:
            if name not in out:
                out.append(name)
            return
        parents = result_parents.get(name) or []
        if not parents:
            return
        for parent in parents:
            walk(parent)

    for name in names or []:
        walk(str(name))
    return out


def pick_enemy_type(lineages, tier) -> str:
    """Source lineage enemy, clamped to the tier ceiling. Assimilator only if Dev Tools set it."""
    ceiling = ceiling_for_tier(tier)
    picks = []
    for name in lineages or []:
        etype = (EGREM_SPAWN_CONFIG.get(name) or {}).get("enemy_type", "Drone")
        if etype == "Assimilator" or etype in ceiling:
            if etype not in picks:
                picks.append(etype)
    if not picks:
        picks = list(ceiling) or ["Drone"]
    return random.choice(picks)


def configure_swarm(tower) -> None:
    """Resolve lineages and interval. Refill if this swarm is already in combat."""
    sources = list(getattr(tower, "egrem_source_types", None) or [])
    stored = list(getattr(tower, "egrem_lineages", None) or [])
    tower.egrem_lineages = stored or resolve_shop_lineages(sources)
    tower.egrem_spawn_interval = swarm_interval() if (tower.egrem_lineages or sources) else 0
    tower.egrem_enemy_types = list(tower.egrem_lineages)
    game = getattr(tower, "game", None)
    if game is not None and getattr(game, "wave_active", False):
        refill_swarm(tower, getattr(game, "round_num", 1))
    elif not getattr(tower, "egrem_spawn_budget", 0) and not getattr(tower, "egrem_spawned_this_wave", 0):
        tower.egrem_spawn_budget = 0
        tower.egrem_spawned_this_wave = 0
        tower.egrem_spawn_timer = 0


def refill_swarm(tower, wave) -> None:
    if getattr(tower, "base_type", "") != "Nanite Swarm":
        return
    if not getattr(tower, "egrem_lineages", None) and not getattr(tower, "egrem_source_types", None):
        return
    tower.egrem_spawn_interval = swarm_interval()
    tower.egrem_spawn_budget = swarm_budget(getattr(tower, "merge_generation", 0), wave)
    tower.egrem_spawned_this_wave = 0
    tower.egrem_spawn_timer = 0


def refill_placed_swarms(game) -> None:
    wave = int(getattr(game, "round_num", 1) or 1)
    for tower in getattr(game, "towers", None) or []:
        if getattr(tower, "base_type", "") == "Nanite Swarm":
            refill_swarm(tower, wave)


def inspector_lines(tower) -> list:
    if getattr(tower, "base_type", "") != "Nanite Swarm":
        return []
    tier = int(getattr(tower, "merge_generation", 0) or 0)
    spawned = int(getattr(tower, "egrem_spawned_this_wave", 0) or 0)
    budget = int(getattr(tower, "egrem_spawn_budget", 0) or 0)
    if budget <= 0 and spawned <= 0:
        return [f"Egrem T{tier}"]
    line = f"Egrem T{tier} · spawned {spawned}/{budget}"
    if spawned >= budget:
        return [line, "Idle until next wave"]
    return [line]
