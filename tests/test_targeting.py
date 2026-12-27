"""Tower identity: targeting modes and distinct combat jobs."""
from core.checkpoint import load_tower, dump_tower
from core.game import Game
from core.targeting import pick_target, pick_targets, next_mode
from models.tower import Tower


class _Enemy:
    def __init__(self, x, y, hp=20, progress=0, enemy_type="Drone"):
        self.path = [(x, y)]
        self.position_index = progress
        self.enemy_type = enemy_type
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

    def add(self, enemy):
        x, y = enemy.get_position()
        self.enemy_grid[y][x].append(enemy)
        self.enemies.append(enemy)


def test_target_modes_rank_first_last_strongest_assimilator():
    first = _Enemy(1, 1, hp=10, progress=8)
    last = _Enemy(2, 1, hp=12, progress=1)
    strong = _Enemy(3, 1, hp=40, progress=3)
    assim = _Enemy(4, 1, hp=9, progress=2, enemy_type="Assimilator")
    pack = [first, last, strong, assim]
    assert pick_target(pack, "first") is first
    assert pick_target(pack, "last") is last
    assert pick_target(pack, "strongest") is strong
    assert pick_target(pack, "assimilator") is assim
    assert pick_targets(pack, "first", 2) == [first, strong]
    assert next_mode("first") == "last"
    assert next_mode("assimilator") == "first"


def test_neural_beam_uses_target_mode():
    game = _Game()
    tower = Tower(2, 2, "Neural Processor")
    tower.range = 3
    tower.cooldown = 0
    tower.heat = 0
    near_end = _Enemy(3, 2, hp=30, progress=9)
    near_start = _Enemy(2, 3, hp=30, progress=1)
    game.add(near_end)
    game.add(near_start)

    tower.target_mode = "first"
    tower.update([], current_frame=1, game=game)
    assert near_end.health < 30
    assert near_start.health == 30

    tower.cooldown = 0
    tower.heat = 0
    tower.target_mode = "last"
    tower.update([], current_frame=2, game=game)
    assert near_start.health < 30


def test_plasma_burst_hits_multiple_targets():
    game = _Game()
    tower = Tower(2, 2, "Plasma Capacitor")
    tower.range = 3
    tower.cooldown = 0
    tower.heat = 0
    enemies = [
        _Enemy(3, 2, hp=40, progress=5),
        _Enemy(2, 3, hp=40, progress=4),
        _Enemy(1, 2, hp=40, progress=3),
        _Enemy(2, 1, hp=40, progress=2),
    ]
    for enemy in enemies:
        game.add(enemy)
    tower.update([], current_frame=1, game=game)
    hit = sum(1 for enemy in enemies if enemy.health < 40)
    assert hit == 3
    assert enemies[3].health == 40


def test_quantum_chips_every_enemy():
    game = _Game()
    tower = Tower(0, 0, "Quantum Field Gen")
    tower.cooldown = 0
    tower.heat = 0
    a = _Enemy(1, 1, hp=20)
    b = _Enemy(8, 8, hp=20)
    game.add(a)
    game.add(b)
    tower.update([], current_frame=1, game=game)
    assert a.health < 20
    assert b.health < 20


def test_signal_router_slows_aimed_tile():
    game = _Game()
    tower = Tower(2, 2, "Signal Router")
    tower.track_direction = 1  # E
    tower.cooldown = 0
    tower.heat = 0
    enemy = _Enemy(3, 2, hp=30)
    game.add(enemy)
    tower.update([], current_frame=1, game=game)
    assert enemy.health < 30
    assert enemy.debuffs.get("slow", {}).get("amount") == 30


def test_checkpoint_keeps_target_mode():
    game = Game(minimal_mode=True)
    tower = Tower(1, 1, "Neural Processor")
    tower.target_mode = "assimilator"
    blob = dump_tower(tower)
    restored = load_tower(blob, game)
    assert restored.target_mode == "assimilator"
