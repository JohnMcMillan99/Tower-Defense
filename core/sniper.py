"""Quantum sniper: slow, heavy shots at targets anywhere on the map."""
from __future__ import annotations

from core.scanner import _by_tier, seconds
from core.targeting import normalize_mode, rank_enemies
from data.upgrades import UPGRADE_DEFS

FIRE_TYPE = "Overwatch"
HYBRID = "Quantum Burst Engine"
TRAP = "filter_1"      # Inductive Trap
COOLING = "wild_2"     # Nanite Antivirus: a sniper never builds heat
DEFAULT_MODE = "strongest"


def _cfg():
    from config import SNIPER_CONFIG
    return SNIPER_CONFIG


def _share(key):
    return min(1.0, max(0.0, float(_cfg().get(key, 0.4))))


def is_sniper(tower):
    return getattr(tower, "fire_type", None) == FIRE_TYPE


def default_mode(shared="first"):
    """Strong, unless a Collective patch set another default."""
    shared = normalize_mode(shared)
    return DEFAULT_MODE if shared == "first" else shared


def blocks_upgrade(tower, upgrade_id):
    return is_sniper(tower) and upgrade_id == COOLING


def sniper_profile(tower_type, tier, upgrades=(), base=None):
    """Live stats. The table already includes merge and hybrid scaling."""
    cfg = _cfg()
    dmg = float(_by_tier(cfg.get("shot_dmg"), max(0, int(tier or 0))))
    cooldown = max(1, int(cfg.get("cooldown_frames", 120)))
    shots = 1
    if tower_type == HYBRID:
        shots = max(1, int(cfg.get("hybrid_shots", 3)))
        from core import hybrids
        if base is not None:
            dmg = base
        elif hybrids.scales(tower_type, tier):
            dmg = hybrids.ladder(tower_type, tier)[0]
        else:
            dmg *= _share("hybrid_share")
    dmg = int(round(dmg))
    for uid in upgrades or ():
        card = UPGRADE_DEFS.get(uid, {})
        dmg = int(dmg * (1 + float(card.get("dmg_mult", 0) or 0)))
        rate = float(card.get("fire_rate_mult", 0) or 0)
        if rate:
            cooldown = max(1, int(cooldown / (1.0 + rate)))
    if tower_type != HYBRID:
        for uid in upgrades or ():
            if "filter" in UPGRADE_DEFS.get(uid, {}).get("synergizes_with", ()):
                dmg = int(dmg * 1.10)
    return {
        "dmg": max(1, dmg),
        "cooldown": cooldown,
        "shots": shots,
        "refund": _share("kill_refund") if TRAP in (upgrades or ()) else 0.0,
    }


def tower_profile(tower):
    from core.tower_paths import snipe
    return snipe(tower, sniper_profile(tower.base_type, tower.merge_generation, tower.upgrades))


def held_targets(tower, enemies=None):
    """Surviving targets kept by Strong mode."""
    if normalize_mode(getattr(tower, "target_mode", None)) != "strongest":
        return []
    held = [e for e in getattr(tower, "sniper_locks", ()) if getattr(e, "alive", False) and not getattr(e, "leaked", False)]
    if enemies is not None:
        present = {id(e) for e in enemies}
        held = [e for e in held if id(e) in present]
    return held


def pick_targets(tower, enemies, count):
    mode = normalize_mode(getattr(tower, "target_mode", None))
    held = held_targets(tower, enemies)[:count]
    taken = {id(e) for e in held}
    fresh = [e for e in rank_enemies(enemies, mode) if id(e) not in taken]
    return (held + fresh)[:count]


def fire(tower, frame, game, tags):
    tower._calculate_stats()  # pick up live Dev Tools edits
    profile = tower_profile(tower)
    from core import tower_paths
    spec = tower_paths.pid(tower)
    targets = tower_paths.snipe_targets(tower, list(getattr(game, "enemies", None) or []), profile["shots"], pick_targets)
    if not targets:
        tower.sniper_locks = []
        return None
    spots = [t.get_position() for t in targets]
    killed = False
    for target in targets:
        if (tower_paths.snipe_hit(tower, target, game, tags) if spec else tower._damage_enemy(target, tower.dmg, tags)):
            killed = True
    tower._commit_shot()
    gap = profile["cooldown"]
    if killed and profile["refund"]:
        gap = max(1, int(round(gap * (1 - profile["refund"]))))
    tower.cooldown = gap - 1  # the firing frame counts toward the gap
    tower.sniper_gap = gap
    tower._apply_stun_upgrades(targets, game)
    strong = normalize_mode(getattr(tower, "target_mode", None)) == "strongest"
    tower.sniper_locks = [t for t in targets if strong and getattr(t, "alive", False)]
    tower.sniper_hits = list(zip(targets, spots))
    tower.last_shot_target = spots[0]
    tower.last_shot_targets = [p for p in spots if p]
    tower.last_shot_frame = frame
    tower.last_shot_style = "snipe"
    return targets[0], killed


def reset_for_wave(tower):
    """The first shot of every wave is immediate."""
    if is_sniper(tower):
        tower.cooldown = 0
        tower.sniper_locks = []


def charge(tower):
    """0 just after a shot, 1 when ready."""
    gap = max(1, int(getattr(tower, "sniper_gap", 0) or tower.fire_rate or 1))
    return min(1.0, max(0.0, 1.0 - max(0, tower.cooldown) / gap))


def timing_line(profile):
    shots = f"{profile['shots']} shots" if profile["shots"] > 1 else "1 shot"
    return f"{shots} every {seconds(profile['cooldown'])}"


def inspector_lines(tower):
    profile = tower_profile(tower)
    lines = [timing_line(profile)]
    if normalize_mode(getattr(tower, "target_mode", None)) == "strongest":
        lines.append("Holds target until it dies")
    if profile["refund"]:
        lines.append(f"Kill refunds {round(profile['refund'] * 100)}% cooldown")
    return lines
