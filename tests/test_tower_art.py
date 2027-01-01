"""Tier numbers, hybrid parent colors, and damage row selection."""
import pygame
import pytest

from core.game import Game
from models.tower import Tower
from ui.damage_panel import damage_snapshot
from ui.events import EventHandler
from ui.renderer import Renderer
from ui.tower_art import BORDER_COLORS, HIGHLIGHT, draw_tower_art, hybrid_parents


def _setup():
    pygame.init()
    game = Game(minimal_mode=True)
    renderer = Renderer(game)
    renderer.screen = pygame.Surface((1280, 720))
    renderer.update_dimensions()
    return game, renderer


def _art(renderer, t, size=40):
    surf = pygame.Surface((size + 10, size + 10))
    draw_tower_art(surf, t, (0, 0, size, size), renderer.tower_colors, overhang=5)
    return surf


def _colors(surf):
    return {tuple(surf.get_at((x, y)))[:3] for x in range(surf.get_width()) for y in range(surf.get_height())}


def test_pure_keeps_white_frame_and_type_color():
    _g, r = _setup()
    t = Tower.merge_towers(Tower(0, 0, "Plasma Capacitor"), Tower(0, 0, "Plasma Capacitor"))
    art = _art(r, t)
    assert tuple(art.get_at((1, 1)))[:3] == BORDER_COLORS["pure"]
    assert tuple(r.tower_colors["Plasma Capacitor"]) in _colors(art)


def test_hybrids_show_both_parents_inside_brown():
    g, r = _setup()
    trees = g.data_loader.get_hybrid_trees()
    assert len(trees) == 5
    for tree in trees:
        a, b = tree["parents"]
        t = Tower.merge_towers(Tower(0, 0, a), Tower(0, 0, b))
        t2 = Tower.merge_towers(t, Tower.merge_towers(Tower(0, 0, b), Tower(0, 0, a)))
        for h in (t, t2):
            assert set(hybrid_parents(h)) == {a, b}
        art = _art(r, t)
        assert tuple(art.get_at((1, 1)))[:3] == BORDER_COLORS["hybrid"]
        seen = _colors(art)
        assert tuple(r.tower_colors[a]) in seen and tuple(r.tower_colors[b]) in seen


def test_tier_number_changes_through_t12():
    _g, r = _setup()
    t = Tower.merge_towers(Tower(0, 0), Tower(0, 0))
    shots = set()
    for tier in range(1, 13):
        t.merge_generation = tier
        shots.add(pygame.image.tostring(_art(r, t, 23), "RGB"))
    assert len(shots) == 12


def test_ghost_draws_merged_tower(monkeypatch):
    g, r = _setup()
    g.bench[0] = Tower.merge_towers(Tower(0, 0), Tower(0, 0, "Plasma Capacitor"))
    g.economy.select_for_merge(0, 1)
    cell = next((x, y) for y in range(g.height) for x in range(g.width) if g.grid[y][x] == ".")
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: r._tile_center(*cell))
    r.screen.fill((0, 0, 0))
    r._draw_placement_ghost()
    body = r._tower_rect(*cell, g.bench[0])
    assert tuple(r.screen.get_at((body.right, body.bottom)))[:3] != (0, 0, 0)


@pytest.fixture
def panel():
    g, r = _setup()
    g.towers = [Tower(3, 3), Tower(8, 6, "Plasma Capacitor")]
    g.towers[0].damage_dealt_last_wave, g.towers[1].damage_dealt_last_wave = 200, 100
    g.last_wave_duration_frames = 40
    g.open_inspector("stats")
    return g, r, EventHandler(g, r)


def test_row_click_highlights_tower_and_survives_reranking(panel):
    g, r, handler = panel
    first, second = g.towers
    rows = r._damage_row_rects(damage_snapshot(g))
    handler._handle_left_click(*rows[1][0].center, 1)
    assert g.inspector_mode == "stats" and r.stats_highlight() is second
    second.damage_dealt_last_wave = 500
    assert r._damage_row_rects(damage_snapshot(g))[0][1]["tower"] is second
    assert r.stats_highlight() is second
    r.screen.fill((0, 0, 0))
    r._draw_stats_highlight()
    x, y = r.world_to_screen(second.x, second.y)
    area = r.screen.subsurface((x - 12, y - 12, r.TILE + 24, r.TILE + 24))
    assert HIGHLIGHT in _colors(area)
    handler._handle_left_click(*rows[1][0].center, 2)
    assert r.stats_highlight() is first
    handler._handle_left_click(*rows[1][0].center, 3)
    assert r.stats_highlight() is None


def test_highlight_clears_when_tower_or_tab_goes(panel):
    g, r, _h = panel
    g.stats_selected_tower = g.towers[0]
    g.towers.pop(0)
    assert r.stats_highlight() is None
    g.stats_selected_tower = g.towers[0]
    g.close_inspector()
    g.open_inspector("stats")
    assert r.stats_highlight() is None
