"""Heat, fire-rate, stun, and honest upgrade cards."""
from config import ECONOMY_CONFIG, HEAT_CONFIG, STUN_CONFIG, WAVE_CONFIG
from core.game import Game
from data.upgrades import UPGRADE_DEFS
from models.assimilator import Assimilator
from models.enemy import Enemy
from models.tower import Tower
from ui.tooltips import loot_tooltip_lines


class _Game:
    def __init__(self, w=10, h=10):
        self.width = w
        self.height = h
        self.enemy_grid = [[[] for _ in range(w)] for _ in range(h)]
        self.enemies = []

    def add(self, enemy, x, y):
        enemy.path = [(x, y)]
        enemy.position_index = 0
        self.enemy_grid[y][x].append(enemy)
        self.enemies.append(enemy)


def _fire(tower, game, frame=1):
    tower.cooldown = 0
    return tower.update(game.enemies, current_frame=frame, game=game)


def test_idle_tower_does_not_gain_heat():
    game = _Game()
    tower = Tower(2, 2, "Neural Processor")
    tower.heat = 0
    tower.update([], current_frame=1, game=game)
    assert tower.heat == 0
    assert tower.cooldown == 0


def test_shot_adds_heat_and_heat_cools():
    game = _Game()
    tower = Tower(2, 2, "Neural Processor")
    tower.range = 3
    enemy = Enemy([(3, 2)], "Drone", 1)
    game.add(enemy, 3, 2)
    _fire(tower, game)
    shot_heat = float(HEAT_CONFIG["heat_per_shot"])
    assert abs(tower.heat - shot_heat) < 1e-6
    before = tower.heat
    tower.update(game.enemies, current_frame=2, game=game)
    assert tower.heat < before


def test_overheat_cooldown_is_not_wiped():
    game = _Game()
    tower = Tower(2, 2, "Plasma Capacitor")
    tower.range = 3
    tower.heat = float(HEAT_CONFIG["max_heat"]) - 0.1
    enemy = Enemy([(3, 2)], "Harvester", 1)
    enemy.health = 500
    enemy.max_health = 500
    game.add(enemy, 3, 2)
    _fire(tower, game)
    extra = int(HEAT_CONFIG["overheat_cooldown"])
    assert tower.heat >= float(HEAT_CONFIG["max_heat"])
    assert tower.cooldown == int(tower.fire_rate) + extra


def test_heat_delta_changes_shot_heat():
    game = _Game()
    hot = Tower(2, 2, "Neural Processor")
    cool = Tower(2, 2, "Neural Processor")
    hot.range = cool.range = 3
    hot.upgrades = ["switch_1"]
    cool.upgrades = ["wild_2"]
    hot._calculate_stats()
    cool._calculate_stats()
    e1 = Enemy([(3, 2)], "Harvester", 1)
    e1.health = e1.max_health = 500
    e2 = Enemy([(3, 2)], "Harvester", 1)
    e2.health = e2.max_health = 500
    g1 = _Game()
    g2 = _Game()
    g1.add(e1, 3, 2)
    g2.add(e2, 3, 2)
    _fire(hot, g1)
    _fire(cool, g2)
    assert hot.heat > cool.heat


def test_cooling_heatsink_cools_nearby_towers():
    g = Game(minimal_mode=True)
    g.paused = False
    g.wave_active = True
    g.enemies = []
    g.spawn_queue = []
    sink = Tower(3, 3, "Thermal Regulator")
    sink.upgrades.append("resist_1")
    sink._calculate_stats()
    near = Tower(4, 3, "Neural Processor")
    far = Tower(8, 8, "Neural Processor")
    near.heat = 5.0
    far.heat = 5.0
    g.towers = [sink, near, far]
    g.wave_manager.update_wave(10)
    cool = float(HEAT_CONFIG["cool_per_frame"])
    aura = float(HEAT_CONFIG["heatsink_cool"])
    assert near.heat <= 5.0 - cool - aura + 1e-6
    assert far.heat <= 5.0 - cool + 1e-6
    assert near.heat < far.heat


def test_fire_rate_upgrade_shoots_faster():
    plasma = Tower(0, 0, "Plasma Capacitor")
    base = plasma.fire_rate
    plasma.upgrades.append("switch_2")
    plasma._calculate_stats()
    assert plasma.fire_rate < base
    quantum = Tower(0, 0, "Quantum Field Gen")
    qbase = quantum.fire_rate
    quantum.upgrades.append("wild_1")
    quantum._calculate_stats()
    assert quantum.fire_rate < qbase


def test_supercap_gains_fire_rate():
    plasma = Tower(0, 0, "Plasma Capacitor")
    base = plasma.fire_rate
    plasma.upgrades.append("charge_1")
    plasma._calculate_stats()
    assert plasma.range >= 3
    assert plasma.fire_rate < base


def test_enemy_move_honors_stun():
    path = [(0, 0), (1, 0), (2, 0)]
    enemy = Enemy(path, "Drone", 1)
    enemy.apply_debuff("stun", 1, 3)
    enemy.move_counter = enemy.move_speed
    enemy.move()
    assert enemy.position_index == 0
    assert enemy.debuffs["stun"]["frames_left"] == 2
    enemy.move()
    enemy.move()
    assert "stun" not in enemy.debuffs
    enemy.move_counter = enemy.move_speed
    enemy.move()
    assert enemy.position_index == 1


def test_assimilator_move_honors_stun():
    path = [(0, 0), (1, 0), (2, 0)]
    assim = Assimilator(path, wave_num=9)
    assim.apply_debuff("stun", 1, 4)
    assim.move_counter = assim.move_speed
    assim.move()
    assert assim.position_index == 0


def test_emp_discharge_stuns_enemies_in_burst_range():
    game = _Game()
    tower = Tower(2, 2, "Plasma Capacitor")
    tower.range = 3
    tower.upgrades = ["charge_2"]
    hit = Enemy([(3, 2)], "Harvester", 1)
    hit.health = hit.max_health = 500
    nearby = Enemy([(2, 3)], "Drone", 1)
    nearby.health = nearby.max_health = 500
    game.add(hit, 3, 2)
    game.add(nearby, 2, 3)
    _fire(tower, game)
    frames = int(STUN_CONFIG["stun_frames"])
    assert hit.debuffs.get("stun", {}).get("frames_left") == frames
    assert nearby.debuffs.get("stun", {}).get("frames_left") == frames
    hit.move_counter = hit.move_speed
    hit.move()
    assert hit.position_index == 0


def test_emi_filter_stuns_fast_enemies_only():
    game = _Game()
    tower = Tower(0, 0, "Quantum Field Gen")
    tower.upgrades = ["filter_2"]
    scout = Enemy([(1, 1)], "Scout", 3)
    scout.health = scout.max_health = 500
    drone = Enemy([(2, 2)], "Drone", 1)
    drone.health = drone.max_health = 500
    game.add(scout, 1, 1)
    game.add(drone, 2, 2)
    _fire(tower, game)
    assert "stun" in scout.debuffs
    assert "stun" not in drone.debuffs


def test_rewritten_cards_match_live_stats():
    blob = " ".join(u["desc"] for u in UPGRADE_DEFS.values()).lower()
    assert "pull" not in blob
    assert "pierc" not in blob
    assert "debuff" not in blob
    assert "+1 gold" not in blob
    assert "all stats" not in blob
    assert "stun" in UPGRADE_DEFS["charge_2"]["desc"].lower()
    assert "stun" in UPGRADE_DEFS["filter_2"]["desc"].lower()
    assert "faster charge" in UPGRADE_DEFS["charge_1"]["desc"].lower()
    assert UPGRADE_DEFS["filter_1"]["desc"]
    assert UPGRADE_DEFS["block_2"]["desc"]
    assert UPGRADE_DEFS["block_1"]["desc"]
    assert UPGRADE_DEFS["wild_2"]["desc"]


def test_loot_tooltip_hides_apply_cost():
    lines = loot_tooltip_lines("switch_1")
    blob = " ".join(lines)
    assert "Apply cost" not in blob
    assert "Overclock Driver" in blob


def test_gold_and_hp_stay_frozen():
    assert WAVE_CONFIG["hp_mult"] == 6.0
    assert ECONOMY_CONFIG["kill_gold_mult"] == 0.18
    assert ECONOMY_CONFIG["wave_bonus_mult"] == 0.18


def test_stun_cannot_refresh_and_grants_immunity():
    enemy = Enemy([(i, 0) for i in range(200)], "Drone", 1)
    frames = int(STUN_CONFIG["stun_frames"])
    immune = int(STUN_CONFIG["immune_frames"])
    enemy.apply_debuff("stun", 1, frames)
    enemy.move()
    enemy.apply_debuff("stun", 1, frames)
    assert enemy.debuffs["stun"]["frames_left"] == frames - 1
    for _ in range(frames - 1):
        enemy.move()
    assert "stun" not in enemy.debuffs
    for _ in range(immune):
        enemy.apply_debuff("stun", 1, frames)
        assert "stun" not in enemy.debuffs
        enemy.move()
    enemy.apply_debuff("stun", 1, frames)
    assert "stun" in enemy.debuffs


def _stun_uptime(tower_type, upgrade, enemy_type, copies=1, total=2400):
    game = _Game()
    enemy = Enemy([(3, 2)], enemy_type, 1)
    enemy.health = enemy.max_health = 10**9
    game.add(enemy, 3, 2)
    towers = []
    for i in range(copies):
        tower = Tower(2, 2 + i, tower_type)
        tower.upgrades = [upgrade]
        tower._calculate_stats()
        tower.cooldown = i * 7
        towers.append(tower)
    stunned = 0
    for frame in range(total):
        for tower in towers:
            tower.update(game.enemies, current_frame=frame, game=game)
        enemy.move_counter = 0
        stunned += "stun" in enemy.debuffs
        enemy.move()
    return stunned / total


def test_stun_uptime_is_capped_at_thirty_percent():
    for args in (
        ("Plasma Capacitor", "charge_2", "Drone"),
        ("Plasma Capacitor", "charge_2", "Drone", 3),
        ("Quantum Field Gen", "filter_2", "Scout"),
    ):
        uptime = _stun_uptime(*args)
        assert 0.2 < uptime <= 0.30 + 1e-9
