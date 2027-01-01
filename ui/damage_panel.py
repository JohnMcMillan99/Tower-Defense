"""Ranked per-tower damage for the Stats tab."""
from __future__ import annotations

from core.sim_clock import SIM_FPS

TOP_N = 10


def damage_snapshot(game, limit=TOP_N):
    """Live damage during a wave, last wave's damage otherwise."""
    live = bool(getattr(game, "wave_active", False))
    towers = list(getattr(game, "towers", None) or [])
    if live:
        frames = int(getattr(game, "current_frame", 0) or 0) - int(getattr(game, "wave_start_frame", 0) or 0)
        frames = max(SIM_FPS // 4, frames)  # avoid a spike in the first frames
        dmg_key, kill_key = "damage_dealt_this_wave", "kills_this_wave"
    else:
        frames = int(getattr(game, "last_wave_duration_frames", 0) or 0)
        dmg_key, kill_key = "damage_dealt_last_wave", "kills_last_wave"
    total = sum(max(0, getattr(t, dmg_key, 0)) for t in towers)
    ranked = sorted(towers, key=lambda t: (-getattr(t, dmg_key, 0), t.y, t.x))
    rows = []
    for t in ranked[:limit]:
        dmg = max(0, getattr(t, dmg_key, 0))
        rows.append({
            "tower": t,
            "damage": dmg,
            "kills": getattr(t, kill_key, 0),
            "dps": dmg * SIM_FPS / frames if frames > 0 else 0.0,
            "share": dmg / total if total > 0 else 0.0,
        })
    return {"live": live, "frames": frames, "total": total, "count": len(towers), "rows": rows}


def compact(value):
    value = float(value)
    for limit, unit, suffix in ((999.5e6, 1e9, "B"), (999.5e3, 1e6, "M"), (9999.5, 1e3, "k")):
        if value >= limit:
            scaled = value / unit
            return f"{scaled:.0f}{suffix}" if scaled >= 99.95 else f"{scaled:.1f}{suffix}"
    return f"{value:.0f}"
