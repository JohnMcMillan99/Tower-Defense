"""Neural beam ramp and the per-tier range and damage tables."""
from __future__ import annotations

from core.scanner import _by_tier, seconds
from core.targeting import pick_target

BEAMS = ("Beam", "TargetBeam")
RANGE_ROWS = {
    "Neural Processor": "neural",
    "Plasma Capacitor": "plasma",
    "Thermal Regulator": "thermal",
    "Signal Router": "router_chain",
    "Cortex Assimilator": "cortex",
    "Thermal Plasma Core": "thermal_plasma",
    "Thermal Router": "thermal_router",
}
DAMAGE_ROWS = {
    "Neural Processor": "neural",
    "Plasma Capacitor": "plasma",
    "Signal Router": "router",
    "Cortex Assimilator": "cortex",
    "Neural Field Generator": "neural_field",
}


def _cfg():
    from config import RAMP_CONFIG
    return RAMP_CONFIG


def tier_range(tower_type, tier):
    """Range from the table, or None for towers that keep their own."""
    from config import RANGE_CONFIG
    row = RANGE_CONFIG.get(RANGE_ROWS.get(tower_type, ""))
    return max(0, int(_by_tier(row, max(0, int(tier or 0))))) if row else None


def tier_damage(tower_type, tier, dmg):
    from config import TIER_DAMAGE_CONFIG
    row = TIER_DAMAGE_CONFIG.get(DAMAGE_ROWS.get(tower_type, ""))
    if not row:
        return dmg
    return max(1, int(round(dmg * max(0.0, float(_by_tier(row, max(0, int(tier or 0))))))))


def progress(held_frames):
    return min(1.0, max(0, held_frames) / max(1, int(_cfg().get("ramp_frames", 200))))


def multiplier(held_frames):
    start = float(_cfg().get("start_mult", 1.0))
    cap = float(_cfg().get("cap_mult", 3.0))
    return start + (cap - start) * progress(held_frames)


def reset(tower):
    tower.beam_lock = None
    tower.beam_targets = {}


def reset_for_wave(tower):
    if getattr(tower, "fire_type", None) in BEAMS:
        reset(tower)


def _held(tower, frame):
    lock = getattr(tower, "beam_lock", None)
    if lock is None:
        return None
    target = lock["target"]
    grace = max(0, int(_cfg().get("grace_frames", 20)))
    away = lock["away"]
    if (not getattr(target, "alive", False) or getattr(target, "leaked", False)
            or lock["mode"] != tower.target_mode or frame < lock["start"]
            or (away is not None and frame - away > grace)):
        reset(tower)
        return None
    return lock


def fire(tower, frame, game, tags):
    nearby = tower._enemies_in_range(game, tower.range)
    lock = _held(tower, frame)
    if lock is not None:
        target = lock["target"]
        if not any(e is target for e in nearby):
            # Hold fire briefly in case the path steps back into range.
            if lock["away"] is None:
                lock["away"] = frame
            if int(_cfg().get("grace_frames", 20)) > 0:
                tower.beam_targets = {}
                return None
            reset(tower)
            lock = None
    if lock is None:
        target = pick_target(nearby, tower.target_mode)
        if target is None:
            return None
        lock = tower.beam_lock = {"target": target, "start": frame, "away": None, "mode": tower.target_mode}
    lock["away"] = None
    target = lock["target"]
    held = frame - lock["start"]
    mult = multiplier(held)
    killed = tower._damage_enemy(target, int(tower.dmg * mult), tags)
    tower.last_shot_ramp = progress(held)
    tower.beam_targets = {id(target): (mult, held)}
    if killed:
        reset(tower)
    tower._commit_shot()
    tower._apply_stun_upgrades([target], game)
    tower.last_shot_target = target.get_position()
    tower.last_shot_targets = [target.get_position()]
    tower.last_shot_frame = frame
    tower.last_shot_style = "lock_beam"
    return target, killed


def ramp_line():
    cfg = _cfg()
    return (f"Ramp x{float(cfg.get('start_mult', 1.0)):g} to x{float(cfg.get('cap_mult', 3.0)):g}"
            f" over {seconds(int(cfg.get('ramp_frames', 200)))}")


def inspector_lines(tower):
    lines = [ramp_line()]
    if tower.beam_targets:
        lines.append(f"Now x{next(iter(tower.beam_targets.values()))[0]:.1f}")
    return lines
