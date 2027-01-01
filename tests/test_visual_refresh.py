"""Visual refresh: reward cards, sidebar, board, clutter limits, and enemy art."""
import pygame
import pytest

from config import ADAPTATION_CONFIG, HUD_CONFIG
from core.game import Game
from data.tiles import TILE_TYPES
from data.upgrades import UPGRADE_DEFS
from models.enemy import Enemy
from models.tower import Tower
from ui import board_art, enemy_art, enemy_view, reward_card, sidebar
from ui.events import EventHandler
from ui.renderer import Renderer
from ui.swarm_fx import SwarmFXManager


@pytest.fixture
def board():
    pygame.init()
    game = Game(minimal_mode=False)
    return game, Renderer(game)


def _resize(r, size):
    r.screen = pygame.Surface(size)
    r.update_dimensions()


def test_every_reward_draws_on_loot_and_draft_cards(board):
    game, r = board
    game.towers = [Tower(0, 0, "Neural Processor")]
    game.draft_traits = True
    items = list(TILE_TYPES) + list(UPGRADE_DEFS)
    for size in ((1280, 720), (1920, 1080)):
        _resize(r, size)
        for i in range(0, len(items), 3):
            chunk = items[i:i + 3]
            game.loot_bag = (chunk + [None] * 4)[:4]
            game.milestone_draft = {"wave": 5, "kind": "boss", "offers": chunk}
            r.draw(1)
    assert set(reward_card._ICONS) == set(UPGRADE_DEFS)


def test_draft_card_lists_fitting_towers_and_click_picks(board):
    game, r = board
    t = Tower(0, 0, "Neural Processor")
    game.towers = [t]
    assert reward_card.fitting_towers(game, "switch_1") == [t]
    assert reward_card.fitting_towers(game, "scan_1") == []
    assert "4 tiles" in reward_card.effect_text(TILE_TYPES[5])
    game.milestone_draft = {"wave": 5, "kind": "mini_boss", "offers": ["scan_1", "switch_1"]}
    EventHandler(game, r)._handle_left_click(*r.layout.draft_card_rect(1).center, 1)
    assert "switch_1" in game.loot_bag


def test_wave_mix_respects_fog():
    comp = {"Drone": 3, "Scout": 1}
    assert sidebar.wave_mix({"composition": comp, "show_types": False, "show_percents": True}) == []
    assert sidebar.wave_mix({"composition": comp, "show_types": True}) == [("Drone", None), ("Scout", None)]
    assert sidebar.wave_mix({"composition": comp, "show_types": True, "show_percents": True}) == [("Drone", 75), ("Scout", 25)]
    tip = " ".join(sidebar.guide_tooltip({"waves": [{"wave": 3, "count": 4, "composition": comp, "show_types": False}]}))
    assert "Drone" not in tip and "???" in tip


def test_tell_parses_into_rows():
    groups = sidebar.parse_tell("Assimilators: tuned plasma -32% · other lines +50% · Others: neural -20% · +5% spd")
    assert groups == [("Assimilators", [("Plasma", "plasma", -32, False), ("Other lines", None, 50, False)]),
                      ("Other enemies", [("Neural", "neural", -20, False), ("Enemy speed", None, 5, True)])]
    assert sidebar.parse_tell("Pure lines latch-safe") is None


@pytest.mark.parametrize("mode", ["assimilator", "swarm"])
def test_guide_keeps_waves_and_fits_every_size(board, monkeypatch, mode):
    game, r = board
    monkeypatch.setitem(ADAPTATION_CONFIG, "mode", mode)
    kinds = ["Neural Processor", "Plasma Capacitor", "Thermal Regulator", "Signal Router", "Quantum Field Gen"]
    game.towers = [Tower(i, 0, k) for i, k in enumerate(kinds * 2)] + [Tower.merge_towers(Tower(0, 0, kinds[0]), Tower(0, 0, kinds[1]))]
    game.round_num = 12
    seen = []
    real = sidebar._lead_wave
    monkeypatch.setattr(sidebar, "_lead_wave", lambda *a: seen.append(a[1]) or real(*a))
    for size in ((960, 640), (1280, 720), (1600, 900), (1920, 1080)):
        _resize(r, size)
        for intel in (0, 30, 60, 100):
            game.intel = intel
            for opened in (False, True):
                game.open_inspector("enemy") if opened else game.close_inspector()
                seen.clear()
                r._draw_right_panel()
                if r.layout.inspector_covers_guide():
                    continue
                assert seen and r.layout.round_guide_rect().contains(r._guide_rect)


def test_sidebar_controls_still_work(board, monkeypatch):
    game, r = board
    h, L = EventHandler(game, r), r.layout
    monkeypatch.setitem(HUD_CONFIG, "enemy_names", True)
    h._handle_left_click(*L.hud_toggle_rects()["names"].center, 1)
    assert HUD_CONFIG["enemy_names"] is False
    h._handle_left_click(*L.stats_toggle_rect().center, 1)
    assert not game.tower_stats_open and L.dock_w == 0 and game.inspector_mode is None
    h._handle_left_click(*L.stats_toggle_rect().center, 1)
    assert game.tower_stats_open and L.dock_w > 0
    _menu, nxt, auto = L.panel_control_rects(show_spl=True)
    before = game.auto_mode
    h._handle_left_click(*auto.center, 1)
    assert game.auto_mode is not before
    h._handle_left_click(*nxt.center, 1)
    assert game.wave_active
    r.draw(2)


def test_endpoint_labels_avoid_towers():
    path = [(2, 2), (3, 2), (4, 2)]
    labels = board_art.endpoint_labels(path, [(2, 3)], 40, 8, 8)
    assert [l[0] for l in labels] == ["IN", "CORE"]
    assert labels[0][2].centery < 2 * 40


def test_damage_numbers_merge_and_cap():
    fx = SwarmFXManager()
    fx.add_damage_number((100, 100), 5, merge_radius=60)
    fx.add_damage_number((120, 100), 7, merge_radius=60)
    assert [n.value for n in fx.damage_numbers] == [12]
    fx.add_damage_number((100, 100), 500, big=True)
    for i in range(40):
        fx.add_damage_number((i * 200, 900), 1, merge_radius=60)
    assert len(fx.damage_numbers) == fx.MAX_NUMBERS
    assert any(n.size == 24 for n in fx.damage_numbers)


def test_names_thin_out_per_group():
    img = pygame.Surface((40, 12))
    cands = [("Drone", (100 + i * 40, 100), img, False) for i in range(3)] + [("Scout", (400, 100), img, False)]
    assert len(enemy_view.pick_labels(cands, [], 40, pygame.Rect(0, 0, 800, 600))) == 2


def test_enemy_art_is_green_and_turns():
    for name in Enemy.TYPES:
        assert enemy_art.has_art(name)
        red, green, blue = enemy_art.accent(name)
        assert green > red and green > blue
        assert enemy_art.sprite(name, 30, (1, 0)).get_size() == (30, 30)
    e = Enemy([(0, 0), (1, 0), (1, 1)])
    assert enemy_art.facing_of(e) == (1, 0)
    e.position_index = 2
    assert enemy_art.facing_of(e) == (0, 1)
