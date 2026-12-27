"""Latch conversion: suppress during soak, then replace with a Nanite Swarm."""
from config import LATCH_CONFIG
from core.game import Game
from core.latch_convert import convert_tower_to_swarm, tower_is_soaking
from core.run_setup import RunSetup
from data.loader import DataLoader
from models.assimilator import Assimilator
from models.tower import Tower


def _game_with_hybrid():
    game = Game(minimal_mode=True, run_setup=RunSetup(seed=2, directive_name="PowerSort"))
    Tower.set_data_loader(DataLoader())
    hybrid = Tower.merge_towers(
        Tower(0, 0, "Neural Processor"),
        Tower(0, 0, "Plasma Capacitor"),
    )
    hybrid.x, hybrid.y = 2, 2
    hybrid.game = game
    hybrid.dmg = 99
    game.towers.append(hybrid)
    return game, hybrid


def test_soaking_tower_does_not_fire(monkeypatch):
    monkeypatch.setitem(LATCH_CONFIG, "conversion_frames", 360)
    game, hybrid = _game_with_hybrid()
    assim = Assimilator(game.path, wave_num=9)
    assim.set_game_reference(game)
    game.enemies = [assim]
    assert assim.latch_to(2, 2, "tower", game.board.wall_manager)
    assert tower_is_soaking(game, hybrid) is True
    assert hybrid.update(game.enemies, 1, game) is None


def test_conversion_replaces_tower_and_unlatches(monkeypatch):
    monkeypatch.setitem(LATCH_CONFIG, "conversion_frames", 10)
    game, hybrid = _game_with_hybrid()
    assim = Assimilator(game.path, wave_num=9)
    assim.set_game_reference(game)
    game.enemies = [assim]
    game.open_inspector("tower", hybrid)
    assert assim.latch_to(2, 2, "tower", game.board.wall_manager)
    for _ in range(20):
        assim.update_latch(game.board.wall_manager)
        if not assim.is_latched:
            break
    assert assim.is_latched is False
    assert game.towers[0].base_type == "Nanite Swarm"
    assert game.inspector_tower is game.towers[0]
    assert game.towers[0].can_be_latched() is False


def test_kill_mid_soak_leaves_tower_in_place():
    game, hybrid = _game_with_hybrid()
    assim = Assimilator(game.path, wave_num=9)
    assim.set_game_reference(game)
    game.enemies = [assim]
    assim.latch_to(2, 2, "tower", game.board.wall_manager)
    assim.assimilate_progress = 0.4
    assim.take_damage(assim.max_health + 1)
    assert assim.is_latched is False
    assert game.towers[0] is hybrid
    assert tower_is_soaking(game, hybrid) is False


def test_convert_helper_keeps_tile():
    game, hybrid = _game_with_hybrid()
    swarm = convert_tower_to_swarm(game, hybrid)
    assert swarm.base_type == "Nanite Swarm"
    assert game.grid[2][2] == "N"
