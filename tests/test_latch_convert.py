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


def _path_spot(game):
    pathset = set(game.path)
    for index, (px, py) in enumerate(game.path[1:24], start=1):
        cells = []
        for y in range(game.height):
            for x in range(game.width):
                if (x, y) in pathset or game.grid[y][x] != ".":
                    continue
                dist = abs(x - px) + abs(y - py)
                if dist <= 2:
                    cells.append((dist, x, y))
        cells.sort()
        adj = [cell for cell in cells if cell[0] == 1]
        if adj and len(cells) >= 2:
            return index, (px, py), adj[0], cells
    raise RuntimeError("no path-adjacent cell")


def _place(game, tower, x, y):
    tower.x, tower.y = x, y
    tower.game = game
    tower.dmg = 0
    game.towers.append(tower)
    game.grid[y][x] = tower.base_type[0]
    return tower


def _live_game(target, peel=None, stack=1, wave=9, tough=True):
    from core.run_setup import RunSetup

    Tower.set_data_loader(DataLoader())
    game = Game(minimal_mode=True, run_setup=RunSetup(seed=1, directive_name="PowerSort"))
    index, _path_pos, adj, cells = _path_spot(game)
    placed = _place(game, target, adj[1], adj[2])
    peel_tower = None
    if peel is not None:
        used = {(placed.x, placed.y)}
        cell = next(c for c in cells if (c[1], c[2]) not in used)
        peel.dmg = getattr(peel, "dmg", 0)
        peel_tower = peel
        peel_tower.x, peel_tower.y = cell[1], cell[2]
        peel_tower.game = game
        peel_tower.target_mode = "assimilator"
        game.towers.append(peel_tower)
        game.grid[peel_tower.y][peel_tower.x] = peel_tower.base_type[0]
    enemies = []
    for _ in range(stack):
        assim = Assimilator(game.path, wave_num=wave)
        assim.set_game_reference(game)
        assim.position_index = index
        if tough:
            assim.health = 10**9
            assim.max_health = 10**9
        enemies.append(assim)
    game.enemies = enemies
    game.wave_active = True
    game.spawn_queue = []
    return game, placed, enemies, peel_tower


def _tower_on_tile(game, x, y):
    for tower in game.towers:
        if tower.x == x and tower.y == y:
            return tower
    return None


def _run_until_converted(game, tile, limit=500):
    converted_at = None
    for frame in range(limit):
        game.current_frame = frame
        game.wave_manager.update_wave(frame)
        current = _tower_on_tile(game, tile[0], tile[1])
        if current is not None and current.base_type == "Nanite Swarm":
            converted_at = frame
            break
    return converted_at


def test_conversion_leaves_gold_and_noise_unchanged(monkeypatch):
    monkeypatch.setitem(LATCH_CONFIG, "chance_base", 1.0)
    monkeypatch.setitem(LATCH_CONFIG, "conversion_frames", 20)
    hybrid = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    hybrid.gold_invested = 7
    game, placed, _enemies, _peel = _live_game(hybrid)
    gold0 = game.gold
    noise0 = game.noise_injections
    converted_at = _run_until_converted(game, (placed.x, placed.y))
    assert converted_at is not None
    assert game.gold == gold0
    assert game.noise_injections == noise0


def test_default_solo_soak_converts_at_360(monkeypatch):
    monkeypatch.setitem(LATCH_CONFIG, "chance_base", 1.0)
    assert LATCH_CONFIG["conversion_frames"] == 360
    hybrid = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    game, placed, enemies, _peel = _live_game(hybrid)
    latched_at = None
    converted_at = None
    for frame in range(420):
        game.current_frame = frame
        game.wave_manager.update_wave(frame)
        if latched_at is None and enemies[0].is_latched:
            latched_at = frame
        current = _tower_on_tile(game, placed.x, placed.y)
        if current is not None and current.base_type == "Nanite Swarm":
            converted_at = frame
            break
    assert latched_at is not None
    assert converted_at is not None
    assert converted_at - latched_at == 360


def test_assimilator_walks_on_after_conversion(monkeypatch):
    monkeypatch.setitem(LATCH_CONFIG, "chance_base", 1.0)
    monkeypatch.setitem(LATCH_CONFIG, "conversion_frames", 12)
    hybrid = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    game, placed, enemies, _peel = _live_game(hybrid)
    converted_at = _run_until_converted(game, (placed.x, placed.y), limit=80)
    assert converted_at is not None
    assim = enemies[0]
    assert assim.is_latched is False
    start = assim.position_index
    for frame in range(converted_at + 1, converted_at + 40):
        game.current_frame = frame
        game.wave_manager.update_wave(frame)
    assert assim.is_latched is False
    assert assim.position_index > start


def test_base_tower_converts(monkeypatch):
    monkeypatch.setitem(LATCH_CONFIG, "chance_base", 1.0)
    monkeypatch.setitem(LATCH_CONFIG, "conversion_frames", 12)
    game, placed, _enemies, _peel = _live_game(Tower(0, 0, "Neural Processor"))
    converted_at = _run_until_converted(game, (placed.x, placed.y), limit=80)
    assert converted_at is not None
    swarm = _tower_on_tile(game, placed.x, placed.y)
    assert swarm.base_type == "Nanite Swarm"
    assert swarm.can_be_latched() is False


def test_wave_tick_suppresses_soaking_tower(monkeypatch):
    monkeypatch.setitem(LATCH_CONFIG, "chance_base", 1.0)
    monkeypatch.setitem(LATCH_CONFIG, "conversion_frames", 360)
    hybrid = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    game, placed, enemies, _peel = _live_game(hybrid)
    placed.dmg = 99
    latched = False
    for frame in range(8):
        game.current_frame = frame
        game.wave_manager.update_wave(frame)
        if enemies[0].is_latched:
            latched = True
            break
    assert latched is True
    dealt_before = placed.damage_dealt_this_wave
    hp_before = enemies[0].health
    for frame in range(8, 20):
        game.current_frame = frame
        game.wave_manager.update_wave(frame)
    assert enemies[0].is_latched is True
    assert placed.damage_dealt_this_wave == dealt_before
    assert enemies[0].health == hp_before
    assert tower_is_soaking(game, placed) is True


def test_isolated_tower_converts_and_nearby_peel_saves_it(monkeypatch):
    monkeypatch.setitem(LATCH_CONFIG, "chance_base", 1.0)
    monkeypatch.setitem(LATCH_CONFIG, "conversion_frames", 360)
    isolated = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    game, placed, _enemies, _peel = _live_game(isolated)
    converted_at = _run_until_converted(game, (placed.x, placed.y), limit=420)
    assert converted_at is not None
    assert _tower_on_tile(game, placed.x, placed.y).base_type == "Nanite Swarm"

    guarded = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    peel = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Neural Processor"))
    game2, placed2, enemies2, peel_tower = _live_game(guarded, peel=peel, tough=False)
    assim = enemies2[0]
    assert peel_tower.can_be_latched() is False
    saved = False
    for frame in range(420):
        game2.current_frame = frame
        game2.wave_manager.update_wave(frame)
        current = _tower_on_tile(game2, placed2.x, placed2.y)
        if current is placed2 and not assim.alive:
            saved = True
            break
        if current is not None and current.base_type == "Nanite Swarm":
            break
    assert saved is True
    assert _tower_on_tile(game2, placed2.x, placed2.y) is placed2


def test_two_assimilators_finish_soak_faster_than_one(monkeypatch):
    monkeypatch.setitem(LATCH_CONFIG, "chance_base", 1.0)
    monkeypatch.setitem(LATCH_CONFIG, "conversion_frames", 40)
    hybrid_one = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    game_one, placed_one, _e1, _p1 = _live_game(hybrid_one, stack=1)
    solo = _run_until_converted(game_one, (placed_one.x, placed_one.y), limit=80)

    hybrid_two = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    game_two, placed_two, enemies_two, _p2 = _live_game(hybrid_two, stack=2)
    pair = _run_until_converted(game_two, (placed_two.x, placed_two.y), limit=80)
    assert solo is not None and pair is not None
    assert pair < solo
    assert all(not assim.is_latched for assim in enemies_two)


def test_replacement_swarm_is_configured_and_can_spawn(monkeypatch):
    monkeypatch.setitem(LATCH_CONFIG, "chance_base", 1.0)
    monkeypatch.setitem(LATCH_CONFIG, "conversion_frames", 12)
    hybrid = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    game, placed, enemies, _peel = _live_game(hybrid)
    converted_at = _run_until_converted(game, (placed.x, placed.y), limit=80)
    assert converted_at is not None
    swarm = _tower_on_tile(game, placed.x, placed.y)
    assert swarm.egrem_source_types == ["Neural Processor", "Plasma Capacitor"]
    assert swarm.merge_generation == 1
    assert swarm.egrem_spawn_interval > 0
    spawned = False
    for frame in range(converted_at + 1, converted_at + 8):
        game.current_frame = frame
        game.wave_manager.update_wave(frame)
        if any(getattr(enemy, "is_egrem_spawned", False) for enemy in game.enemies):
            spawned = True
            break
    assert spawned is True
    assert enemies[0] in game.enemies or not enemies[0].alive or enemies[0].leaked


def test_swarm_keeps_gold_invested_and_sells_at_usual_refund(monkeypatch):
    from config import ECONOMY_CONFIG

    monkeypatch.setitem(LATCH_CONFIG, "chance_base", 1.0)
    monkeypatch.setitem(LATCH_CONFIG, "conversion_frames", 12)
    hybrid = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    hybrid.gold_invested = 20
    game, placed, _enemies, _peel = _live_game(hybrid)
    converted_at = _run_until_converted(game, (placed.x, placed.y), limit=80)
    assert converted_at is not None
    swarm = _tower_on_tile(game, placed.x, placed.y)
    assert swarm.gold_invested == 20
    gold_before = game.gold
    refund = int(20 * ECONOMY_CONFIG.get("sell_grid_refund", 0.45))
    assert game.economy.sell_tower_from_grid(swarm.x, swarm.y) is True
    assert game.gold == gold_before + refund
    assert _tower_on_tile(game, placed.x, placed.y) is None


def test_selected_tower_retargets_to_swarm(monkeypatch):
    monkeypatch.setitem(LATCH_CONFIG, "conversion_frames", 10)
    game, hybrid = _game_with_hybrid()
    assim = Assimilator(game.path, wave_num=9)
    assim.set_game_reference(game)
    game.enemies = [assim]
    game.selected_tower = hybrid
    game.open_inspector("tower", hybrid)
    assert assim.latch_to(2, 2, "tower", game.board.wall_manager)
    for _ in range(20):
        assim.update_latch(game.board.wall_manager)
        if not assim.is_latched:
            break
    assert game.selected_tower is game.towers[0]
    assert game.towers[0].base_type == "Nanite Swarm"


def test_walking_assimilator_does_not_stick_to_new_swarm(monkeypatch):
    monkeypatch.setitem(LATCH_CONFIG, "chance_base", 1.0)
    monkeypatch.setitem(LATCH_CONFIG, "conversion_frames", 12)
    hybrid = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    game, placed, enemies, _peel = _live_game(hybrid)
    converted_at = _run_until_converted(game, (placed.x, placed.y), limit=80)
    assert converted_at is not None
    swarm = _tower_on_tile(game, placed.x, placed.y)
    assim = enemies[0]
    for frame in range(converted_at + 1, converted_at + 50):
        game.current_frame = frame
        game.wave_manager.update_wave(frame)
        assert not (assim.is_latched and assim.latch_target == (swarm.x, swarm.y))
    assert swarm.can_be_latched() is False
