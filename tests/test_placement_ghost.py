"""Dimmed tower under the mouse while placing."""
import pygame

from core.game import Game
from models.tower import Tower
from ui.renderer import Renderer


def _setup():
    pygame.init()
    game = Game(minimal_mode=True)
    renderer = Renderer(game)
    renderer.screen = pygame.Surface((1280, 720))
    renderer.update_dimensions()
    game.bench[0] = Tower(0, 0, "Plasma Capacitor")
    game.economy.select_for_merge(0, 1)
    cell = next((x, y) for y in range(game.height) for x in range(game.width) if game.grid[y][x] == ".")
    return game, renderer, cell


def _ghost_pixel(renderer, cell, monkeypatch):
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: renderer._tile_center(*cell))
    renderer.screen.fill((0, 0, 0))
    renderer._draw_placement_ghost()
    r = renderer._tower_rect(*cell)
    return tuple(renderer.screen.get_at((r.x + 4, r.y + 4)))[:3]


def test_ghost_is_half_opacity_on_open_cell(monkeypatch):
    game, renderer, cell = _setup()
    monkeypatch.setattr("ui.renderer.blit_glyph", lambda *a, **k: None)
    full = renderer.tower_colors["Plasma Capacitor"]
    px = _ghost_pixel(renderer, cell, monkeypatch)
    assert all(abs(p - (f + b) / 2) <= 3 for p, f, b in zip(px, full, renderer.BLACK)), (px, renderer.TILE)
    assert game.towers == [] and game.grid[cell[1]][cell[0]] == "."
    renderer.draw(10)


def test_ghost_is_red_on_path(monkeypatch):
    game, renderer, _cell = _setup()
    red, green, _blue = _ghost_pixel(renderer, tuple(game.path[0]), monkeypatch)
    assert red > green


def test_no_ghost_without_selection_or_off_board(monkeypatch):
    game, renderer, cell = _setup()
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (5, 5))
    assert renderer._placement_preview() is None
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: renderer._tile_center(*cell))
    assert renderer._placement_preview()[1:] == cell
    game.economy.cancel_merge()
    assert renderer._placement_preview() is None
