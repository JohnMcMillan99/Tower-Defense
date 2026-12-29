"""WaveClear Continue restore: expanded maps, Sort noise, and a following wave."""
from core.checkpoint import restore_run, snapshot_run
from core.game import Game
from models.drone_data import DroneData
from models.tower import Tower


def _expand_east(game):
    game.expand_grid([(game.width - 1, game.height // 2)])


def test_restore_keeps_expanded_grid_dimensions():
    game = Game(minimal_mode=True)
    _expand_east(game)
    assert game.width > 18
    snap = snapshot_run(game)
    restored = Game(minimal_mode=True)
    restore_run(restored, snap)
    assert restored.width == game.width
    assert restored.height == game.height
    assert len(restored.grid) == restored.height
    assert len(restored.grid[0]) == restored.width
    assert len(restored.enemy_grid) == restored.height
    assert len(restored.enemy_grid[0]) == restored.width


def test_restore_keeps_egrem_sort_noise():
    game = Game(minimal_mode=True)
    orch = game.sort_orchestrator
    assert orch is not None
    before = [d.enemy_type for d in orch.peek_wave(0)]
    extra = [DroneData.from_type("Assimilator", wave_num=game.round_num, noise=2)]
    orch.inject(extra, swaps=1)
    after = [(d.enemy_type, d.power, d.origin_wave) for d in orch.peek_wave(0)]
    assert after
    assert [d.enemy_type for d in orch.peek_wave(0)] != before or after[0][0] == "Assimilator"

    snap = snapshot_run(game)
    restored = Game(minimal_mode=True)
    restore_run(restored, snap)
    restored_wave = [
        (d.enemy_type, d.power, d.origin_wave)
        for d in restored.sort_orchestrator.peek_wave(0)
    ]
    assert restored_wave == after
    assert restored.sort_orchestrator.waves_emitted == orch.waves_emitted


def test_restore_keeps_converted_nanite_swarm():
    from core.latch_convert import convert_tower_to_swarm
    from core.run_setup import RunSetup
    from data.loader import DataLoader

    Tower.set_data_loader(DataLoader())
    game = Game(minimal_mode=True, run_setup=RunSetup(seed=2, directive_name="PowerSort"))
    hybrid = Tower.merge_towers(
        Tower(0, 0, "Neural Processor"),
        Tower(0, 0, "Plasma Capacitor"),
    )
    hybrid.x, hybrid.y = 3, 3
    hybrid.game = game
    hybrid.gold_invested = 7
    game.towers.append(hybrid)
    game.grid[3][3] = "C"
    swarm = convert_tower_to_swarm(game, hybrid)
    assert swarm.base_type == "Nanite Swarm"
    gold = game.gold
    noise = game.noise_injections

    snap = snapshot_run(game)
    restored = Game(minimal_mode=True, run_setup=RunSetup(seed=2, directive_name="PowerSort"))
    restore_run(restored, snap)
    restored_swarm = restored.towers[0]
    assert restored_swarm.base_type == "Nanite Swarm"
    assert restored_swarm.x == 3 and restored_swarm.y == 3
    assert restored.grid[3][3] == "N"
    assert restored_swarm.egrem_source_types == ["Neural Processor", "Plasma Capacitor"]
    assert restored_swarm.egrem_lineages == ["Neural Processor", "Plasma Capacitor"]
    assert restored_swarm.merge_generation == 1
    assert restored_swarm.egrem_spawn_interval > 0
    assert restored_swarm.gold_invested == 7
    assert restored.gold == gold
    assert restored.noise_injections == noise
    assert restored_swarm.can_be_latched() is False


def test_continue_then_start_wave_uses_restored_grid():
    game = Game(minimal_mode=True)
    _expand_east(game)
    tower = Tower(3, 3, "Neural Processor")
    tower.game = game
    game.towers.append(tower)
    snap = snapshot_run(game)

    restored = Game(minimal_mode=True)
    restore_run(restored, snap)
    restored.wave_manager.start_next_wave(frame=0, forced=True)
    assert restored.wave_active is True
    assert restored.spawn_queue
    restored.wave_manager.update_wave(40)
    for enemy in restored.enemies:
        pos = enemy.get_position()
        if pos:
            assert 0 <= pos[0] < restored.width
            assert 0 <= pos[1] < restored.height
