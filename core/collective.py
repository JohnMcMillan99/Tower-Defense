"""Collective — persistent firmware bought with Dilithium (not run gold)."""
from __future__ import annotations

from typing import List, Optional, Sequence

from config import COLLECTIVE_CONFIG

CURRENCY = COLLECTIVE_CONFIG.get("currency_name", "Dilithium")
SHOP_SLOTS = 3

# Thirty Dilithium purchasables. Bench racks are S-tier and sit above the high band.
COLLECTIVE_STUBS = [
    {"id": "contact_ping", "name": "Contact Ping", "cost": 25, "blurb": "New Run starts at intel 8.", "effect": "starting intel 8"},
    {"id": "tile_facing", "name": "Tile Facing", "cost": 30, "blurb": "Next path tile keeps the last rotation.", "effect": "keep tile rotation"},
    {"id": "clear_stamp", "name": "Clear Stamp", "cost": 40, "blurb": "Each WaveClear grants +2 intel.", "effect": "WaveClear +2 intel"},
    {"id": "hold_card", "name": "Hold Card", "cost": 50, "blurb": "Right-click a shop tower to lock it through one reroll.", "effect": "lock one shop card"},
    {"id": "egrem_spark", "name": "Egrem Spark", "cost": 55, "blurb": "First egrem kill each run grants +4 intel.", "effect": "first egrem +4 intel"},
    {"id": "spare_straight", "name": "Spare Straight", "cost": 60, "blurb": "New Run seeds two Straight tiles.", "effect": "starting Straights 2"},
    {"id": "scan_boot", "name": "Scan Boot", "cost": 80, "blurb": "New Run starts at Scan.", "effect": "starting intel 25"},
    {"id": "merge_caption", "name": "Merge Caption", "cost": 90, "blurb": "Incompatible merge preview names the reason.", "effect": "incompatible reason"},
    {"id": "fourth_seat", "name": "Fourth Seat", "cost": 110, "blurb": "Compile offers four Sort Directives.", "effect": "Compile offers 4"},
    {"id": "egrem_survey", "name": "Egrem Survey", "cost": 115, "blurb": "Egrem kills grant 12 intel.", "effect": "egrem intel 12"},
    {"id": "start_gold_1", "name": "Seed Capacitor", "cost": 120, "blurb": "+5 starting gold. Boot reserve.", "effect": "start_gold +5"},
    {"id": "draft_traits", "name": "Draft Traits", "cost": 130, "blurb": "Milestone draft cards show upgrade traits.", "effect": "draft shows traits"},
    {"id": "compile_reroll", "name": "Compile Reroll", "cost": 140, "blurb": "One free Compile offer reroll per New Run.", "effect": "free Compile reroll"},
    {"id": "reroll_cheap", "name": "Cache Flush", "cost": 150, "blurb": "Shop reroll costs 1. Purge noise.", "effect": "reroll_cost 1"},
    {"id": "power_sort_patch", "name": "Power Sort Patch", "cost": 160, "blurb": "Power Sort runs start at Scan.", "effect": "Power Sort intel 25"},
    {"id": "hidden_scan", "name": "Hidden Scan", "cost": 170, "blurb": "Hidden directive name reveals at Scan.", "effect": "reveal hidden at Scan"},
    {"id": "spike_patch", "name": "Spike Patch", "cost": 180, "blurb": "Descending Spike runs start at Scan.", "effect": "Descending Spike intel 25"},
    {"id": "assim_default", "name": "Assim Default", "cost": 190, "blurb": "New towers with targeting default to Assimilator targeting.", "effect": "default target Assimilator"},
    {"id": "wide_bag", "name": "Wide Bag", "cost": 220, "blurb": "Loot bag grows from 4 to 5.", "effect": "bag slots 5"},
    {"id": "long_soak", "name": "Long Soak", "cost": 240, "blurb": "One Assimilator needs 420 frames to convert.", "effect": "conversion_frames 420"},
    {"id": "safe_seat", "name": "Safe Seat", "cost": 260, "blurb": "Compile always includes Power Sort.", "effect": "Compile includes Power Sort"},
    {"id": "deep_contact", "name": "Deep Contact", "cost": 280, "blurb": "Contact horizon becomes 2 waves, still without types.", "effect": "Contact horizon 2"},
    {"id": "bench_slot_1", "name": "Aux Rack", "cost": 330, "blurb": "Extra bench bay. Isolation hardware.", "effect": "bench_slots +1"},
    {"id": "bench_slot_2", "name": "Second Rack", "cost": 350, "blurb": "Another bench bay. Stacks with Aux Rack.", "effect": "bench_slots +1"},
    {"id": "dogleg_tile", "name": "Dogleg Tile", "cost": 370, "blurb": "Adds the Dogleg path tile to rewards.", "effect": "unlock Dogleg tile"},
    {"id": "peel_mark", "name": "Peel Mark", "cost": 390, "blurb": "Latched towers pulse on the board.", "effect": "pulse latched towers"},
    {"id": "loop_permit", "name": "Loop Permit", "cost": 410, "blurb": "Adds the Loop path tile to rewards.", "effect": "unlock Loop tile"},
    {"id": "fifth_seat", "name": "Fifth Seat", "cost": 430, "blurb": "Compile offers five Sort Directives.", "effect": "Compile offers 5"},
    {"id": "curve_bias", "name": "Curve Bias", "cost": 450, "blurb": "Milestone tiles prefer Long Straight and S-Curve.", "effect": "prefer long path tiles"},
    {"id": "archive_key", "name": "Archive Key", "cost": 470, "blurb": "Compile never hides the directive name.", "effect": "directive never hidden"},
]

DOGLEG_TILE = {
    "name": "Dogleg",
    "width": 3,
    "height": 2,
    "base_cost": 16,
    "path_grid": [[True, True, False], [False, True, True]],
    "entry_side": "W",
    "exit_side": "E",
    "unlock_level": 2,
    "traits": ["path_complex"],
}

LOOP_TILE = {
    "name": "Loop",
    "width": 2,
    "height": 2,
    "base_cost": 20,
    "path_grid": [[True, True], [True, True]],
    "entry_side": "W",
    "exit_side": "E",
    "unlock_level": 2,
    "traits": ["path_loop"],
}


def stubs() -> List[dict]:
    return list(COLLECTIVE_STUBS)


def card_by_id(unlock_id: str) -> Optional[dict]:
    return next((c for c in COLLECTIVE_STUBS if c["id"] == unlock_id), None)


def owned(profile, unlock_id: str) -> bool:
    return unlock_id in (getattr(profile, "unlock_ids", None) or [])


def _ensure_shop_state(profile) -> None:
    slots = list(getattr(profile, "shop_slots", None) or [])
    closed = list(getattr(profile, "shop_closed", None) or [])
    while len(slots) < SHOP_SLOTS:
        slots.append(None)
    while len(closed) < SHOP_SLOTS:
        closed.append(False)
    profile.shop_slots = slots[:SHOP_SLOTS]
    profile.shop_closed = [bool(x) for x in closed[:SHOP_SLOTS]]


def available_upgrades(profile) -> List[dict]:
    owned_ids = set(getattr(profile, "unlock_ids", None) or [])
    return [c for c in COLLECTIVE_STUBS if c["id"] not in owned_ids]


def _next_offer(profile, reserved: Sequence[Optional[str]]) -> Optional[str]:
    taken = {uid for uid in reserved if uid}
    for card in available_upgrades(profile):
        if card["id"] not in taken:
            return card["id"]
    return None


def ensure_shop(profile) -> List[Optional[str]]:
    """Fill empty open slots with the cheapest available upgrades."""
    _ensure_shop_state(profile)
    owned_ids = set(profile.unlock_ids or [])
    for i in range(SHOP_SLOTS):
        uid = profile.shop_slots[i]
        if profile.shop_closed[i]:
            continue
        if uid and uid not in owned_ids and card_by_id(uid):
            continue
        profile.shop_slots[i] = _next_offer(profile, profile.shop_slots)
    return list(profile.shop_slots)


def shop_offerings(profile) -> List[Optional[dict]]:
    ensure_shop(profile)
    out = []
    for uid in profile.shop_slots:
        out.append(card_by_id(uid) if uid else None)
    return out


def refresh_closed_slots(profile) -> None:
    """After a finished run, reopen closed slots with new available upgrades."""
    _ensure_shop_state(profile)
    for i in range(SHOP_SLOTS):
        if not profile.shop_closed[i]:
            continue
        profile.shop_closed[i] = False
        profile.shop_slots[i] = None
    ensure_shop(profile)


def try_buy(profile, unlock_id: str, slot: Optional[int] = None) -> Optional[str]:
    """Spend Dilithium and mark an unlock. Applies on the next New Run."""
    card = card_by_id(unlock_id)
    if card is None:
        return "Unknown patch"
    if owned(profile, unlock_id):
        return f"{card['name']} already installed"
    ensure_shop(profile)
    if slot is None:
        slot = next((i for i, uid in enumerate(profile.shop_slots) if uid == unlock_id), None)
    if slot is None or slot < 0 or slot >= SHOP_SLOTS:
        return "Not offered"
    if profile.shop_closed[slot]:
        return "Sold out until next run"
    if profile.shop_slots[slot] != unlock_id:
        return "Not offered"
    cost = int(card["cost"])
    purse = int(getattr(profile, "dilithium", 0) or 0)
    if purse < cost:
        return f"Insufficient {CURRENCY}"
    profile.dilithium = purse - cost
    profile.unlock_ids.append(unlock_id)
    profile.shop_closed[slot] = True
    return f"{card['name']} installed — applies on next New Run"


def starting_intel_for(unlock_ids: Sequence[str], directive_name: str = "") -> int:
    ids = set(unlock_ids or [])
    intel = 0
    if "contact_ping" in ids:
        intel = max(intel, 8)
    if "scan_boot" in ids:
        intel = max(intel, 25)
    if "power_sort_patch" in ids and directive_name == "PowerSort":
        intel = max(intel, 25)
    if "spike_patch" in ids and directive_name == "DescendingSpike":
        intel = max(intel, 25)
    return intel


def compile_offer_count(unlock_ids: Sequence[str]) -> int:
    ids = set(unlock_ids or [])
    if "fifth_seat" in ids:
        return 5
    if "fourth_seat" in ids:
        return 4
    return 3


def extra_tiles_for(unlock_ids: Sequence[str]) -> List[dict]:
    ids = set(unlock_ids or [])
    tiles = []
    if "dogleg_tile" in ids:
        tiles.append(dict(DOGLEG_TILE))
    if "loop_permit" in ids:
        tiles.append(dict(LOOP_TILE))
    return tiles


def apply_to_run(game, unlock_ids: Optional[Sequence[str]] = None) -> None:
    """Mutate this Game only. Never writes back into ECONOMY/BENCH/LATCH config."""
    ids = set(unlock_ids or [])
    game.collective_ids = set(ids)
    if "bench_slot_1" in ids:
        slots = getattr(game, "bench", None)
        if isinstance(slots, list):
            game.bench.append(None)
    if "bench_slot_2" in ids:
        slots = getattr(game, "bench", None)
        if isinstance(slots, list):
            game.bench.append(None)
    if "reroll_cheap" in ids:
        game.reroll_cost = 1
    if "start_gold_1" in ids:
        game.gold = int(getattr(game, "gold", 0) or 0) + 5
    if "wide_bag" in ids:
        bag = getattr(game, "loot_bag", None)
        if isinstance(bag, list) and len(bag) < 5:
            bag.extend([None] * (5 - len(bag)))
    if "spare_straight" in ids:
        eco = getattr(game, "economy", None)
        if eco is not None:
            tile = eco._straight_tile()
            if tile is not None:
                eco.try_add_loot(tile)
    directive = ""
    setup = getattr(game, "run_setup", None)
    if setup is not None:
        directive = str(getattr(setup, "directive_name", "") or "")
        if "archive_key" in ids:
            setup.directive_hidden = False
            from core.sort_directives import get_directive
            setup.directive_label = get_directive(setup.directive_name).display_name
    intel = starting_intel_for(ids, directive)
    if intel:
        game.intel = max(int(getattr(game, "intel", 0) or 0), intel)
    if "long_soak" in ids:
        game.conversion_frames = 420
    if "assim_default" in ids:
        from models.tower import Tower
        Tower.default_target_mode = "assimilator"
        for tower in list(getattr(game, "towers", None) or []) + list(getattr(game, "bench", None) or []):
            if tower is not None and getattr(tower, "uses_target_mode", lambda: False)():
                tower.target_mode = "assimilator"
    else:
        from models.tower import Tower
        Tower.default_target_mode = "first"
    apply_run_flags(game, ids)
    game.shop_locked = [False] * 5
    game.last_tile_rotation = 0
    game.egrem_spark_used = False


def apply_run_flags(game, unlock_ids: Optional[Sequence[str]] = None) -> None:
    """Restore in-run Collective flags without changing gold, bench, bag, or intel."""
    ids = set(unlock_ids or [])
    game.collective_ids = set(ids)
    if "long_soak" in ids:
        game.conversion_frames = 420
    from models.tower import Tower
    Tower.default_target_mode = "assimilator" if "assim_default" in ids else "first"
    game.hold_card = "hold_card" in ids
    game.tile_facing = "tile_facing" in ids
    game.merge_caption = "merge_caption" in ids
    game.draft_traits = "draft_traits" in ids
    game.peel_mark = "peel_mark" in ids
    game.curve_bias = "curve_bias" in ids
    game.clear_stamp = "clear_stamp" in ids
    game.egrem_spark = "egrem_spark" in ids
    game.egrem_intel_gain = 12 if "egrem_survey" in ids else None
    game.deep_contact = "deep_contact" in ids
    game.hidden_scan = "hidden_scan" in ids
    game.compile_reroll = "compile_reroll" in ids
    if not hasattr(game, "shop_locked") or not isinstance(game.shop_locked, list):
        game.shop_locked = [False] * 5
    if not hasattr(game, "last_tile_rotation"):
        game.last_tile_rotation = 0
    if not hasattr(game, "egrem_spark_used"):
        game.egrem_spark_used = False


def incompatible_reason(tower1, tower2) -> str:
    if tower1 is None or tower2 is None:
        return "Incompatible"
    if tower1.get_merge_tier() != tower2.get_merge_tier():
        return "Wrong tier"
    pair = f"{tower1.base_type} + {tower2.base_type}"
    return f"No hybrid for {pair}"
