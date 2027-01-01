"""Centered board and the restyled menus."""
import random

import pygame
import pytest

from core.game import Game
from core.sort_directives import list_directives
from models.tower import Tower
from ui import menus
from ui.events import EventHandler
from ui.renderer import Renderer

SIZES = ((1280, 720), (1600, 900), (1920, 1080))


def _renderer(size):
    pygame.init()
    game = Game(minimal_mode=False)
    r = Renderer(game)
    r.screen = pygame.Surface(size)
    r.update_dimensions()
    return game, r


def _assert_centered(game, r):
    L = r.layout
    left, right = L.board_x, L.GRID_W - (L.board_x + game.width * L.TILE)
    top, bottom = L.board_y - L.grid_y, L.HEIGHT - (L.board_y + game.height * L.TILE)
    assert min(left, right, top, bottom) >= 0
    assert abs(left - right) <= 1 and abs(top - bottom) <= 1


@pytest.mark.parametrize("size", SIZES)
def test_board_is_centered_before_and_after_expansion(size):
    game, r = _renderer(size)
    _assert_centered(game, r)
    game.expand_grid([(game.width, 0)])
    r.update_dimensions()
    _assert_centered(game, r)


def test_clicks_follow_the_centered_board():
    game, r = _renderer((1280, 720))
    assert r.layout.board_x > 0
    game.bench[0] = Tower(0, 0, "Neural Processor")
    game.selected_tower = 0
    ev = EventHandler(game, r)
    x, y = r.world_to_screen(0, 0)
    ev._handle_grid_click(x - 3, y + 3, 1)
    assert not game.towers
    ev._handle_grid_click(x + 3, y + 3, 1)
    assert [(t.x, t.y) for t in game.towers] == [(0, 0)]


@pytest.mark.parametrize("size", SIZES)
def test_menu_controls_fit_without_overlap(size):
    screen = pygame.Rect((0, 0), size)
    offer, coll, sett = menus.offer_layout(size, 5), menus.collective_layout(size), menus.settings_layout(size)
    pause = menus.pause_layout(size)
    groups = [
        (screen, menus.slot_rects(size) + list(menus.footer_rects(size).values())),
        (screen, list(menus.run_select_rects(size).values()) + [menus.footer_rects(size)["devtools"]]),
        (offer["panel"], offer["cards"] + list(offer["actions"].values())),
        (coll["panel"], coll["cards"] + [coll["close"], coll["status"]]),
        (pause["panel"], [pause[k] for k in ("resume", "settings", "forfeit")]),
        (sett["panel"], [sett["fullscreen"], sett["status"]] + [r for _k, r in sett["sizes"] + sett["rows"]]
         + list(sett["actions"].values())),
    ]
    for outer, rects in groups:
        assert screen.contains(outer)
        for i, rect in enumerate(rects):
            assert outer.contains(rect) and rect.collidelist(rects[i + 1:]) == -1


def test_directive_curves_exist_and_leave_random_alone():
    menus._CURVES.clear()
    state = random.getstate()
    for name in list_directives():
        assert any(menus.pressure_curve(name))
    assert random.getstate() == state


@pytest.mark.parametrize("reason", ("defeat", "victory", "forfeit"))
def test_game_over_draws(reason):
    game, r = _renderer((1280, 720))
    game.game_over, game.run_over_reason, game.final_wave, game.final_gold = True, reason, 9, 30
    r.draw(5)
