"""Play speed scales the whole game together."""
import pygame
import pytest

from config import LATCH_CONFIG, RUN_FLOW_CONFIG, SNIPER_CONFIG
from core.app import App
from core.run_setup import RunSetup
from core.sim_clock import SPEED_CHOICES, SimClock, tick_app
from models.assimilator import Assimilator
from models.enemy import Enemy
from models.tower import Tower
from ui.renderer import Renderer

DISPLAY_FRAMES = 360  # 120, 240, 360 sim frames


def _app(speed):
    app = App(headless=True, minimal_mode=True)
    app.select_slot(0)
    app.new_run(RunSetup(seed=2, directive_name="PowerSort"))
    app.game.sim_speed = speed
    app.game.towers = []
    app.game.enemies = []
    app.game.spawn_queue = []
    app.game.wave_active = True
    return app, app.game, SimClock()


def _run(app, clock, frames=DISPLAY_FRAMES):
    for _ in range(frames):
        tick_app(app, clock)


def _long_path(game):
    a, b = tuple(game.path[0]), tuple(game.path[1])
    return [a, b] * 400


def _tank(game, path=None):
    e = Enemy(path or _long_path(game), "Drone", 1)
    e.health = e.max_health = 10**9
    e.speed_mult = 1.0
    return e


def _tower(game, kind="Quantum Field Gen"):
    x, y = game.path[0]
    t = Tower(x, y, kind)
    t.game = game
    t.fire_rate = 9
    game.towers.append(t)
    return t


def _assert_scales(measure):
    values = [measure(s) for s in SPEED_CHOICES]
    assert values[0] > 0
    for speed, value in zip(SPEED_CHOICES, values):
        assert value == pytest.approx(values[0] * speed / 0.5, rel=0.05)


def _move_and_shoot(speed):
    app, game, clock = _app(speed)
    enemy = _tank(game)
    game.enemies = [enemy]
    tower = _tower(game)
    shots = []
    original = tower._commit_shot
    tower._commit_shot = lambda: (shots.append(1), original())
    _run(app, clock)
    return enemy.position_index, len(shots)


def test_movement_and_shots_scale_by_the_same_factor(monkeypatch):
    monkeypatch.setitem(SNIPER_CONFIG, "cooldown_frames", 10)
    results = {s: _move_and_shoot(s) for s in SPEED_CHOICES}
    moved, shots = results[0.5]
    assert moved > 0 and shots > 0
    for speed, (m, s) in results.items():
        factor = speed / 0.5
        assert m == moved * factor
        assert s == shots * factor


def test_spawns_scale():
    def measure(speed):
        app, game, clock = _app(speed)
        game.spawn_timer = 0
        game.spawn_interval = 30
        game.spawn_queue = [_tank(game) for _ in range(50)]
        _run(app, clock)
        return len(game.enemies)
    _assert_scales(measure)


def test_heat_cooldown_slow_and_stun_scale():
    def measure(speed):
        app, game, clock = _app(speed)
        cooled, waiting = _tower(game), _tower(game)
        cooled.heat, cooled.cooldown, waiting.cooldown = 1000.0, 1000, 1000
        slowed, stunned = _tank(game), _tank(game)
        slowed.apply_debuff("slow", 30, 1000)
        stunned.apply_debuff("stun", 1, 1000)
        game.enemies = [slowed, stunned]
        _run(app, clock)
        return (1000 - cooled.heat, 1000 - waiting.cooldown,
                1000 - slowed.debuffs["slow"]["frames_left"],
                1000 - stunned.debuffs["stun"]["frames_left"])
    results = {s: measure(s) for s in SPEED_CHOICES}
    for i in range(4):
        _assert_scales(lambda s: results[s][i])


def test_latch_soak_scales(monkeypatch):
    monkeypatch.setitem(LATCH_CONFIG, "conversion_frames", 2000)

    def measure(speed):
        app, game, clock = _app(speed)
        tower = _tower(game, "Neural Processor")
        assim = Assimilator(game.path, wave_num=9)
        assim.set_game_reference(game)
        game.enemies = [assim]
        assert assim.latch_to(tower.x, tower.y, "tower", game.board.wall_manager)
        _run(app, clock)
        return assim.assimilate_progress
    _assert_scales(measure)


def test_auto_wave_gap_scales(monkeypatch):
    monkeypatch.setitem(RUN_FLOW_CONFIG, "clear_beat_seconds", 2)

    def measure(speed):
        app, game, clock = _app(speed)
        game.auto_mode = True
        game.wave_active = False
        game.clear_beat_until = 120
        waited = 0
        while not game.wave_active:
            tick_app(app, clock)
            waited += 1
        return 1 / waited
    _assert_scales(measure)


def test_effects_follow_the_sim_clock():
    pygame.init()

    def measure(speed):
        app, game, clock = _app(speed)
        renderer = Renderer(game)
        renderer._advance_fx(0)
        renderer.swarm_fx.add_damage_number((0, 0), 5)
        number = renderer.swarm_fx.damage_numbers[0]
        number.lifetime = number.max_lifetime = 1000
        for _ in range(60):
            renderer._advance_fx(tick_app(app, clock))
        return 1000 - number.lifetime
    _assert_scales(measure)


def test_pause_holds_the_clock():
    app, _game, clock = _app(1.5)
    app.toggle_pause()
    _run(app, clock, 10)
    assert clock.frame == 0
