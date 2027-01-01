"""Milestone WaveClear 1-of-3 draft: slate, pick, Auto hold, checkpoint, bots."""
import random

from config import ECONOMY_CONFIG, REWARD_CONFIG, RUN_FLOW_CONFIG, WAVE_CONFIG, play_rules
from core.app import App
from core.checkpoint import restore_run, snapshot_run
from core.game import Game
from core.milestone_draft import bot_pick_index, draft_is_open
from core.playtest import PlayBot
from data.upgrades import UPGRADE_DEFS
from models.tower import Tower


def _clear_wave(game, wave, frame=30):
    game.round_num = wave
    game.wave_active = True
    game.enemies = []
    game.spawn_queue = []
    game.wave_manager.update_wave(frame)


def test_mini_boss_opens_tile_plus_two_unique_upgrades():
    game = Game(minimal_mode=True)
    bag_before = list(game.loot_bag)
    gold_before = game.gold
    _clear_wave(game, 5)
    assert draft_is_open(game)
    offers = game.milestone_draft["offers"]
    assert game.milestone_draft["kind"] == "mini_boss"
    assert len(offers) == 3
    assert isinstance(offers[0], dict) and offers[0].get("name")
    upgrades = [item for item in offers if isinstance(item, str)]
    assert len(upgrades) == 2
    assert len(set(upgrades)) == 2
    assert all(uid in UPGRADE_DEFS for uid in upgrades)
    assert game.loot_bag == bag_before
    assert game.gold == gold_before + max(
        0,
        int(((len(game.towers) * ECONOMY_CONFIG["wave_bonus_per_tower"] + 5 * ECONOMY_CONFIG["wave_bonus_per_wave"]) // 2)
            * ECONOMY_CONFIG["wave_bonus_mult"]),
    )
    assert WAVE_CONFIG["hp_mult"] == 6.0
    assert ECONOMY_CONFIG["kill_gold_mult"] == 0.18
    assert ECONOMY_CONFIG["wave_bonus_mult"] == 0.18


def test_non_milestone_clear_does_not_open_draft():
    game = Game(minimal_mode=True)
    _clear_wave(game, 4)
    assert draft_is_open(game) is False
    assert game.round_num == 5


def test_pick_keeps_one_offer_and_closes_draft():
    game = Game(minimal_mode=True)
    _clear_wave(game, 5)
    offers = list(game.milestone_draft["offers"])
    assert game.economy.pick_milestone_draft(1) is True
    assert draft_is_open(game) is False
    kept = [item for item in game.loot_bag if item is not None]
    assert offers[1] in kept or (
        isinstance(offers[1], dict) and any(isinstance(s, dict) and s.get("name") == offers[1].get("name") for s in kept)
    )
    assert sum(1 for s in game.loot_bag if s is not None) == 2  # starter Straight + pick


def test_draft_blocks_shop_and_next_wave():
    game = Game(minimal_mode=True)
    _clear_wave(game, 5)
    rules = play_rules(game, pause_open=False)
    assert rules.shop is False
    assert rules.next_wave is False
    assert rules.merge is False
    game.wave_manager.start_next_wave(40, forced=True)
    assert game.wave_active is False


def test_auto_holds_until_pick(monkeypatch):
    monkeypatch.setitem(RUN_FLOW_CONFIG, "clear_beat_seconds", 2)
    monkeypatch.setitem(RUN_FLOW_CONFIG, "victory_waves", 99)
    game = Game(minimal_mode=True)
    game.auto_mode = True
    game.current_frame = 10
    _clear_wave(game, 5, frame=10)
    assert draft_is_open(game)
    assert game.clear_beat_until is None
    game.wave_manager.update_wave(200)
    assert game.wave_active is False
    game.current_frame = 200
    assert game.economy.pick_milestone_draft(0) is True
    assert game.clear_beat_until == 320
    game.wave_manager.update_wave(319)
    assert game.wave_active is False
    game.wave_manager.update_wave(320)
    assert game.wave_active is True


def test_full_bag_skips_draft_and_records_one_miss():
    game = Game(minimal_mode=True)
    for i in range(len(game.loot_bag)):
        game.loot_bag[i] = {"name": "Straight", "width": 2}
    _clear_wave(game, 5)
    assert draft_is_open(game) is False
    assert game.loot_misses == 1
    assert game.last_loot_miss["kind"] == "draft"
    assert game.last_loot_miss["source"] == "mini_boss"
    assert game.round_num == 6


def test_egrem_tile_still_goes_straight_into_bag(monkeypatch):
    monkeypatch.setitem(REWARD_CONFIG, "egrem_tile_drop_chance", 1.0)
    game = Game(minimal_mode=True)
    before = sum(1 for s in game.loot_bag if s is not None)
    assert game.economy.try_grant_egrem_tile_drop() is True
    assert sum(1 for s in game.loot_bag if s is not None) == before + 1
    assert draft_is_open(game) is False


def test_boss_upgrade_rolls_keep_wildcard_lean(monkeypatch):
    monkeypatch.setitem(REWARD_CONFIG, "boss_prefer_wildcard_chance", 1.0)
    game = Game(minimal_mode=True)
    random.seed(3)
    _clear_wave(game, 20)
    upgrades = [item for item in game.milestone_draft["offers"] if isinstance(item, str)]
    assert upgrades
    assert all(uid.startswith("wild") for uid in upgrades)


def test_wave_80_drafts_then_victory(monkeypatch):
    monkeypatch.setitem(RUN_FLOW_CONFIG, "victory_waves", 80)
    monkeypatch.setitem(RUN_FLOW_CONFIG, "endless_after_victory", False)
    app = App(headless=True, minimal_mode=True)
    app.select_slot(0)
    app.new_run()
    _clear_wave(app.game, 80)
    assert draft_is_open(app.game)
    assert app.game.game_over is False
    assert app.game.milestone_draft["pending_victory"] is True
    assert app.game.economy.pick_milestone_draft(0) is True
    assert app.game.game_over is True
    assert app.game.run_over_reason == "victory"


def test_checkpoint_restores_pending_offers():
    app = App(headless=True, minimal_mode=True)
    app.select_slot(0)
    app.new_run()
    _clear_wave(app.game, 5)
    offers = [item if not isinstance(item, dict) else dict(item) for item in app.game.milestone_draft["offers"]]
    snap = snapshot_run(app.game)
    assert snap["milestone_draft"]["offers"]
    restored = Game(minimal_mode=True)
    restore_run(restored, snap)
    assert draft_is_open(restored)
    restored_offers = restored.milestone_draft["offers"]
    assert len(restored_offers) == len(offers)
    assert restored_offers[0]["name"] == offers[0]["name"]
    assert restored_offers[1:] == offers[1:]

    app.continue_run()
    assert draft_is_open(app.game)
    assert app.game.milestone_draft["offers"][1:] == offers[1:]
    assert app.game.economy.pick_milestone_draft(0) is True
    assert draft_is_open(app.game) is False
    app.on_wave_cleared(5)
    app.continue_run()
    assert draft_is_open(app.game) is False


def test_bot_picks_usable_upgrade_else_tile():
    game = Game(minimal_mode=True)
    tower = Tower(3, 3, "Neural Processor")
    tower.game = game
    game.towers.append(tower)
    game.milestone_draft = {
        "wave": 5,
        "kind": "mini_boss",
        "offers": [
            {"name": "Straight", "width": 2, "height": 1},
            "wild_1",
            "switch_1",
        ],
        "pending_victory": False,
    }
    idx = bot_pick_index(game)
    assert idx in (1, 2)
    assert game.economy.can_apply_upgrade(tower, game.milestone_draft["offers"][idx])

    game.towers = []
    game.milestone_draft["offers"] = [
        {"name": "Left Turn", "width": 2, "height": 2},
        "wild_1",
        "switch_1",
    ]
    assert bot_pick_index(game) == 0

    PlayBot("idle").act(game)
    assert draft_is_open(game) is False
    assert any(isinstance(s, dict) and s.get("name") == "Left Turn" for s in game.loot_bag)


def _emp_seen(game, wave, rolls=400):
    kind = game.economy._milestone_kind(wave)
    return any("charge_2" in game.economy._roll_milestone_offers(kind, wave) for _ in range(rolls))


def test_emp_only_in_mini_boss_drafts_from_wave_15():
    game = Game(minimal_mode=True)
    random.seed(11)
    for wave in (5, 10, 20, 40, 60, 80):
        assert not _emp_seen(game, wave)
    for wave in (15, 25, 75):
        assert _emp_seen(game, wave)


def test_wave_clear_passes_wave_to_emp_gate(monkeypatch):
    game = Game(minimal_mode=True)
    monkeypatch.setattr(random, "choice", lambda pool: "charge_2" if "charge_2" in pool else pool[0])
    game.economy.grant_wave_upgrade_rewards(10)
    assert "charge_2" not in game.milestone_draft["offers"]
    game.milestone_draft = None
    game.economy.grant_wave_upgrade_rewards(15)
    assert "charge_2" in game.milestone_draft["offers"]
