"""Hover copy for shop / bench cards. Stats come from live tower tables."""
from __future__ import annotations

from data.upgrades import UPGRADE_DEFS
from models.tower import Tower

FIRE_BLURBS = {
    "TargetBeam": "Locks one target by targeting mode. Damage ramps while the beam stays on it.",
    "Ball": "Burst shot. Hits several ranked enemies in range.",
    "DirectionalBeam": "Hits every enemy along the aimed line out to max range.",
    "Track": "Damages and slows enemies on the adjacent path tile.",
    "Overwatch": "Chips every enemy on the map. Slow fire rate.",
    "Spawner": "Wrong-tier egrem. Spawns swarm units during combat.",
}

ROLE_BLURBS = {
    "Neural Processor": "Single-target beam. Default aim: First.",
    "Plasma Capacitor": "Burst. Hits a small pack in range.",
    "Thermal Regulator": "Line clearer. Aim the beam.",
    "Signal Router": "Path control. Slows the aimed tile.",
    "Quantum Field Gen": "Global chip damage.",
    "Nanite Swarm": "Egrem spawner. No direct fire.",
}


def tower_tooltip_lines(tower_type: str, cost=None, tower=None) -> list[str]:
    base = Tower.BASE_TYPES.get(tower_type) or Tower.BASE_TYPES["Neural Processor"]
    name = getattr(tower, "get_display_name", lambda: tower_type)() if tower is not None else (
        base.get("display") or tower_type
    )
    fire_type = getattr(tower, "fire_type", None) or base.get("fire_type", "Ball")
    dmg = getattr(tower, "dmg", base.get("dmg", 0))
    rng = getattr(tower, "range", base.get("range", 0))
    fire_rate = getattr(tower, "fire_rate", base.get("fire_rate", 0))
    lines = [
        str(name),
        ROLE_BLURBS.get(tower_type, "Hardware tower."),
        FIRE_BLURBS.get(fire_type, fire_type),
        f"DMG {dmg}   Range {rng}   Fire {fire_rate}",
        f"Type {fire_type}",
    ]
    if fire_type in ("Beam", "TargetBeam", "Ball"):
        mode = getattr(tower, "target_mode", "first") if tower is not None else "first"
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
    if upgrade.get("cost") is not None:
        lines.append(f"Apply cost ${int(upgrade['cost'])}")
    traits = upgrade.get("traits") or []
    if traits:
        lines.append("Traits: " + ", ".join(traits))
    lines.append("Click to select, then click a tower")
    return lines
