"""Shared traits on T4+ path towers. Two placed towers with one trait unlock its bonus; more add nothing."""
from __future__ import annotations

from core import tower_paths as tp

PAIR = 2
SIEGE_BONUS, SIEGE_WINDOW, SIEGE_HEADSTART = 0.25, 120, 0.25
SWARM_SHARE, SWARM_REACH, SWARM_TARGETS = 0.15, 2, 3
GUARD_SLOW, GUARD_REACH = 0.4, 5

TRAITS = {
    "siege": ("Siege", "+25% damage to an enemy another Siege tower hit or marked. Siege beams start 25% ramped."),
    "swarm": ("Swarm", "Swarm kills blast 3 nearby enemies for 15% of the victim's max HP."),
    "guard": ("Guard", "Latches within 5 tiles of a Guard tower soak 40% slower."),
}


def trait_of(tower):
    path = tp.of(tower)
    return path.trait if path else None


def counts(game):
    out = {}
    for t in getattr(game, "towers", None) or []:
        k = trait_of(t) if getattr(t, "spec", None) else None
        if k:
            out[k] = out.get(k, 0) + 1
    return out


def active(game, trait):
    return counts(game).get(trait, 0) >= PAIR


def shown(game):
    """[(trait, count capped at the pair)] in fixed order."""
    c = counts(game)
    return [(k, min(PAIR, c[k])) for k in TRAITS if c.get(k)]


def _now(game):
    return int(getattr(game, "current_frame", 0) or 0)


def _helped(game, tower, enemy):
    now = _now(game)
    return any(src is not tower and 0 <= now - at <= SIEGE_WINDOW
               for src, at in getattr(enemy, "siege_hits", {}).values())


def _touch(game, tower, enemy):
    hits = getattr(enemy, "siege_hits", None)
    if hits is None:
        hits = enemy.siege_hits = {}
    hits[id(tower)] = (tower, _now(game))


def before_hit(tower, enemy, dmg):
    if trait_of(tower) != "siege":
        return dmg
    game = getattr(tower, "game", None)
    if not active(game, "siege"):
        return dmg
    if _helped(game, tower, enemy):
        dmg = int(dmg * (1 + SIEGE_BONUS))
    _touch(game, tower, enemy)
    return dmg


def headstart(tower, enemy, frames):
    game = getattr(tower, "game", None)
    if trait_of(tower) == "siege" and active(game, "siege") and _helped(game, tower, enemy):
        return int(frames * SIEGE_HEADSTART)
    return 0


def on_mark(tower, enemy):
    if trait_of(tower) == "siege":
        _touch(getattr(tower, "game", None), tower, enemy)


def on_kill(tower, enemy, mark, tags):
    """Swarm blast. Blast kills do not chain."""
    game = getattr(tower, "game", None)
    if game is None or getattr(game, "_swarm_blast", False):
        return
    src = tower if trait_of(tower) == "swarm" else (mark or {}).get("source")
    if src is None or trait_of(src) != "swarm" or not active(game, "swarm"):
        return
    spot = enemy.get_position()
    if not spot:
        return
    dmg = max(1, int(getattr(enemy, "max_health", 0) * SWARM_SHARE))
    game._swarm_blast = True
    try:
        for e in tp.nearby(game, spot, SWARM_REACH, [enemy])[:SWARM_TARGETS]:
            src._damage_enemy(e, dmg, tags)
    finally:
        game._swarm_blast = False


def soak_mult(game, cell):
    if game is None or not cell or not active(game, "guard"):
        return 1.0
    for t in game.towers:
        if trait_of(t) == "guard" and abs(t.x - cell[0]) + abs(t.y - cell[1]) <= GUARD_REACH:
            return 1 - GUARD_SLOW
    return 1.0


def status(game, trait, extra=0):
    n = min(PAIR, counts(game).get(trait, 0) + extra)
    return f"{TRAITS[trait][0]} {n}/{PAIR}" + (" active" if n >= PAIR else "")


def inspector_lines(tower):
    k = trait_of(tower)
    if not k:
        return []
    game = getattr(tower, "game", None)
    placed = any(t is tower for t in getattr(game, "towers", None) or [])
    head = f"Trait: {status(game, k)}" if placed else f"Trait: {TRAITS[k][0]} (place to count)"
    return [head, TRAITS[k][1]]
