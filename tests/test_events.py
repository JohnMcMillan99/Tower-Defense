"""Click and key paths: merge confirm, no click-to-sell, remapped verbs."""
import pygame

from core.app import App
from core.game import Game
from models.tower import Tower
from ui.events import EventHandler
from ui.layout import UILayout


pygame.init()


class _FakeRenderer:
    def __init__(self, game):
        self.layout = UILayout(game)
        self.font_merge = pygame.font.Font(None, 20)
        self.camera_x = 0
        self.camera_y = 0
        self.zoom_level = 1.0
        self.dragging = False
        self.WIDTH = self.layout.WIDTH
        self.HEIGHT = self.layout.HEIGHT
        self.TILE = self.layout.TILE

    def screen_to_world(self, mx, my):
        return ((mx - self.layout.board_x) / self.TILE, (my - self.layout.grid_y) / self.TILE)

    def update_dimensions(self):
        pass


def _game_with_two_neurals(gold=100):
    game = Game(minimal_mode=True)
    game.gold = gold
    game.bench[0] = Tower(0, 0, "Neural Processor")
    game.bench[0].game = game
    game.bench[1] = Tower(0, 0, "Neural Processor")
    game.bench[1].game = game
    return game


def _handler(game, app=None):
    renderer = _FakeRenderer(game)
    return EventHandler(game, renderer, app=app), renderer


def _empty_cell(game):
    for y in range(game.height):
        for x in range(game.width):
            if game.grid[y][x] == ".":
                return x, y
    raise AssertionError("no empty cell")


def test_click_path_confirms_same_tier_merge():
    game = _game_with_two_neurals()
    handler, renderer = _handler(game)
    L = renderer.layout
    c0 = L.bench_card_rect(0).center
    c1 = L.bench_card_rect(1).center
    handler._handle_bench_click(c0[0], c0[1], 1)
    handler._handle_bench_click(c1[0], c1[1], 1)
    assert game.merge_preview is not None
    mrect = L.merge_action_rect(0, 1, "Merge", renderer.font_merge)
    handler._handle_bench_click(mrect.centerx, mrect.centery, 2)
    types = [t.base_type if t else None for t in game.bench[:3]]
    assert "Neural Processor" in types
    assert any(t and t.merge_generation == 1 for t in game.bench if t)
    assert game.merge_preview is None


def test_confirm_key_merges():
    game = _game_with_two_neurals()
    handler, _renderer = _handler(game)
    game.economy.select_for_merge(0, 1)
    game.economy.select_for_merge(1, 1)
    assert game.merge_preview is not None
    handler.process_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_RETURN}), 2)
    assert game.merge_preview is None
    assert any(t and t.merge_generation == 1 for t in game.bench if t)


def test_right_click_does_not_sell_bench():
    game = _game_with_two_neurals()
    gold = game.gold
    handler, renderer = _handler(game)
    L = renderer.layout
    pos = L.bench_card_rect(0).center
    handler.process_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 3}), 1)
    handler.process_event(pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": pos, "button": 3}), 1)
    assert game.bench[0] is not None
    assert game.gold == gold


def test_right_click_does_not_sell_grid_tower():
    game = _game_with_two_neurals()
    gx, gy = _empty_cell(game)
    assert game.economy.place_tower(gx, gy, 0)
    gold = game.gold
    handler, renderer = _handler(game)
    mx = int(renderer.layout.board_x + gx * renderer.TILE + 4)
    my = int(renderer.layout.grid_y + gy * renderer.TILE + 4)
    handler.process_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": (mx, my), "button": 3}), 1)
    handler.process_event(pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": (mx, my), "button": 3}), 1)
    assert any(t.x == gx and t.y == gy for t in game.towers)
    assert game.gold == gold


def test_inspector_sell_still_works():
    game = _game_with_two_neurals()
    gx, gy = _empty_cell(game)
    assert game.economy.place_tower(gx, gy, 0)
    tower = game.towers[0]
    game.open_inspector("tower", tower)
    handler, renderer = _handler(game)
    sell_r, _close = renderer.layout.inspector_sell_close_rects()
    handler._handle_inspector_click(sell_r.centerx, sell_r.centery)
    assert all(not (t.x == gx and t.y == gy) for t in game.towers)


def test_broke_merge_toasts():
    game = _game_with_two_neurals(gold=5)
    game.bench[0].merge_generation = 1
    game.bench[1].merge_generation = 1
    game.bench[0]._calculate_stats()
    game.bench[1]._calculate_stats()
    game.economy.select_for_merge(0, 1)
    game.economy.select_for_merge(1, 1)
    assert game.merge_preview is not None
    assert game.economy.confirm_merge() is False
    assert "Need $" in game.reward_toast_text
    assert game.merge_preview is not None


def test_remapped_next_wave_key():
    app = App(headless=True, minimal_mode=True)
    app.select_slot(0)
    app.new_run()
    app.bindings.rebind("next_wave", "k")
    handler, _renderer = _handler(app.game, app=app)
    wave = app.game.round_num
    handler.process_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_k}), 3)
    assert app.game.round_num >= wave
    assert app.game.wave_active is True


def test_mouse_wheel_does_not_zoom():
    game = _game_with_two_neurals()
    handler, renderer = _handler(game)
    renderer.zoom_level = 1.0
    renderer.camera_x = 0
    renderer.camera_y = 0
    handler.process_event(pygame.event.Event(pygame.MOUSEWHEEL, {"y": 3}), 1)
    assert renderer.zoom_level == 1.0
    assert renderer.camera_x == 0
    assert renderer.camera_y == 0


def test_play_button_opens_pause():
    app = App(headless=True, minimal_mode=True)
    app.select_slot(0)
    app.new_run()
    handler, renderer = _handler(app.game, app=app)
    play, _next_wave, _auto = renderer.layout.panel_control_rects(show_spl=False)
    handler._handle_right_panel_click(play.centerx, play.centery, 1)
    assert app.pause_open is True
