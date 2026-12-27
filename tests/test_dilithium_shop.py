"""Thirty-item Dilithium shop: slots, refresh, intel max, and live effects."""
from core.app import App
from core.collective import (
    apply_to_run,
    card_by_id,
    ensure_shop,
    extra_tiles_for,
    refresh_closed_slots,
    shop_offerings,
    starting_intel_for,
    stubs,
    try_buy,
)
from core.game import Game
from core.run_setup import RunSetup, SortOffer
from core.save import MemorySaveStore
from data.tiles import get_tile_types
from models.tower import Tower
from config import ECONOMY_CONFIG, INTEL_CONFIG, LATCH_CONFIG, LOOT_CONFIG, WAVE_CONFIG


def _profile(dilithium=1000):
    app = App(headless=True, minimal_mode=True)
    app.select_slot(0)
    p = app.save_store.profile(0)
    p.dilithium = dilithium
    ensure_shop(p)
    return app, p


def test_shop_shows_three_cheapest_available():
    _app, p = _profile()
    offers = shop_offerings(p)
    assert len(offers) == 3
    assert [c["id"] for c in offers] == ["contact_ping", "tile_facing", "clear_stamp"]


def test_buy_closes_only_that_slot_until_fresh_run():
    app, p = _profile()
    first = shop_offerings(p)[0]
    others = [c["id"] for c in shop_offerings(p)[1:]]
    assert "installed" in try_buy(p, first["id"], slot=0)
    assert p.shop_closed[0] is True
    assert p.shop_closed[1] is False
    assert [c["id"] for c in shop_offerings(p)[1:]] == others
    assert try_buy(p, first["id"], slot=0).startswith("Sold out") or "already" in try_buy(p, first["id"], slot=0)
    app.save_store.record_run_over(0, victory=False)
    refreshed = shop_offerings(p)
    assert p.shop_closed[0] is False
    assert refreshed[0]["id"] != first["id"]
    assert first["id"] not in [c["id"] for c in refreshed]
    assert [c["id"] for c in refreshed[1:]] == others


def test_continue_does_not_refresh_closed_slot():
    app, p = _profile()
    first = shop_offerings(p)[0]
    try_buy(p, first["id"], slot=0)
    app.new_run()
    app.game.gold = 40
    app.on_wave_cleared(1)
    closed_before = list(p.shop_closed)
    slots_before = list(p.shop_slots)
    app.continue_run()
    assert list(p.shop_closed) == closed_before
    assert list(p.shop_slots) == slots_before
    assert p.shop_closed[0] is True


def test_owned_upgrades_stay_out_of_pool():
    _app, p = _profile(5000)
    p.unlock_ids = [c["id"] for c in stubs()[:10]]
    p.shop_slots = [None, None, None]
    p.shop_closed = [False, False, False]
    offers = shop_offerings(p)
    offered = {c["id"] for c in offers if c}
    assert offered.isdisjoint(set(p.unlock_ids))


def test_intel_patches_take_highest_start_and_do_not_stack():
    assert starting_intel_for(["contact_ping"]) == 8
    assert starting_intel_for(["contact_ping", "scan_boot"]) == 25
    assert starting_intel_for(["scan_boot", "power_sort_patch"], "PowerSort") == 25
    assert starting_intel_for(["power_sort_patch"], "DescendingSpike") == 0
    assert starting_intel_for(["spike_patch"], "DescendingSpike") == 25
    g = Game(minimal_mode=True, run_setup=RunSetup(seed=1, directive_name="PowerSort", directive_hidden=False))
    apply_to_run(g, ["contact_ping", "scan_boot", "power_sort_patch"])
    assert g.intel == 25


def test_bought_patches_apply_on_next_new_run_not_continue():
    app, p = _profile()
    app.new_run()
    gold = app.game.gold
    p.unlock_ids = ["start_gold_1"]
    app.on_wave_cleared(1)
    app.continue_run()
    assert app.game.gold == gold
    app.new_run()
    assert app.game.gold == int(ECONOMY_CONFIG.get("starting_gold", 25)) + 5


def test_bench_racks_stack_and_are_expensive():
    assert card_by_id("bench_slot_1")["cost"] == 330
    assert card_by_id("bench_slot_2")["cost"] == 350
    g = Game(minimal_mode=True)
    apply_to_run(g, ["bench_slot_1", "bench_slot_2"])
    assert len(g.bench) == 7


def test_spare_straight_wide_bag_and_scan_boot():
    g = Game(minimal_mode=True)
    apply_to_run(g, ["spare_straight", "wide_bag", "scan_boot"])
    straights = [s for s in g.loot_bag if isinstance(s, dict) and s.get("name") == "Straight"]
    assert len(straights) == 2
    assert len(g.loot_bag) == 5
    assert g.intel == 25


def test_hold_card_survives_one_reroll():
    g = Game(minimal_mode=True)
    apply_to_run(g, ["hold_card"])
    g.gold = 20
    held = dict(g.shop[0])
    assert g.economy.toggle_shop_lock(0) is True
    assert g.economy.reroll_shop() is True
    assert g.shop[0] == held
    assert g.shop_locked[0] is False


def test_tile_facing_keeps_last_rotation():
    g = Game(minimal_mode=True)
    apply_to_run(g, ["tile_facing"])
    g.last_tile_rotation = 2
    idx = next(i for i, s in enumerate(g.loot_bag) if isinstance(s, dict))
    g.economy.select_loot(idx)
    assert g.selected_tile_rotation == 2


def test_merge_caption_names_reason():
    g = Game(minimal_mode=True)
    apply_to_run(g, ["merge_caption"])
    g.bench[0] = Tower(0, 0, "Neural Processor")
    g.bench[1] = Tower(0, 0, "Thermal Regulator")
    g.merge_tower_1 = 0
    g.merge_tower_2 = 1
    g.incompatible_preview = True
    g.incompatible_show_until = 999
    info = g.economy.get_incompatible_preview_info(0)
    assert info["label"].startswith("No hybrid")


def test_assim_default_and_long_soak_do_not_mutate_config():
    frames = LATCH_CONFIG["conversion_frames"]
    g = Game(minimal_mode=True)
    apply_to_run(g, ["assim_default", "long_soak"])
    tower = Tower(0, 0, "Neural Processor")
    plasma = Tower(0, 0, "Plasma Capacitor")
    thermal = Tower(0, 0, "Thermal Regulator")
    assert tower.target_mode == "assimilator"
    assert plasma.target_mode == "assimilator"
    assert thermal.target_mode == "first"
    assert g.conversion_frames == 420
    assert LATCH_CONFIG["conversion_frames"] == frames
    Tower.default_target_mode = "first"


def test_clear_stamp_and_egrem_intel():
    g = Game(minimal_mode=True)
    apply_to_run(g, ["clear_stamp", "egrem_survey", "egrem_spark"])
    g.wave_manager.start_next_wave(frame=0, forced=True)
    g.enemies = []
    g.spawn_queue = []
    before = g.intel
    g.wave_manager.update_wave(1)
    assert g.intel == before + 2

    from models.enemy import Enemy
    g.wave_manager.start_next_wave(frame=2, forced=True)
    e = Enemy(g.path, "Drone", 1, is_egrem_spawned=True, web_mode=g.web_mode)
    e.alive = False
    keeper = Enemy(g.path, "Drone", 1, web_mode=g.web_mode)
    g.enemies = [e, keeper]
    g.wave_active = True
    before = g.intel
    g.wave_manager.update_wave(2)
    assert g.intel == before + 12 + 4
    e2 = Enemy(g.path, "Drone", 1, is_egrem_spawned=True, web_mode=g.web_mode)
    e2.alive = False
    g.enemies = [e2, keeper]
    g.wave_active = True
    before = g.intel
    g.wave_manager.update_wave(3)
    assert g.intel == before + 12


def test_deep_contact_and_hidden_scan():
    g = Game(minimal_mode=True, run_setup=RunSetup(seed=3, directive_name="PowerSort", directive_hidden=True))
    apply_to_run(g, ["deep_contact", "hidden_scan"])
    g.intel = 0
    preview = g.wave_manager.preview_upcoming()
    assert preview["tier_label"] == "Contact"
    assert len(preview["waves"]) == 2
    assert preview["waves"][0]["show_types"] is False
    g.intel = 25
    preview = g.wave_manager.preview_upcoming()
    assert preview["directive_hidden"] is True
    assert preview["directive_hint"] != "???"


def test_compile_seats_safe_seat_and_reroll():
    app = App(headless=True, minimal_mode=True)
    app.select_slot(0)
    app.open_sort_offer()
    assert len(app.sort_offer.directives) == 3
    before = list(app.sort_offer.directives)
    app.reroll_sort_offer()
    assert app.sort_offer.directives == before

    app.save_store.profile(0).unlock_ids = ["fifth_seat", "safe_seat", "compile_reroll"]
    app.open_sort_offer()
    assert len(app.sort_offer.directives) == 5
    assert "PowerSort" in app.sort_offer.directives
    assert app.compile_rerolls_left == 1
    app.reroll_sort_offer()
    assert app.compile_rerolls_left == 0
    app.reroll_sort_offer()
    assert app.compile_rerolls_left == 0

    offer = SortOffer.roll(seed=11, offer_count=4, include_power_sort=True)
    assert len(offer.directives) == 4
    assert "PowerSort" in offer.directives


def test_archive_key_unhides_directive():
    g = Game(minimal_mode=True, run_setup=RunSetup(seed=4, directive_name="DroneBubble", directive_hidden=True))
    apply_to_run(g, ["archive_key"])
    assert g.run_setup.directive_hidden is False


def test_dogleg_and_loop_enter_pool_only_when_owned():
    names = {t["name"] for t in get_tile_types(False)}
    assert "Dogleg" not in names and "Loop" not in names
    extras = extra_tiles_for(["dogleg_tile", "loop_permit"])
    assert {t["name"] for t in extras} == {"Dogleg", "Loop"}
    g = Game(minimal_mode=True)
    apply_to_run(g, ["dogleg_tile", "loop_permit"])
    pool = {t["name"] for t in g.economy._tile_pool()}
    assert "Dogleg" in pool and "Loop" in pool


def _find_placement(game, tile):
    ex, ey = game.path[-1]
    for rot in range(4):
        for dx in range(-3, 4):
            for dy in range(-3, 4):
                gx, gy = ex + dx, ey + dy
                if game.can_place_tile(tile, gx, gy, rot):
                    return gx, gy, rot
    return None


def test_dogleg_and_loop_append_path():
    g = Game(minimal_mode=True)
    apply_to_run(g, ["dogleg_tile", "loop_permit"])
    dogleg = next(t for t in extra_tiles_for(["dogleg_tile"]) if t["name"] == "Dogleg")
    loop = next(t for t in extra_tiles_for(["loop_permit"]) if t["name"] == "Loop")
    place = _find_placement(g, dogleg)
    assert place is not None, "Dogleg should attach at path end"
    before = list(g.path)
    g.place_map_tile(dogleg, *place)
    assert g.path[: len(before)] == before
    assert len(g.path) > len(before)
    place = _find_placement(g, loop)
    assert place is not None, "Loop should attach at path end"
    before = list(g.path)
    g.place_map_tile(loop, *place)
    assert g.path[: len(before)] == before
    assert len(g.path) == len(before) + 4
    assert g.path[-1] == g.path_graph.end


def test_curve_bias_prefers_long_tiles_in_full_mode(monkeypatch):
    g = Game(minimal_mode=False)
    apply_to_run(g, ["curve_bias"])
    g.shop_power_level = 2
    picks = [g.economy._pick_random_tile(milestone=True)["name"] for _ in range(40)]
    assert picks.count("Long Straight") + picks.count("S-Curve") >= 20


def test_gold_and_hp_stay_frozen():
    assert WAVE_CONFIG["hp_mult"] == 6.0
    assert ECONOMY_CONFIG["kill_gold_mult"] == 0.18
    assert ECONOMY_CONFIG["wave_bonus_mult"] == 0.18
    assert INTEL_CONFIG["starting_intel"] == 0
    assert LOOT_CONFIG["bag_slots"] == 4


def test_shop_slots_persist(tmp_path):
    path = str(tmp_path / "profiles.json")
    store = MemorySaveStore(path=path)
    p = store.profile(0)
    p.dilithium = 25
    ensure_shop(p)
    try_buy(p, "contact_ping", slot=0)
    store.persist()
    loaded = MemorySaveStore(path=path)
    lp = loaded.profile(0)
    assert lp.shop_closed[0] is True
    assert lp.shop_slots[0] == "contact_ping"
    refresh_closed_slots(lp)
    assert lp.shop_closed[0] is False
    assert lp.shop_slots[0] != "contact_ping"
