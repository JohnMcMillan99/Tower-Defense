"""Ranked damage panel docked left of the board."""
import pygame

from core.game import Game
from models.tower import Tower
from ui.damage_panel import compact, damage_snapshot
from ui.events import EventHandler
from ui.renderer import Renderer


def _game(n=12):
    game = Game(minimal_mode=True)
    game.towers = []
    for i in range(n):
        t = Tower(i, 0, "Plasma Capacitor")
        t.damage_dealt_last_wave = 100 * (i + 1)
        t.kills_last_wave = i
        game.towers.append(t)
    game.last_wave_duration_frames = 80
    return game


def test_top_ten_ranked_with_share_of_all_towers():
    snap = damage_snapshot(_game(), limit=10)
    assert not snap["live"] and snap["count"] == 12 and len(snap["rows"]) == 10
    top = snap["rows"][0]
    assert top["damage"] == 1200 and snap["total"] == 7800
    assert abs(top["share"] - 1200 / 7800) < 1e-9
    assert top["dps"] == 600  # 80 frames is 2 seconds at 1x


def test_live_damage_during_a_wave():
    game = _game(2)
    game.wave_active = True
    game.wave_start_frame, game.current_frame = 100, 140
    game.towers[0].damage_dealt_this_wave = 50
    snap = damage_snapshot(game)
    assert snap["live"] and snap["rows"][0]["tower"] is game.towers[0]
    assert snap["rows"][0]["dps"] == 50 and snap["rows"][0]["share"] == 1


def test_compact_numbers():
    assert [compact(v) for v in (0, 9999, 10000, 123456, 999999, 2500000)] == ["0", "9999", "10.0k", "123k", "1.0M", "2.5M"]


def test_panel_draws_scrolls_and_hovers():
    pygame.init()
    game = _game()
    renderer = Renderer(game)
    renderer.screen = pygame.Surface((1280, 640))
    renderer.update_dimensions()
    renderer.draw(10)
    assert renderer.tower_stats_max_scroll() > 0
    rect, row = renderer._damage_row_rects(damage_snapshot(game))[0]
    tip = renderer._inspector_tooltip_lines(*rect.center)
    assert tip[0] == "Plasma Capacitor" and "1200 dmg" in tip[1]
    # Widest values still fit side by side.
    w = lambda s: renderer.font_s.size(s)[0]
    assert 30 + max(26, w("T9") + 6) + w("88.8k") + w("88.8k/s") + 44 <= rect.w
    game.towers = []
    renderer.draw(11)


def test_dock_lists_all_by_default_and_fits_its_rows():
    pygame.init()
    game = _game(30)
    r = Renderer(game)
    r.screen = pygame.Surface((1600, 900))
    r.update_dimensions()
    L, ev = r.layout, EventHandler(game, r)
    assert len(damage_snapshot(game)["rows"]) == 30
    assert L.stats_dock_rect().bottom == 900 and r.tower_stats_max_scroll() > 0
    game.tower_stats_scroll = 50
    ev._handle_left_click(*L.stats_limit_rects()[True].center, 1)
    assert len(damage_snapshot(game)["rows"]) == 10 and game.tower_stats_scroll == 0
    assert r.tower_stats_max_scroll() == 0 and r._damage_body_rect().h == 10 * r.DAMAGE_ROW_H
    r.draw(10)
    ev._handle_left_click(*L.stats_limit_rects()[False].center, 2)
    assert len(damage_snapshot(game)["rows"]) == 30
    game.towers = game.towers[:3]
    assert r._damage_body_rect().h == 3 * r.DAMAGE_ROW_H
    game.towers = []
    assert r._damage_body_rect().h == r.DAMAGE_ROW_H
    r.draw(11)
