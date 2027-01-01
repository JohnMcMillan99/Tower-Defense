"""Tower identity readout: hit shape, Router reach, hybrid hover, debuff marks."""
import pygame

from data.loader import DataLoader
from models.tower import Tower
from ui.renderer import Renderer
from ui.tooltips import inspector_job, tower_tooltip_lines


def setup_function():
    Tower.set_data_loader(DataLoader())


def teardown_function():
    Tower._data_loader = None


class _Enemy:
    def __init__(self, x, y, hp=40, progress=0):
        self.path = [(x, y)]
        self.position_index = progress
        self.enemy_type = "Drone"
        self.alive = True
        self.leaked = False
        self.health = hp
        self.max_health = hp
        self.debuffs = {}

    def get_position(self):
        return self.path[0]

    def take_damage(self, dmg, attacker_tags=None):
        self.health -= dmg
        if self.health <= 0:
            self.alive = False
            return True
        return False

    def apply_debuff(self, debuff_type, amount, duration):
        self.debuffs[debuff_type] = {"amount": amount, "frames_left": duration}


class _Game:
    def __init__(self, w=10, h=10):
        self.width = w
        self.height = h
        self.enemy_grid = [[[] for _ in range(w)] for _ in range(h)]
        self.enemies = []
        self.towers = []

    def add(self, enemy):
        x, y = enemy.get_position()
        self.enemy_grid[y][x].append(enemy)
        self.enemies.append(enemy)


def test_neural_and_plasma_hit_shape_is_manhattan_diamond():
    neural = Tower(3, 3, "Neural Processor")
    plasma = Tower(3, 3, "Plasma Capacitor")
    neural.range = 3
    plasma.range = 3
    tiles = set(neural.hit_tiles(10, 10))
    assert (3, 3) in tiles
    assert (6, 3) in tiles
    assert (4, 4) in tiles
    assert (5, 5) not in tiles  # Euclidean circle of radius 3 would cover this diagonal
    assert set(plasma.hit_tiles(10, 10)) == tiles
    assert neural.hit_shape_kind() == "diamond"


def test_thermal_hit_shape_is_aimed_line():
    thermal = Tower(2, 5, "Thermal Regulator")
    thermal.range = 3
    thermal.track_direction = 1  # E
    assert thermal.hit_shape_kind() == "line"
    assert thermal.hit_tiles(10, 10) == [(3, 5), (4, 5), (5, 5)]


def test_router_hit_shape_is_aimed_adjacent_tile():
    router = Tower(2, 2, "Signal Router")
    router.track_direction = 1  # E
    assert router.range == 1
    assert router.hit_shape_kind() == "tile"
    assert router.hit_tiles(10, 10) == [(3, 2)]


def test_quantum_has_no_local_hit_shape():
    quantum = Tower(1, 1, "Quantum Field Gen")
    burst = Tower.merge_towers(Tower(0, 0, "Quantum Field Gen"), Tower(0, 0, "Plasma Capacitor"))
    assert quantum.hit_shape_kind() == "none"
    assert quantum.hit_tiles(10, 10) == []
    assert burst.base_type == "Quantum Burst Engine"
    assert burst.hit_shape_kind() == "none"


def test_hybrid_hit_shapes_follow_live_job():
    cortex = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor"))
    thermal_plasma = Tower.merge_towers(Tower(0, 0, "Thermal Regulator"), Tower(0, 0, "Plasma Capacitor"))
    thermal_router = Tower.merge_towers(Tower(0, 0, "Thermal Regulator"), Tower(0, 0, "Signal Router"))
    neural_field = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Quantum Field Gen"))
    cortex.x, cortex.y = 3, 3
    thermal_plasma.x, thermal_plasma.y = 3, 3
    thermal_router.x, thermal_router.y = 2, 5
    thermal_router.track_direction = 1
    neural_field.x, neural_field.y = 3, 3
    assert cortex.hit_shape_kind() == "diamond"
    assert thermal_plasma.hit_shape_kind() == "diamond"
    assert thermal_router.hit_shape_kind() == "line"
    assert neural_field.hit_shape_kind() == "diamond"


def test_signal_router_entry_stays_adjacent_and_chain_grows():
    t0 = Tower(0, 0, "Signal Router")
    t1 = Tower.merge_towers(Tower(0, 0, "Signal Router"), Tower(0, 0, "Signal Router"))
    t1b = Tower.merge_towers(t1, Tower.merge_towers(Tower(0, 0, "Signal Router"), Tower(0, 0, "Signal Router")))
    assert t0.range == 1
    assert t1.range == 1
    assert t1b.range == 1
    assert t1.dmg > t0.dmg
    lines = tower_tooltip_lines("Signal Router", cost=4)
    assert "Range 2" in " ".join(lines)
    assert [t.chain_reach() for t in (t0, t1, t1b)] == [2, 3, 4]


def test_signal_router_off_path_hits_adjacent_tile_only():
    game = _Game()
    tower = Tower(2, 2, "Signal Router")
    tower.track_direction = 1  # E
    tower.range = 11
    tower.cooldown = 0
    tower.heat = 0
    near = _Enemy(3, 2, hp=30)
    far = _Enemy(4, 2, hp=30)
    game.add(near)
    game.add(far)
    tower.update([], current_frame=1, game=game)
    assert near.health < 30
    assert far.health == 30
    assert "slow" not in near.debuffs
    assert tower.last_shot_style == "tile_pulse"
    assert tower.last_shot_target == (3, 2)


def test_hybrid_hover_names_live_job_not_hardware():
    hybrids = [
        Tower.merge_towers(Tower(0, 0, "Thermal Regulator"), Tower(0, 0, "Plasma Capacitor")),
        Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Plasma Capacitor")),
        Tower.merge_towers(Tower(0, 0, "Thermal Regulator"), Tower(0, 0, "Signal Router")),
        Tower.merge_towers(Tower(0, 0, "Quantum Field Gen"), Tower(0, 0, "Plasma Capacitor")),
        Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Quantum Field Gen")),
    ]
    expected = {
        "Thermal Plasma Core": "Plasma burst",
        "Cortex Assimilator": "Neural lock",
        "Thermal Router": "Thermal line",
        "Quantum Burst Engine": "Quantum chip",
        "Neural Field Generator": "Neural lock",
    }
    for hybrid in hybrids:
        blob = " ".join(tower_tooltip_lines(hybrid.base_type, tower=hybrid))
        assert "Hardware tower." not in blob
        assert expected[hybrid.base_type] in blob
        assert inspector_job(hybrid)


def test_shot_fx_styles_match_jobs():
    game = _Game()
    neural = Tower(2, 2, "Neural Processor")
    plasma = Tower(2, 2, "Plasma Capacitor")
    quantum = Tower(0, 0, "Quantum Field Gen")
    neural.range = plasma.range = 3
    for tower in (neural, plasma, quantum):
        tower.cooldown = 0
        tower.heat = 0
    a = _Enemy(3, 2, hp=40, progress=5)
    b = _Enemy(2, 3, hp=40, progress=4)
    c = _Enemy(1, 2, hp=40, progress=3)
    d = _Enemy(8, 8, hp=40, progress=1)
    for enemy in (a, b, c, d):
        game.add(enemy)
    neural.update([], current_frame=4, game=game)
    plasma.update([], current_frame=4, game=game)
    quantum.update([], current_frame=4, game=game)
    assert neural.last_shot_style == "lock_beam"
    assert neural.last_shot_ramp >= 1
    assert plasma.last_shot_style == "burst"
    assert len(plasma.last_shot_targets) == 3
    assert quantum.last_shot_style == "map_pulse"
    assert quantum.last_shot_target is None


def test_slow_and_stun_marks_follow_live_debuffs():
    pygame.init()
    game = _Game()
    renderer = Renderer.__new__(Renderer)
    enemy = _Enemy(1, 1)
    assert renderer.live_debuff_marks(enemy) == []
    enemy.apply_debuff("slow", 30, 45)
    enemy.apply_debuff("stun", 1, 36)
    assert renderer.live_debuff_marks(enemy) == ["slow", "stun"]
    enemy.debuffs["slow"]["frames_left"] = 0
    enemy.debuffs["stun"]["frames_left"] = 0
    assert renderer.live_debuff_marks(enemy) == []


def test_router_overlay_tile_matches_live_track_hit():
    game = _Game()
    tower = Tower(4, 4, "Signal Router")
    expected = {0: (3, 4), 1: (5, 4), 2: (4, 3), 3: (4, 5)}
    for direction, tile in expected.items():
        tower.track_direction = direction
        tower.cooldown = 0
        tower.heat = 0
        enemy = _Enemy(*tile, hp=30)
        game.enemy_grid = [[[] for _ in range(game.width)] for _ in range(game.height)]
        game.enemies = []
        game.add(enemy)
        tower.update([], current_frame=direction + 1, game=game)
        assert tower.hit_tiles(game.width, game.height) == [tile]
        assert tower.last_shot_target == tile
        assert enemy.health < 30


def test_fitted_tile_centers_use_half_tile_not_twenty():
    pygame.init()
    from core.display import set_active
    from core.game import Game
    from core.run_setup import RunSetup

    set_active(False, "1280x720")
    game = Game(minimal_mode=True, run_setup=RunSetup(seed=7, directive_name="PowerSort"))
    renderer = Renderer(game)
    assert renderer.TILE != 40
    tower = Tower(3, 2, "Signal Router")
    sx, sy = renderer.world_to_screen(tower.x, tower.y)
    half = renderer.TILE * renderer.zoom_level / 2.0
    assert renderer._tower_center(tower) == (sx + half, sy + half)
    assert renderer._tile_center(3, 2) == (sx + half, sy + half)
    pulse_tile = tower.hit_tiles(game.width, game.height)[0]
    tower.last_shot_target = (tower.x, tower.y)  # stale mark must not move the pulse
    renderer.game.towers = [tower]
    assert renderer._live_track_tile(tower) == pulse_tile


def test_quantum_range_visual_is_global_not_a_local_radius():
    quantum = Tower(2, 2, "Quantum Field Gen")
    burst = Tower.merge_towers(Tower(0, 0, "Quantum Field Gen"), Tower(0, 0, "Plasma Capacitor"))
    assert quantum.hit_shape_kind() == "none"
    assert quantum.range >= 90
    assert burst.fire_type == "Overwatch"
    game = _Game()
    near = _Enemy(2, 3, hp=20)
    far = _Enemy(9, 9, hp=20)
    game.add(near)
    game.add(far)
    quantum.cooldown = 0
    quantum.heat = 0
    quantum.update([], current_frame=1, game=game)
    assert set(quantum.last_shot_targets) == {(2, 3), (9, 9)}
    assert quantum.last_shot_style == "map_pulse"
