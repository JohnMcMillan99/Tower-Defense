"""
Shared game configuration.
"""

# Player-facing game title: window caption and menus.
GAME_TITLE = "Assimilator Defense"

# Set to True to enable debug logging to debug.log (useful for troubleshooting)
DEBUG = False

# In-run HUD readouts (Dev Tools + right-rail toggles write the same dict)
HUD_CONFIG = {
    "enemy_health_bars": True,
    "enemy_names": True,
    "damage_numbers": True,
}

# Persistent Collective (profile Dilithium ≠ run gold)
COLLECTIVE_CONFIG = {
    "currency_name": "Dilithium",
    "dilithium_on_defeat": 8,
    "dilithium_on_victory": 25,
}

# ---------------------------------------------------------------------------
# Tunable reward / economy loops (adjust freely for balance)
# ---------------------------------------------------------------------------
REWARD_CONFIG = {
    # Path tiles: starter + milestone grants + egrem drops into shared loot_bag
    "egrem_tile_drop_chance": 0.28,
    "starting_path_tiles": 1,       # Straight copies seeded on New Run
    "mini_boss_tile_count": 1,      # grant before upgrades so grow wins the last slot
    "boss_tile_count": 1,
    # Upgrade loot from milestone waves (shared loot_bag)
    "mini_boss_wave_interval": 5,
    "boss_wave_interval": 20,
    "mini_boss_upgrade_count": 1,
    "boss_upgrade_count": 1,  # was 2 — tighter bag pressure
    "boss_prefer_wildcard_chance": 0.55,
    "emp_min_wave": 15,             # EMP Discharge only in mini-boss drafts from here on
    "draft_offer_count": 3,         # milestone 1-of-3 slate size
    # Combat scale on those same waves. Loot is separate. Event yaml may
    # replace the roster on 10/15/20; HP/speed on milestone numbers come from
    # these knobs only (not stacked with yaml hp_mult / speed_mult).
    "mini_boss_hp_mult": 1.45,
    "boss_hp_mult": 1.85,
    "mini_boss_speed_mult": 1.12,
    "boss_speed_mult": 1.2,
}

# Shared loot bag: path tiles + upgrades compete for the same slots
# Full bag refuses new drops (no displace UI) — miss is recorded on the run.
LOOT_CONFIG = {
    "bag_slots": 4,
}

# Tower holding bench size (shop still 5; merge/place from here)
BENCH_CONFIG = {
    "tower_slots": 5,
}

# Gold income / starting purse — ~50% of prior rates (strong nerf)
ECONOMY_CONFIG = {
    "starting_gold": 25,
    "starting_lives": 20,
    "kill_gold_mult": 0.18,      # applied to base kill payout
    "kill_gold_base": 3,         # (base + difficulty * per) // 2
    "kill_gold_per_difficulty": 3,
    "wave_bonus_mult": 0.18,     # applied to clear bonus
    "wave_bonus_per_tower": 3,   # (towers * this + wave * per_wave) // 2
    "wave_bonus_per_wave": 4,
    "sell_grid_refund": 0.45,    # was 0.60; bench sales use it too
    "reroll_cost": 3,
}

# Wave size / spawn cadence / HP curve (read live — Dev Tools mutates this)
# Timing at 60 FPS, Auto on, clear_beat 2s, last-enemy tail ~3s:
#   size = min(size_cap, base_size + wave * per_wave)
#   spawn_s ≈ (size-1) * spawn_interval/60
#   ~80 waves × ~15s ≈ 20 min success. Deaths around wave 45–50 ≈ 12 min.
WAVE_CONFIG = {
    "base_size": 5,              # enemies = min(cap, base_size + wave * per_wave)
    "per_wave": 1,
    "size_cap": 22,              # keeps late spawns from dominating the clock
    "web_min": 3,
    "web_base": 5,
    "web_divisor": 2,
    "hp_scale_per_wave": 3.5,    # HP *= 1 + (wave-1) * this * difficulty
    "hp_mult": 6.0,              # flat HP multiplier (playtest: T4 board was ~5–10x too easy)
    "spawn_interval": 30,        # frames between spawns (30/60 = 0.5s)
}

# Fixed window. The board TILE shrinks to fit as the path grows.
# Zoom / pan stay off — polish later.
DISPLAY_CONFIG = {
    "fullscreen": True,
    "size": "desktop",           # Settings: desktop | 1280x720 | 1600x900 | 1920x1080
    "min_tile": 16,              # comfort floor; TILE still shrinks further if the map would clip
    "max_tile": 56,
}

# Tower identity knobs. Dev Tools mutates this table. Gold / HP stay elsewhere.
TOWER_CONFIG = {
    "plasma_burst_count": 3,     # Plasma Ball hits this many ranked targets
    "router_chain_dmg_mult": 1.0,  # scales Router damage after merge bonuses
}

# Neural beam ramp, shared by its hybrids. Linear over ramp_frames of sim time (40 = 1s).
RAMP_CONFIG = {
    "start_mult": 1.0,
    "cap_mult": 3.0,
    "ramp_frames": 200,
    "grace_frames": 20,          # time a target may leave range before the ramp resets
}

# Range per tier before upgrade bonuses. Tiers above T5 use t5.
# router_chain is reach each way along the path. Scanner range is in SCANNER_CONFIG.
RANGE_CONFIG = {
    "neural": {"t0": 3, "t1": 3, "t2": 4, "t3": 5, "t4": 6, "t5": 7},
    "plasma": {"t0": 2, "t1": 3, "t2": 3, "t3": 4, "t4": 5, "t5": 6},
    "thermal": {"t0": 4, "t1": 5, "t2": 6, "t3": 7, "t4": 8, "t5": 10},
    "router_chain": {"t0": 2, "t1": 3, "t2": 3, "t3": 4, "t4": 5, "t5": 6},
    "cortex": {"t0": 3, "t1": 3, "t2": 4, "t3": 5, "t4": 6, "t5": 7},
    "thermal_plasma": {"t0": 3, "t1": 4, "t2": 4, "t3": 5, "t4": 6, "t5": 7},
    "thermal_router": {"t0": 4, "t1": 5, "t2": 6, "t3": 7, "t4": 8, "t5": 10},
}

# Multiplier on damage after merge bonuses, before upgrades.
TIER_DAMAGE_CONFIG = {
    "neural": {"t0": 2.4, "t1": 3.9, "t2": 3.6, "t3": 3.0, "t4": 3.0, "t5": 3.0},
    "plasma": {"t0": 1.0, "t1": 1.25, "t2": 1.25, "t3": 1.1, "t4": 1.0, "t5": 1.0},
    "router": {"t0": 1.0, "t1": 1.0, "t2": 1.2, "t3": 1.2, "t4": 1.2, "t5": 1.2},
}

# Hybrids from T2 (core/hybrids.py). Shares of the matching parent's damage at the same tier.
# exposed = beside the path, safe = anywhere else. T3 values hold for higher tiers.
HYBRID_CONFIG = {
    "standard": {                # Cortex, Thermal Plasma Core, Thermal Router
        "exposed": {"t2": 1.2, "t3": 1.5},
        "safe": {"t2": 0.8, "t3": 0.8},
    },
    "neural_field": {            # share of Neural
        "exposed": {"t2": 0.7, "t3": 0.9},
        "safe": {"t2": 0.5, "t3": 0.5},
    },
    "quantum_burst": {           # share of Quantum per shot; T1 is SNIPER_CONFIG hybrid_share
        "exposed": {"t2": 0.45, "t3": 0.5},
        "safe": {"t2": 0.3, "t3": 0.3},
    },
    "beyond_t5_growth": 0.2,     # minimum growth per tier past T5
    "stack_cap_mult": 2.0,       # fastest soak from stacked latches on a hybrid
}

# Interlink Scanner. Dev Tools mutates this table. 40 frames = 1s at 1x.
# Per-tier tables use the highest listed tier for anything above T5.
SCANNER_CONFIG = {
    # Tuned with tools/scanner_coverage.py: ~25% of a wave marked at T0, ~100% at T4.
    "pulse_frames": 140,         # gap between pulses below fast_pulse_tier
    "fast_pulse_frames": 120,    # gap from fast_pulse_tier on
    "fast_pulse_tier": 2,
    "mark_frames": 160,          # mark duration
    "range": {"t0": 3, "t1": 3, "t2": 4, "t3": 5, "t4": 8, "t5": 9},
    "targets": {"t0": 1, "t1": 2, "t2": 3, "t3": 4, "t4": 6, "t5": 8},
    "mark_pct": {"t0": 20, "t1": 25, "t2": 30, "t3": 30, "t4": 30, "t5": 30},
    "strip_tier": 2,
    "strip_share": 0.5,          # share of resistance removed
    "jam_tier": 3,
    "jam_retune_mult": 2.0,      # multiplies the retune lead
    "jam_immune_frames": 160,    # after a jam ends
    "slow_tier": 4,
    "slow_pct": 25,
}

# Quantum sniper. Dev Tools mutates this table. 40 frames = 1s at 1x.
SNIPER_CONFIG = {
    "cooldown_frames": 120,      # gap between shots at every tier
    # Damage per shot, merge bonuses included. Tiers above T5 use t5.
    "shot_dmg": {"t0": 180, "t1": 1200, "t2": 3600, "t3": 10500, "t4": 17000, "t5": 26000},
    "hybrid_shots": 3,           # Quantum Burst Engine targets per volley
    "hybrid_share": 0.4,         # T1 share of shot_dmg per hybrid shot; T2+ in HYBRID_CONFIG
    "kill_refund": 0.4,          # Inductive Trap: share of cooldown refunded on a kill
}

# Heat / overheat. Dev Tools mutates this table. Gold / HP stay elsewhere.
HEAT_CONFIG = {
    "heat_per_shot": 0.8,        # base heat added on a real shot
    "max_heat": 10.0,
    "cool_per_frame": 0.20,      # passive cooling each combat frame
    "overheat_cooldown": 12,     # extra frames after a shot that hits max heat
    "heatsink_cool": 0.25,       # Cooling Heatsink aura, per frame, nearby towers
}

# Enemy stun from EMP Discharge / EMI Filter. Gold / HP stay elsewhere.
STUN_CONFIG = {
    "stun_frames": 36,
    "immune_frames": 84,         # after a stun ends; 36 of 120 frames caps stun at 30%
}

# Swarm reads the board each wave and resists whatever you stacked.
# Hybrid flag: resist hybrid shots + speed. Lineage tags: resist the
# types you actually placed (neural / plasma / …). Latch soak silences.
ADAPTATION_CONFIG = {
    # "assimilator": Assimilators own adaptation (tuned lineage + weakness).
    # "swarm": every enemy resists every stacked lineage (behavior before Dec 29, 2026).
    "mode": "assimilator",
    "toast": False,              # mid-screen wave-start popup; Round Guide still shows the tell
    "assimilator": {
        "weakness_mult": 1.5,    # damage from lineages the shield is not tuned to
        "retune_lead": 0.10,     # another lineage must out-damage the tuned one by this share of max HP
    },
    "others_share": 0.75,        # assimilator mode: share of swarm-mode resist/speed other enemies keep
    "recompute_every_n_waves": 1,  # 1 = snapshot placed towers at every wave start
    "hybrid_exposure": {
        "factor_per_point": 0.05,
        "max_factor": 0.5,
        "speed_boost_per_point": 0.02,
        "max_speed_boost": 0.4,
        "applies_to_tags": ["hybrid"],
    },
    "lineage": {
        "factor_per_point": 0.06,
        "max_factor": 0.45,
        "min_score": 1.5,  # one unmerged tower is not enough to adapt
        "tags": {
            "Neural Processor": "neural",
            "Plasma Capacitor": "plasma",
            "Thermal Regulator": "thermal",
            "Signal Router": "signal",
            "Quantum Field Gen": "quantum",
        },
    },
    "tier": {
        "base_weight": 1.0,
        "per_generation": 1.0,   # gen-3 counts 4x a base; was 0.5
        "dominate_share": 0.65,  # one lineage this dominant gets extra resist
        "dominate_mult": 1.35,
    },
}

# Assimilator stick + soak. Walls are still not placed in play.
LATCH_CONFIG = {
    "enabled": True,           # scan adjacent towers / (future) walls
    "chance_base": 0.4,        # roll per assimilator per frame when a target exists
    "scan_range": 5,           # parked wall search only; live tower latch is adjacent
    "conversion_frames": 360,  # one Assimilator converts a tower in ~6s
    # Dev: when True (or config.DEBUG), latch scan/stick/soak write debug.log
    "debug": False,
}

# Nanite Swarm / egrem: per-wave body budget from stored swarm tier.
# Ceiling lists stay out of Dev Tools (walker skips string lists).
SWARM_SPAWN_CONFIG = {
    "interval": 60,              # one body every N frames
    "wave_step": 10,             # extra body each time (wave-1) crosses this
    "base_count": {              # tier 3+ uses "3"
        "0": 2,
        "1": 3,
        "2": 4,
        "3": 5,
    },
    "ceiling": {
        "0": ["Drone", "Scout"],
        "1": ["Drone", "Scout", "Harvester"],
        "2": ["Harvester", "Adaptor"],
        "3": ["Adaptor"],
    },
}

# ---------------------------------------------------------------------------
# Scout / Sort Directive intel (Round Guide fog-of-war)
# ---------------------------------------------------------------------------
INTEL_CONFIG = {
    "max_intel": 100,
    "egrem_intel_gain": 8,
    "starting_intel": 0,
    # Egrem kills inject noise into remaining sort pool (Slice D)
    "egrem_noise_chance": 0.45,
    "egrem_noise_min": 1,
    "egrem_noise_max": 2,
    # Type-swap this many slots in the *next* planned wave toward injected types
    "egrem_reshape_swaps": 2,
    # Confidence = f(intel, waves_observed, noise). Shown on Round Guide.
    "confidence_intel_weight": 0.7,
    "confidence_noise_penalty": 0.08,  # per recent noise injection
    "confidence_floor": 0.15,
    # Higher min = more scout detail. First matching tier from the bottom wins.
    "tiers": [
        {"min": 0, "horizon": 1, "show_types": False, "show_percents": False, "label": "Contact"},
        {"min": 25, "horizon": 1, "show_types": True, "show_percents": True, "label": "Scan"},
        {"min": 50, "horizon": 2, "show_types": True, "show_percents": True, "label": "Tap"},
        {"min": 75, "horizon": 3, "show_types": True, "show_percents": True, "label": "Matrix"},
    ],
}

# ---------------------------------------------------------------------------
# Run flow — state machine owns time; these flags own verbs
# ---------------------------------------------------------------------------
RUN_FLOW_CONFIG = {
    "mode": "live_always",  # live_always | tft_timer | auto_chain
    "prep_seconds": 12,     # unused until tft_timer
    "clear_beat_seconds": 2,  # Auto gap after a clear, 60 sim frames per unit (3 s at 1x); 0 = instant chain
    "shop_during_combat": True,
    "place_towers_during_combat": True,
    "place_tiles_during_combat": True,
    "merge_during_combat": True,
    "allow_next_wave_button": True,
    # Success length. Sort planned_waves should be >= this.
    "victory_waves": 80,
    "endless_after_victory": False,
}


class PlayRules:
    """Which verbs are legal right now. PauseMenu forces all False."""

    __slots__ = ("sim_tick", "shop", "place_towers", "place_tiles", "merge", "next_wave")

    def __init__(self, sim_tick=True, shop=True, place_towers=True, place_tiles=True, merge=True, next_wave=True):
        self.sim_tick = sim_tick
        self.shop = shop
        self.place_towers = place_towers
        self.place_tiles = place_tiles
        self.merge = merge
        self.next_wave = next_wave


def wave_is_live(game) -> bool:
    """True when enemies or the spawn queue exist. Ignores MagicMock test doubles."""
    if game is None:
        return False
    enemies = getattr(game, "enemies", None)
    queue = getattr(game, "spawn_queue", None)
    if not isinstance(enemies, (list, tuple)):
        enemies = ()
    if not isinstance(queue, (list, tuple)):
        queue = ()
    return bool(enemies or queue)


def play_rules(game=None, pause_open=False) -> PlayRules:
    """Resolve verbs from RUN_FLOW_CONFIG. Pause overlay short-circuits everything."""
    if pause_open:
        return PlayRules(
            sim_tick=False, shop=False, place_towers=False,
            place_tiles=False, merge=False, next_wave=False,
        )
    from core.milestone_draft import draft_is_open
    if draft_is_open(game):
        return PlayRules(
            sim_tick=True, shop=False, place_towers=False,
            place_tiles=False, merge=False, next_wave=False,
        )
    cfg = RUN_FLOW_CONFIG
    live = wave_is_live(game)
    next_wave = bool(cfg.get("allow_next_wave_button", True))
    if cfg.get("mode") == "auto_chain":
        next_wave = False
    shop = place_towers = place_tiles = merge = True
    if live:
        shop = bool(cfg.get("shop_during_combat", True))
        place_towers = bool(cfg.get("place_towers_during_combat", True))
        place_tiles = bool(cfg.get("place_tiles_during_combat", True))
        merge = bool(cfg.get("merge_during_combat", True))
    return PlayRules(
        sim_tick=True, shop=shop, place_towers=place_towers,
        place_tiles=place_tiles, merge=merge, next_wave=next_wave,
    )


# ---------------------------------------------------------------------------
# Sort Directive orchestration (pool → directive → wave chunks)
# ---------------------------------------------------------------------------
SORT_CONFIG = {
    "enabled": True,
    "default_directive": "PowerSort",
    "planned_waves": 80,
    # None = random seed each run; set an int for reproducible harnesses
    "seed": None,
    # Pre-run: chance the directive name is hidden until Matrix intel
    "directive_hidden_chance": 0.35,
    # Optional forced picks for tests / harness (None = random offer)
    "force_directive": None,
    "force_modifiers": None,
    "force_hidden": None,
    # Descending Spike only: opening waves keep at most this many Assimilators.
    "spike_assim_cap": 2,
    "spike_assim_cap_waves": 8,
}

# Enemy mix in the shared run pool by origin wave. Waves before the first band
# keep equal odds. Each band applies from its first_wave until the next band.
ENEMY_MIX_CONFIG = {
    "enabled": True,
    "bands": [
        {"first_wave": 11, "Drone": 28, "Scout": 24, "Harvester": 20, "Adaptor": 16, "Assimilator": 12},
        {"first_wave": 21, "Drone": 22, "Scout": 20, "Harvester": 22, "Adaptor": 18, "Assimilator": 18},
        {"first_wave": 41, "Drone": 16, "Scout": 16, "Harvester": 22, "Adaptor": 23, "Assimilator": 23},
        {"first_wave": 61, "Drone": 12, "Scout": 12, "Harvester": 22, "Adaptor": 27, "Assimilator": 27},
    ],
    # Descending Spike stays hard-first, so it takes half of the curve.
    "spike_strength": 0.5,
    # Drone Bubble and Pivot Partition: pull toward origin-wave order after this wave.
    "blend_after_wave": 10,
    "blend_strength": 0.5,
}

# Remappable actions. Values are pygame.key.name() strings (escape, return, n).
# Settings writes the live copy via BindingsStore; this table is defaults only.
BINDINGS_CONFIG = {
    "pause": "escape",
    "confirm": "return",
    "cancel": "x",
    "next_wave": "n",
    "auto": "t",
    "reroll": "r",
    "rotate_ccw": "a",
    "rotate_cw": "d",
    "loot_1": "1",
    "loot_2": "2",
    "loot_3": "3",
    "loot_4": "4",
    "cycle_target": "f",
}


# One combat hook per Compile pick. Empty / missing keys = 1.0 / no override.
# Does not change wave order — that stays on the directive's restructure().
DIRECTIVE_COMBAT = {
    "PowerSort": {
        "lineage_factor_mult": 0.9,
    },
    "DescendingSpike": {
        "lineage_min_score": 1.0,
    },
    "DroneBubble": {
        "latch_chance_mult": 0.85,
    },
    "AssimilationMerge": {
        "latch_chance_mult": 1.5,
    },
    "PivotPartition": {
        "fill_per_frame_mult": 1.25,
    },
    "PriorityExtract": {
        "hybrid_speed_mult": 1.25,
    },
    "ResistanceBucket": {
        "lineage_factor_mult": 1.25,
    },
}


def log_debug(msg, data=None, location="main"):
    """Write debug log entry only when DEBUG is True."""
    if not DEBUG:
        return
    import json
    import time
    log_entry = {
        "timestamp": int(time.time() * 1000),
        "location": location,
        "message": msg,
        "data": data or {},
    }
    try:
        with open("debug.log", "a") as f:
            f.write(json.dumps(log_entry) + "\n")
    except Exception:
        pass
