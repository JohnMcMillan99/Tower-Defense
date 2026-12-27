"""Latch readability snapshots. Soak math stays in Assimilator."""
from core.game import Game
from core.latch_view import (
    assimilator_latch_state,
    enemy_latch_lines,
    soak_label,
    tower_latch_lines,
    tower_latch_state,
)
from core.run_setup import RunSetup
from data.loader import DataLoader
from models.assimilator import Assimilator
from models.tower import Tower


def _hybrid(game):
    Tower.set_data_loader(DataLoader())
    hybrid = Tower.merge_towers(
        Tower(0, 0, "Neural Processor"),
        Tower(0, 0, "Plasma Capacitor"),
    )
    hybrid.x, hybrid.y = 2, 2
    hybrid.game = game
    game.towers.append(hybrid)
    return hybrid


def test_idle_tower_has_no_latch_lines():
    game = Game(minimal_mode=True, run_setup=RunSetup(seed=2, directive_name="PowerSort"))
    tower = Tower(2, 2, "Neural Processor")
    tower.game = game
    game.towers.append(tower)
    state = tower_latch_state(game, tower)
    assert state["soaking"] is False
    assert state["silenced"] is False
    assert tower_latch_lines(state) == []


def test_latched_stack_reports_progress_and_count():
    game = Game(minimal_mode=True, run_setup=RunSetup(seed=2, directive_name="PowerSort"))
    hybrid = _hybrid(game)
    first = Assimilator(game.path, wave_num=9)
    second = Assimilator(game.path, wave_num=9)
    game.enemies = [first, second]
    for assim in (first, second):
        assim.set_game_reference(game)
        assim.alive = True
        assert assim.latch_to(hybrid.x, hybrid.y, "tower", game.board.wall_manager)
        assim.assimilate_progress = 0.42

    state = tower_latch_state(game, hybrid)
    assert state["soaking"] is True
    assert state["stack"] == 2
    assert abs(state["progress"] - 0.42) < 0.001
    assert tower_latch_lines(state) == ["Suppressed · soak 42% · stack 2"]
    assert soak_label(0.42, 2) == "Soak 42% x2"

    enemy = assimilator_latch_state(first, game)
    assert enemy["latched"] is True
    assert enemy_latch_lines(enemy) == ["Latched at 2,2", "Soak 42% · stack 2"]


def test_silence_line_after_soak():
    game = Game(minimal_mode=True, run_setup=RunSetup(seed=2, directive_name="PowerSort"))
    hybrid = _hybrid(game)
    hybrid.silence_frames = 90
    state = tower_latch_state(game, hybrid)
    assert state["silenced"] is True
    assert tower_latch_lines(state) == ["Silenced 90 frames"]
