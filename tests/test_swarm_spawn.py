"""Nanite Swarm per-wave spawn budget by stored tier."""
from config import ECONOMY_CONFIG, WAVE_CONFIG
from core.game import Game
from core.latch_convert import convert_tower_to_swarm
from core.swarm_spawn import inspector_lines, pick_enemy_type, swarm_budget
from data.loader import DataLoader
from models.tower import Tower


def _game():
    Tower.set_data_loader(DataLoader())
    g = Game(minimal_mode=True)
    g.lives = 10 ** 6
    return g


def _place_swarm(game, tier=0, sources=None, x=None, y=None):
    if x is None or y is None:
        pathset = set(game.path)
        for px, py in game.path[2:-2]:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = px + dx, py + dy
                if 0 <= nx < game.width and 0 <= ny < game.height and game.grid[ny][nx] == "." and (nx, ny) not in pathset:
                    x, y = nx, ny
                    break
            if x is not None:
                break
    swarm = Tower(x, y, "Nanite Swarm")
    swarm.merge_generation = tier
    swarm.egrem_source_types = sources or ["Neural Processor", "Neural Processor"]
    swarm.game = game
    game.towers.append(swarm)
    game.grid[y][x] = "N"
    swarm._configure_egrem_spawning()
    return swarm


def _drain_and_run(game, frames):
    game.spawn_queue.clear()
    game.enemies.clear()
    spawned = []
    for f in range(1, frames + 1):
        game.current_frame = f
        before = {id(e) for e in game.enemies}
        game.wave_manager.update_wave(f)
        for e in game.enemies:
            if id(e) not in before and getattr(e, "is_egrem_spawned", False):
                spawned.append(e)
        if not game.wave_active:
            return spawned, f
    return spawned, frames


def test_budget_grows_with_tier_and_wave():
    assert swarm_budget(0, 1) == 2
    assert swarm_budget(1, 1) == 3
    assert swarm_budget(2, 1) == 4
    assert swarm_budget(3, 1) == 5
    assert swarm_budget(9, 1) == 5
    assert swarm_budget(0, 12) == swarm_budget(0, 6) + 1
    assert swarm_budget(0, 6) == 2
    assert swarm_budget(0, 12) == 3


def test_placed_swarm_spends_budget_then_wave_clears():
    g = _game()
    swarm = _place_swarm(g, tier=0)
    g.wave_manager.start_next_wave(0, forced=True)
    assert swarm.egrem_spawn_budget == 2
    spawned, frame = _drain_and_run(g, 60 * 40)
    assert len(spawned) == 2
    assert swarm.egrem_spawned_this_wave == 2
    assert inspector_lines(swarm) == ["Egrem T0 · spawned 2/2", "Idle until next wave"]
    assert g.wave_active is False
    assert frame < 60 * 40


def test_higher_tier_spawns_more_bodies_on_the_same_wave():
    low = _game()
    _place_swarm(low, tier=0)
    low.wave_manager.start_next_wave(0, forced=True)
    low_spawned, _ = _drain_and_run(low, 60 * 20)
    high = _game()
    _place_swarm(high, tier=2)
    high.wave_manager.start_next_wave(0, forced=True)
    high_spawned, _ = _drain_and_run(high, 60 * 20)
    assert len(low_spawned) == 2
    assert len(high_spawned) == 4


def test_wave_12_budget_is_one_above_wave_6():
    g6 = _game()
    s6 = _place_swarm(g6, tier=0)
    g6.round_num = 6
    g6.wave_manager.start_next_wave(0, forced=True)
    n6, _ = _drain_and_run(g6, 60 * 20)
    g12 = _game()
    s12 = _place_swarm(g12, tier=0)
    g12.round_num = 12
    g12.wave_manager.start_next_wave(0, forced=True)
    n12, _ = _drain_and_run(g12, 60 * 20)
    assert s6.egrem_spawn_budget == 2
    assert s12.egrem_spawn_budget == 3
    assert len(n12) == len(n6) + 1


def test_convert_t1_stores_tier_t2_does_not_fall_back_to_drone():
    g = _game()
    hybrid = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    hybrid.x, hybrid.y = 3, 3
    hybrid.game = g
    g.towers.append(hybrid)
    g.wave_active = True
    g.round_num = 1
    swarm = convert_tower_to_swarm(g, hybrid)
    assert swarm.merge_generation == 1
    assert swarm.egrem_lineages == ["Neural Processor", "Plasma Capacitor"]
    assert swarm.egrem_spawn_budget == 3
    types = {pick_enemy_type(swarm.egrem_lineages, 1) for _ in range(40)}
    assert types <= {"Drone", "Harvester"}

    t1a = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    t1b = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    t2 = Tower.merge_towers(t1a, t1b)
    t2.x, t2.y = 4, 4
    t2.game = g
    g.towers.append(t2)
    swarm2 = convert_tower_to_swarm(g, t2)
    assert t2.merge_generation == 2
    assert swarm2.merge_generation == 2
    assert swarm2.egrem_source_types == ["Cortex Assimilator", "Cortex Assimilator"]
    assert swarm2.egrem_lineages == ["Neural Processor", "Plasma Capacitor"]
    assert swarm2.egrem_spawn_budget == 4
    types2 = {pick_enemy_type(swarm2.egrem_lineages, 2) for _ in range(40)}
    assert types2 <= {"Harvester", "Adaptor"}
    assert "Drone" not in types2


def test_t0_plasma_clamps_off_harvester():
    types = {pick_enemy_type(["Plasma Capacitor"], 0) for _ in range(40)}
    assert types <= {"Drone", "Scout"}
    assert "Harvester" not in types


def test_mid_wave_conversion_gets_full_budget():
    g = _game()
    g.round_num = 12
    g.wave_manager.start_next_wave(0, forced=True)
    hybrid = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    hybrid.x, hybrid.y = 3, 3
    hybrid.game = g
    g.towers.append(hybrid)
    swarm = convert_tower_to_swarm(g, hybrid)
    assert swarm.egrem_spawn_budget == swarm_budget(1, 12)
    assert swarm.egrem_spawned_this_wave == 0
    assert swarm.egrem_spawn_timer == 0


def test_cannot_merge_two_nanite_swarms():
    a = Tower(0, 0, "Nanite Swarm")
    b = Tower(1, 0, "Nanite Swarm")
    assert Tower.can_merge(a, b) is False
    a.merge_generation = 1
    assert Tower.can_merge(a, b) is False


def test_swarm_child_kill_gold_stays_one_and_hp_gold_frozen():
    assert WAVE_CONFIG["hp_mult"] == 6.0
    assert ECONOMY_CONFIG["kill_gold_mult"] == 0.18
    assert ECONOMY_CONFIG["wave_bonus_mult"] == 0.18
    g = _game()
    _place_swarm(g, tier=0)
    g.gold = 10
    g.wave_manager.start_next_wave(0, forced=True)
    g.spawn_queue.clear()
    g.enemies.clear()
    g.current_frame = 1
    g.wave_manager.update_wave(1)
    child = next(e for e in g.enemies if getattr(e, "is_egrem_spawned", False))
    from models.enemy import Enemy
    dummy = Enemy(g.path, "Drone", 1, web_mode=g.web_mode)
    dummy.max_health = dummy.health = 10 ** 9
    g.enemies.append(dummy)
    child.take_damage(child.max_health + 1)
    gold = g.gold
    g.current_frame = 2
    g.wave_manager.update_wave(2)
    assert g.gold == gold + 1


def test_devtools_exposes_swarm_budget_table():
    from core.devtools import catalog, reset_catalog_for_tests
    reset_catalog_for_tests()
    cat = catalog()
    cat.ensure()
    ids = [t.id for t in cat.tables]
    assert "swarm" in ids
    keys = {lf.path[-1] for lf in cat.leaves("swarm")}
    assert "interval" in keys
    assert "wave_step" in keys
    assert "0" in keys
    cat.reset_all()
    reset_catalog_for_tests()
