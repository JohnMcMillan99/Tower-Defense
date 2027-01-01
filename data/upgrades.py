# ==============================
# SOFTWARE UPGRADES (firmware patches)
# id → {name, desc, cost, traits, synergizes_with, dmg_mult, range_bonus, fire_rate_mult, heat_delta}
# heat_delta >0 = generates heat, <0 = cools / clears heat
# fire_rate_mult >0 = shoots faster (cooldown frames shrink)
# ==============================
UPGRADE_DEFS = {
    # Synergistic upgrades
    "switch_1": {"name": "Overclock Driver",     "desc": "+25% dmg, +heat",         "cost": 4,  "traits": ["switch"],   "synergizes_with": ["switch", "logic"],   "dmg_mult": 0.25, "range_bonus": 0, "fire_rate_mult": 0,    "heat_delta": 1.5},
    "switch_2": {"name": "Burst Gate Firmware",  "desc": "+40% fire rate, +heat",   "cost": 6,  "traits": ["switch"],   "synergizes_with": ["switch"],             "dmg_mult": 0,    "range_bonus": 0, "fire_rate_mult": 0.40, "heat_delta": 2.0},
    "charge_1": {"name": "Supercap Patch",       "desc": "+1 range, faster charge", "cost": 4,  "traits": ["charge"],   "synergizes_with": ["charge", "burst"],   "dmg_mult": 0,    "range_bonus": 1, "fire_rate_mult": 0.15, "heat_delta": -0.5},
    "charge_2": {"name": "EMP Discharge",        "desc": "AoE stun on burst, capped at 30%",       "cost": 7,  "traits": ["charge"],   "synergizes_with": ["charge"],             "dmg_mult": 0,    "range_bonus": 0, "fire_rate_mult": 0,    "heat_delta": 1.0},
    "resist_1": {"name": "Cooling Heatsink",     "desc": "-1.2 heat per shot, cools nearby towers", "cost": 5,  "traits": ["resist"],   "synergizes_with": ["resist", "heat"],     "dmg_mult": 0,    "range_bonus": 0, "fire_rate_mult": 0,    "heat_delta": -1.2},
    # resist_2 keeps its old id so saved loot still loads. It moved from Thermal to the Scanner.
    "resist_2": {"name": "Thermal Throttle",     "desc": "Scanner: +2s mark duration", "cost": 6, "traits": ["scan"], "synergizes_with": ["scan"], "dmg_mult": 0, "range_bonus": 0, "fire_rate_mult": 0, "heat_delta": 0, "mark_frames": 80},
    "scan_1":   {"name": "Multiplex Uplink",     "desc": "Scanner: +1 mark target", "cost": 6, "traits": ["scan"], "synergizes_with": ["scan"], "dmg_mult": 0, "range_bonus": 0, "fire_rate_mult": 0, "heat_delta": 0, "mark_targets": 1},
    "block_1":  {"name": "Rectifier Shield",     "desc": "-0.8 heat per shot, +10% dmg on Router", "cost": 4,  "traits": ["block"],    "synergizes_with": ["block", "flow"],      "dmg_mult": 0,    "range_bonus": 0, "fire_rate_mult": 0,    "heat_delta": -0.8},
    "block_2":  {"name": "Laser Diode Focus",    "desc": "+10% dmg on Router, +heat", "cost": 6,  "traits": ["block"],    "synergizes_with": ["block"],              "dmg_mult": 0,    "range_bonus": 0, "fire_rate_mult": 0,    "heat_delta": 0.5},
    "filter_1": {"name": "Inductive Trap",       "desc": "Sniper: kills refund 40% cooldown, +10% dmg", "cost": 5,  "traits": ["filter"],   "synergizes_with": ["filter", "magnetic"], "dmg_mult": 0,    "range_bonus": 0, "fire_rate_mult": 0,    "heat_delta": 0},
    "filter_2": {"name": "EMI Filter",           "desc": "Stun survivors, +10% dmg",       "cost": 7,  "traits": ["filter"],   "synergizes_with": ["filter"],             "dmg_mult": 0,    "range_bonus": 0, "fire_rate_mult": 0,    "heat_delta": 0},

    # Wildcard / general upgrades
    "wild_1":   {"name": "Quantum Patch",        "desc": "+15% dmg, +15% fire rate","cost": 5,  "traits": ["wildcard"], "synergizes_with": [],                     "dmg_mult": 0.15, "range_bonus": 0, "fire_rate_mult": 0.15, "heat_delta": 0.5},
    "wild_2":   {"name": "Nanite Antivirus",     "desc": "-0.3 heat per shot (not for Quantum)", "cost": 4,  "traits": ["wildcard"], "synergizes_with": [],                     "dmg_mult": 0,    "range_bonus": 0, "fire_rate_mult": 0,    "heat_delta": -0.3},
}

# Separate lists for choice logic
UPGRADE_SYNERGY = [k for k in UPGRADE_DEFS if not k.startswith("wild")]
UPGRADE_WILDCARD = [k for k in UPGRADE_DEFS if k.startswith("wild")]

# ==============================
# EGREM SPAWNING CONFIG
# ==============================
# Maps tower types to spawn parameters: {enemy_type, spawn_count, spawn_interval_frames}
EGREM_SPAWN_CONFIG = {
    "Neural Processor": {"enemy_type": "Drone",       "base_spawn": 2, "spawn_interval": 90, "wave_scale": 1.0},
    "Plasma Capacitor":  {"enemy_type": "Harvester",   "base_spawn": 1, "spawn_interval": 120, "wave_scale": 1.2},
    "Thermal Regulator":   {"enemy_type": "Drone",       "base_spawn": 3, "spawn_interval": 60, "wave_scale": 0.8},
    "Signal Router":      {"enemy_type": "Scout",       "base_spawn": 2, "spawn_interval": 75, "wave_scale": 1.1},
    "Quantum Field Gen":   {"enemy_type": "Adaptor",     "base_spawn": 1, "spawn_interval": 100, "wave_scale": 1.3},
    "Interlink Scanner":   {"enemy_type": "Scout",       "base_spawn": 1, "spawn_interval": 100, "wave_scale": 1.1},
}
