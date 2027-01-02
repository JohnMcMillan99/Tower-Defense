"""Hover copy for shop / bench cards. Stats come from live tower tables."""
from __future__ import annotations

from data.upgrades import UPGRADE_DEFS
from models.tower import Tower

FIRE_BLURBS = {
    "TargetBeam": "Holds one target. Damage ramps while the beam stays on it.",
    "Ball": "Burst shot. Hits several ranked enemies in range.",
    "DirectionalBeam": "Hits every enemy along the aimed line out to max range.",
    "Track": "Chains both ways along the path from the aimed tile, hitting every enemy.",
    "Scan": "No damage. Marks enemies so they take more damage. Pure merges only.",
    "Overwatch": "Slow, heavy shot anywhere on the map. Weak against crowds.",
    "Spawner": "Wrong-tier egrem. Spawns a per-wave budget, then idles.",
}

ROLE_BLURBS = {
    "Neural Processor": "Single-target beam. Default aim: First.",
    "Plasma Capacitor": "Burst. Hits a small pack in range.",
    "Thermal Regulator": "Line clearer. Aim the beam.",
    "Signal Router": "Chain relay. Best at bends.",
    "Interlink Scanner": "Debuffer. Place it upstream of your towers.",
    "Quantum Field Gen": "Global sniper. Default aim: Strong, held until the target dies.",
    "Nanite Swarm": "Egrem spawner. Per-wave budget from its tier. No direct fire.",
    "Thermal Plasma Core": "Plasma burst. Hits a small pack in range.",
    "Cortex Assimilator": "Neural lock. Ramps on one target.",
    "Thermal Router": "Thermal line. Aim the beam.",
    "Quantum Burst Engine": "Quantum volley. Lighter sniper shots at several targets.",
    "Neural Field Generator": "Neural lock at long range. Ramps on one target.",
}

INSPECTOR_JOBS = {
    "Neural Processor": "lock beam",
    "Plasma Capacitor": "burst pack",
    "Thermal Regulator": "aimed line",
    "Signal Router": "path chain",
    "Interlink Scanner": "mark",
    "Quantum Field Gen": "sniper",
    "Nanite Swarm": "swarm spawn",
    "Thermal Plasma Core": "plasma burst",
    "Cortex Assimilator": "neural lock",
    "Thermal Router": "thermal line",
    "Quantum Burst Engine": "snipe volley",
    "Neural Field Generator": "neural lock",
}

FIRE_JOBS = {
    "TargetBeam": "lock beam",
    "Ball": "burst pack",
    "DirectionalBeam": "aimed line",
    "Track": "path chain",
    "Scan": "mark",
    "Overwatch": "sniper",
    "Spawner": "swarm spawn",
}


def job_sentence(tower_type: str, fire_type=None, tower=None) -> str:
    """Name the live job. Hybrids use the fire type they actually fire."""
    if tower is not None:
        tower_type = getattr(tower, "base_type", tower_type)
        fire_type = getattr(tower, "fire_type", fire_type)
    if tower_type in ROLE_BLURBS:
        return ROLE_BLURBS[tower_type]
    if fire_type in FIRE_BLURBS:
        return FIRE_BLURBS[fire_type]
    return FIRE_BLURBS.get(fire_type or "", "Tower job.")


def inspector_job(tower) -> str:
    """Short job label that fits the inspector rail."""
    name = getattr(tower, "base_type", "")
    fire_type = getattr(tower, "fire_type", None)
    if name in INSPECTOR_JOBS:
        return INSPECTOR_JOBS[name]
    return FIRE_JOBS.get(fire_type or "", "tower")


def listed_range(tower=None, tower_type=None, rng=None, fire_type=None):
    if tower is not None:
        fire_type = getattr(tower, "fire_type", fire_type)
        rng = getattr(tower, "range", rng)
        tower_type = getattr(tower, "base_type", tower_type)
    if fire_type == "Overwatch" or (rng is not None and rng >= 90):
        return "Glbl"
    if fire_type == "Track" or tower_type == "Signal Router":
        if getattr(tower, "spec", None):
            return str(tower.chain_reach())
        from core.scanner import chain_reach
        return str(chain_reach(getattr(tower, "merge_generation", 0)))
    if tower is None and fire_type in ("TargetBeam", "Ball", "DirectionalBeam"):
        from core.neural import tier_range
        table_range = tier_range(tower_type, 0)
        rng = rng if table_range is None else table_range
    if fire_type == "Scan" and tower is None:
        from core.scanner import scanner_profile
        return str(scanner_profile(0)["range"])
    return str(rng if rng is not None else 0)


def tower_tooltip_lines(tower_type: str, cost=None, tower=None) -> list[str]:
    base = Tower.BASE_TYPES.get(tower_type) or Tower.BASE_TYPES["Neural Processor"]
    name = getattr(tower, "get_display_name", lambda: tower_type)() if tower is not None else (
        base.get("display") or tower_type
    )
    fire_type = getattr(tower, "fire_type", None) or base.get("fire_type", "Ball")
    dmg = getattr(tower, "dmg", base.get("dmg", 0))
    if tower is None:
        from core.neural import tier_damage
        dmg = tier_damage(tower_type, 0, dmg)
    rng = getattr(tower, "range", base.get("range", 0))
    fire_rate = getattr(tower, "fire_rate", base.get("fire_rate", 0))
    lines = [
        str(name),
        job_sentence(tower_type, fire_type=fire_type, tower=tower),
        FIRE_BLURBS.get(fire_type, fire_type),
        f"DMG {dmg}   Range {listed_range(tower=tower, tower_type=tower_type, rng=rng, fire_type=fire_type)}   Fire {fire_rate}",
        f"Type {fire_type}",
    ]
    if fire_type == "Scan":
        from core.scanner import effect_names, next_unlock, scanner_profile, summary_line, timing_line
        from core.scanner import tower_profile as scan_profile
        p = scan_profile(tower) if tower is not None else scanner_profile(0)
        lines[3:] = [f"{summary_line(p)}   Range {p['range']}", timing_line(p), *effect_names(p)]
        if next_unlock(p["tier"]):
            lines.append(next_unlock(p["tier"]))
    if fire_type in ("Beam", "TargetBeam"):
        from core.neural import ramp_line
        lines.append(ramp_line(tower))
    if fire_type == "Overwatch":
        from core.sniper import default_mode, sniper_profile, timing_line
        from core.sniper import tower_profile as snipe_profile
        p = snipe_profile(tower) if tower is not None else sniper_profile(tower_type, 0)
        lines[3:] = [f"DMG {p['dmg']}   Range Glbl", timing_line(p)]
    from core import hybrids
    if tower is not None and hybrids.is_scaled(tower):
        lines[4:4] = hybrids.pair_lines(tower)
    from core.tower_paths import inspector_lines as path_lines
    if tower is not None:
        from core.path_traits import inspector_lines as trait_lines
        lines[1:1] = path_lines(tower) + trait_lines(tower)[:1]
    if fire_type in ("Beam", "TargetBeam", "Ball", "Scan", "Overwatch"):
        mode = getattr(tower, "target_mode", "first") if tower is not None else "first"
        if tower is None and fire_type == "Overwatch":
            mode = default_mode(Tower.default_target_mode)
        lines.append(f"Target {mode}")
    if cost is not None:
        lines.append(f"Cost ${int(cost)}")
    if tower is not None:
        lines.append(f"Tier {tower.get_merge_tier()}  {tower.get_merge_type()}")
    lines.append("Click to buy" if tower is None else "Click to select")
    return lines


def loot_tooltip_lines(item) -> list[str]:
    if item is None:
        return []
    if isinstance(item, dict) and "name" in item:
        name = item.get("name") or "Path tile"
        return [str(name), "Path tile. Rotate, then attach to the path end.", "Click to select"]
    upgrade = UPGRADE_DEFS.get(item, {})
    name = upgrade.get("name") or str(item)
    desc = upgrade.get("desc") or "Tower upgrade."
    lines = [str(name), str(desc)]
    traits = upgrade.get("traits") or []
    if traits:
        lines.append("Traits: " + ", ".join(traits))
    lines.append("Click to select, then click a tower")
    return lines


INSPECTOR_UPGRADE_HINT = "Pick an upgrade from Loot, then click this tower"


def applied_upgrade_tooltip_lines(upgrade_id) -> list[str]:
    """Hover text for an upgrade already on a tower."""
    return loot_tooltip_lines(upgrade_id)[:-1]


def damage_row_tooltip_lines(row, live) -> list[str]:
    """Full name and detail for one damage panel row."""
    t = row["tower"]
    when = "This wave" if live else "Last wave"
    purity = f"{t.calculate_purity()}%" if t.merge_generation >= 1 else "-"
    lines = [
        str(t.get_display_name()),
        f"{when}: {row['damage']} dmg ({row['share'] * 100:.0f}%)",
        f"{row['dps']:.1f} DPS · {row['kills']} kills",
        f"{t.base_type} | {t.fire_type} @({t.x},{t.y})",
        f"D:{t.dmg} R:{listed_range(tower=t)} FR:{t.fire_rate}",
        f"Heat {t.heat:.1f}/{t.max_heat:.0f}  CD:{t.cooldown}",
        f"T{t.merge_generation} Purity:{purity} ${t.gold_invested}",
    ]
    if t.fire_type == "Scan":
        from core.scanner import summary_line, timing_line, tower_profile
        p = tower_profile(t)
        lines[1] = f"{when}: {row['damage']} bonus dmg ({row['share'] * 100:.0f}%)"
        lines[2] = f"{row['dps']:.1f} bonus DPS from marks"
        lines[4:6] = [summary_line(p), f"{timing_line(p)} · R:{p['range']}"]
    elif t.fire_type == "Overwatch":
        from core.sim_clock import SIM_FPS
        from core.sniper import timing_line, tower_profile
        p = tower_profile(t)
        lines[4:6] = [f"D:{t.dmg} R:Glbl · {timing_line(p)}", f"Paper DPS~{t.dmg * p['shots'] * SIM_FPS / p['cooldown']:.1f}"]
    elif t.fire_rate > 0 and t.fire_type not in ("Radius", "Spawner", "Beam", "TargetBeam"):
        from core.sim_clock import SIM_FPS
        lines.append(f"Paper DPS~{t.dmg * SIM_FPS / t.fire_rate:.1f}")
    from core.tower_paths import of
    if of(t):
        lines.insert(1, f"Path: {of(t).name}")
    for uid in t.upgrades:
        lines.append(f"+ {UPGRADE_DEFS.get(uid, {}).get('name', uid)}")
    return lines
