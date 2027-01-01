"""Side radius toggle and play speed. Defaults stay off and 1x."""
import pygame

from core.game import Game
from core.sim_clock import CURRENT_PLAY_SPEED, DEFAULT_SIM_SPEED, SimClock
from models.tower import Tower
from ui.events import EventHandler
from ui.layout import UILayout
from ui.renderer import Renderer


def test_radius_and_speed_defaults():
    game = Game(minimal_mode=True)
    assert game.show_tower_radius is False
    assert game.sim_speed == DEFAULT_SIM_SPEED == 1.0
    assert CURRENT_PLAY_SPEED == 1.5


def test_side_controls_stay_on_the_panel():
    pygame.init()
    game = Game(minimal_mode=True)
    layout = UILayout(game, viewport=(1280, 720))
    rail = layout.core_rail_rect()
    radius = layout.radius_toggle_rect()
    speeds = layout.speed_button_rects()
    assert radius.x >= layout.GRID_W
    assert rail.contains(radius)
    assert len(speeds) == 3
    for rect in speeds:
        assert rect.x >= layout.GRID_W
        assert rail.contains(rect)
    guide = layout.round_guide_rect()
    assert guide.y >= speeds[0].bottom
    assert layout.inspector_rect().h >= 80


def test_radius_toggle_and_speed_clicks():
    pygame.init()
    game = Game(minimal_mode=True)
    renderer = Renderer(game)
    handler = EventHandler(game, renderer)
    radius = renderer.layout.radius_toggle_rect()
    handler._handle_right_panel_click(radius.centerx, radius.centery, 1)
    assert game.show_tower_radius is True
    handler._handle_right_panel_click(radius.centerx, radius.centery, 1)
    assert game.show_tower_radius is False
    speeds = renderer.layout.speed_button_rects()
    handler._handle_right_panel_click(speeds[0].centerx, speeds[0].centery, 1)
    assert game.sim_speed == 0.5
    handler._handle_right_panel_click(speeds[2].centerx, speeds[2].centery, 1)
    assert game.sim_speed == 1.5
    handler._handle_right_panel_click(speeds[1].centerx, speeds[1].centery, 1)
    assert game.sim_speed == 1.0


def test_sim_clock_scales_against_previous_live_speed():
    clock = SimClock()
    assert sum(clock.advance(1.5) for _ in range(3)) == 3
    clock = SimClock()
    assert sum(clock.advance(1.0) for _ in range(3)) == 2
    clock = SimClock()
    assert sum(clock.advance(0.5) for _ in range(3)) == 1
    assert clock.frame == 1


def test_selected_tower_keeps_its_radius_when_toggle_is_off():
    pygame.init()
    game = Game(minimal_mode=True)
    renderer = Renderer(game)
    quantum = Tower(2, 2, "Quantum Field Gen")
    router = Tower(4, 4, "Signal Router")
    game.towers = [quantum, router]
    game.show_tower_radius = False
    game.open_inspector("tower", quantum)
    assert renderer._radius_highlights_on() is False
    assert game.inspector_tower is quantum
    game.close_inspector()
    assert game.inspector_mode is None


def test_speed_controls_fit_with_xp_bar():
    pygame.init()
    for viewport in ((1280, 720), (1600, 900), (1920, 1080)):
        game = Game(minimal_mode=False)
        renderer = Renderer(game)
        renderer.screen = pygame.Surface(viewport)
        renderer.update_dimensions()
        handler = EventHandler(game, renderer)
        L = renderer.layout
        assert L.show_spl(game)
        rail = L.core_rail_rect()
        controls = list(L.panel_control_rects(show_spl=True))
        radius = L.radius_toggle_rect(show_spl=True)
        speeds = L.speed_button_rects(show_spl=True)
        for rect in controls + [radius] + speeds:
            assert rail.contains(rect) and rect.h >= 22
        rects = controls + [radius] + speeds + [L.stats_toggle_rect()] + list(L.hud_toggle_rects().values())
        for i, a in enumerate(rects):
            assert rail.contains(a) and a.collidelist(rects[i + 1:]) < 0
        assert L.round_guide_rect().y >= rail.bottom
        for mode in (None, "stats"):
            if mode:
                game.open_inspector(mode)
                assert not L.inspector_rect().colliderect(rail)
            for rect, speed in zip(speeds, (0.5, 1.0, 1.5)):
                handler._handle_left_click(rect.centerx, rect.centery, 1)
                assert game.sim_speed == speed
        renderer.draw(10)
