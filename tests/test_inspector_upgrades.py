"""Applied upgrades show in the tower inspector."""
import pygame

from core.game import Game
from models.tower import Tower
from ui.events import EventHandler
from ui.layout import UILayout
from ui.renderer import Renderer
from ui.tooltips import INSPECTOR_UPGRADE_HINT


def _setup(viewport=(1280, 720), upgrades=("charge_2", "charge_1", "wild_1"), kind="Plasma Capacitor"):
    pygame.init()
    game = Game(minimal_mode=True)
    renderer = Renderer(game)
    renderer.screen = pygame.Surface(viewport)
    renderer.update_dimensions()
    cell = next((x, y) for y in range(game.height) for x in range(game.width) if game.grid[y][x] == ".")
    tower = Tower(0, 0, kind)
    tower.upgrades = list(upgrades)
    tower._calculate_stats()
    game.bench[0] = tower
    assert game.economy.place_tower(*cell, 0)
    return game, renderer, tower


def test_inspector_lists_applied_upgrades_with_hover():
    game, renderer, tower = _setup()
    game.open_inspector("tower", tower)
    rows = renderer._tower_inspector_rows(tower)
    texts = [text for _r, text, _c, _u in rows]
    assert texts[2:6] == ["Upgrades 3/3", "+ EMP Discharge", "+ Supercap Patch", "+ Quantum Patch"]
    tip = renderer._inspector_tooltip_lines(*rows[3][0].center)
    assert tip[0] == "EMP Discharge" and "stun" in tip[1]
    assert not any("Click" in line for line in tip)
    assert INSPECTOR_UPGRADE_HINT not in [e[0] for e in renderer._tower_inspector_entries(tower)]
    renderer.draw(10)


def test_hint_only_without_upgrades():
    _game, renderer, tower = _setup(upgrades=())
    assert renderer._tower_inspector_entries(tower)[-1][0] == INSPECTOR_UPGRADE_HINT


def test_text_stops_above_action_buttons():
    for viewport in ((1280, 720), (1600, 900), (1920, 1080)):
        game, renderer, tower = _setup(viewport)
        game.open_inspector("tower", tower)
        L = renderer.layout
        assert L.inspector_tower_text_rect(tower).bottom <= L.inspector_target_rects()[0].y
        router = Tower(0, 0, "Signal Router")
        assert L.inspector_tower_text_rect(router).bottom <= L.inspector_direction_rects()[0].y
        assert renderer.tower_inspector_max_scroll() == 0


def test_short_window_inspector_covers_guide_until_closed():
    game = Game(minimal_mode=False)
    L = UILayout(game, viewport=(1280, 720))
    assert not L.inspector_covers_guide()
    game.open_inspector("tower", Tower(0, 0))
    assert L.inspector_covers_guide()
    assert L.inspector_content_rect().h >= L.INSPECTOR_MIN_CONTENT_H
    assert L.inspector_rect().y >= L.speed_button_rects(show_spl=True)[0].bottom
    game.close_inspector()
    assert L.inspector_rect().y >= L.round_guide_rect().y + L.GUIDE_H
    tall = UILayout(game, viewport=(1920, 1080))
    game.open_inspector("stats")
    assert not tall.inspector_covers_guide()


def test_applying_upgrade_opens_inspector():
    game, renderer, tower = _setup(upgrades=())
    game.loot_bag[1] = "charge_1"
    assert game.economy.select_loot(1)
    sx, sy = renderer.world_to_screen(tower.x, tower.y)
    EventHandler(game, renderer)._handle_grid_click(sx + 2, sy + 2, 1)
    assert tower.upgrades == ["charge_1"]
    assert game.inspector_mode == "tower" and game.inspector_tower is tower
