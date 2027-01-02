"""Hybrid scaling: from T2 a hybrid deals a share of one parent's damage.

The full share applies only beside the path, where Assimilators can latch.
T1 hybrids keep their original stats.
"""
from __future__ import annotations

from core.scanner import _by_tier
from data.units import TOWER_TRAITS
from data.upgrades import UPGRADE_DEFS

# hybrid -> (parent whose damage it follows, config group, both parents)
HYBRIDS = {
    "Cortex Assimilator": ("Neural Processor", "standard", ("Neural Processor", "Plasma Capacitor")),
    "Thermal Plasma Core": ("Plasma Capacitor", "standard", ("Thermal Regulator", "Plasma Capacitor")),
    "Thermal Router": ("Thermal Regulator", "standard", ("Thermal Regulator", "Signal Router")),
    "Neural Field Generator": ("Neural Processor", "neural_field", ("Neural Processor", "Quantum Field Gen")),
    "Quantum Burst Engine": ("Quantum Field Gen", "quantum_burst", ("Quantum Field Gen", "Plasma Capacitor")),
}

# T1 damage and fire rate, frozen at the values the old merge formula produced.
T1_STATS = {
    "Cortex Assimilator": (30, 1),
    "Thermal Plasma Core": (7, 2),
    "Thermal Router": (4, 1),
    "Neural Field Generator": (20, 3),
}

EMP = "charge_2"
LASER = "block_2"  # its only benefit is the Router synergy bonus, which hybrids never get
SIDES = ((0, -1), (0, 1), (-1, 0), (1, 0))  # same reach as live latching


def _cfg():
    from config import HYBRID_CONFIG
    return HYBRID_CONFIG


def is_hybrid(tower):
    return getattr(tower, "base_type", None) in HYBRIDS


def scales(tower_type, tier):
    return tower_type in HYBRIDS and int(tier or 0) >= 2


def is_scaled(tower):
    return scales(getattr(tower, "base_type", None), getattr(tower, "merge_generation", 0))


def share(tower_type, tier, exposed=True):
    group = _cfg().get(HYBRIDS[tower_type][1]) or {}
    return max(0.0, float(_by_tier(group.get("exposed" if exposed else "safe"), tier)))


def _parent_stats(parent, tier):
    from models.tower import Tower
    t = Tower(0, 0, parent, parents=[parent, parent])
    t.merge_generation = tier
    t._calculate_stats()
    return t.dmg, t.fire_rate


def ladder(tower_type, tier, exposed=True):
    """(damage, fire rate) before upgrades. Each tier hits harder than the one below."""
    parent = HYBRIDS[tower_type][0]
    if tower_type in T1_STATS:
        dmg, rate = T1_STATS[tower_type]
    else:
        from core.sniper import sniper_profile
        p = sniper_profile(tower_type, 1)
        dmg, rate = p["dmg"], p["cooldown"]
    growth = max(0.0, float(_cfg().get("beyond_t5_growth", 0.2)))
    for step in range(2, int(tier) + 1):
        base, rate = _parent_stats(parent, step)
        target = int(round(base * share(tower_type, step, exposed)))
        if step > 5:
            target = max(target, int(round(dmg * (1 + growth))))
        dmg = max(target, dmg + 1)
    return dmg, rate


def beside_path(path, x, y):
    cells = {tuple(p) for p in path or ()}
    return any((x + dx, y + dy) in cells for dx, dy in SIDES)


def placed_state(tower):
    """True exposed, False safe, None while the tower is off the board."""
    game = getattr(tower, "game", None)
    towers = getattr(game, "towers", None)
    path = getattr(game, "path", None)
    if not isinstance(towers, list) or not isinstance(path, (list, tuple)):
        return None
    if not any(t is tower for t in towers):
        return None
    return beside_path(path, tower.x, tower.y)


def damage_in(tower, exposed):
    """Damage this tower deals in the given state, upgrades included."""
    pair = getattr(tower, "hybrid_dmg", None)
    if not pair:
        return tower.dmg
    return pair[0] if exposed else pair[1]


def refresh(tower):
    """Follow the board: a new path tile can expose a tower that was safe."""
    if is_scaled(tower):
        tower._calculate_stats()


def refresh_all(game):
    for tower in getattr(game, "towers", None) or ():
        refresh(tower)


def accepts_upgrade(tower, upgrade_id):
    """Hybrids take either parent's upgrades, except EMP Discharge."""
    if upgrade_id in (EMP, LASER):
        return False
    card = UPGRADE_DEFS.get(upgrade_id, {})
    needed = (set(card.get("traits") or []) | set(card.get("synergizes_with") or [])) - {"wildcard"}
    from models.tower import Tower
    loader = Tower._data_loader
    for parent in HYBRIDS[tower.base_type][2]:
        traits = set(TOWER_TRAITS.get(parent, []))
        if loader:
            traits |= set(loader.traits.get(parent.lower().replace(" ", "_"), []))
        if needed & traits:
            return True
    return False


def stack_cap(tower):
    """Highest soak speed-up from stacked latches, or None for the normal rule."""
    kind = getattr(tower, "get_merge_type", None)
    if not callable(kind) or kind() != "hybrid":
        return None
    return max(1.0, float(_cfg().get("stack_cap_mult", 2.0)))


def label(exposed):
    return "Exposed" if exposed else "Safe"


def pair_lines(tower):
    return [f"Exposed {damage_in(tower, True)} dmg beside path",
            f"Safe {damage_in(tower, False)} dmg away from path"]


def inspector_lines(tower):
    """[(text, exposed)] with the current state first."""
    if not is_scaled(tower):
        return []
    state = placed_state(tower)
    if state is None:
        return list(zip(pair_lines(tower), (True, False)))
    if state:
        return [(f"EXPOSED · {damage_in(tower, True)} dmg, can be latched", True),
                (f"Safe cells deal {damage_in(tower, False)}", False)]
    return [(f"SAFE · {damage_in(tower, False)} dmg, out of latch reach", False),
            (f"Beside the path deals {damage_in(tower, True)}", True)]
