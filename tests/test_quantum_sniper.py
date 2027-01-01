"""Quantum sniper stats, targeting, hybrid, upgrades, and drawing."""
from types import SimpleNamespace

import pygame
import pytest

from config import SNIPER_CONFIG
from core import sniper
from core.checkpoint import dump_tower, load_tower
from core.collective import apply_to_run
from core.devtools import catalog, reset_catalog_for_tests
from core.game import Game
from data.loader import DataLoader
from models.enemy import Enemy
from models.tower import Tower
from ui import shot_fx
from ui.renderer import Renderer
from ui.tooltips import damage_row_tooltip_lines, tower_tooltip_lines

Q = "Quantum Field Gen"
PATH = [(i % 20, i // 20) for i in range(60)]


@pytest.fixture(autouse=True)
def _loader():
    Tower.set_data_loader(DataLoader())
    Tower.default_target_mode = "first"
    yield
    Tower._data_loader = None
    Tower.default_target_mode = "first"


def _tower(tier=0, upgrades=()):
    t = Tower(0, 0, Q)
    if tier:
        t.merge_generation, t.parents = tier, [Q, Q]
    t.upgrades = list(upgrades)
    t._calculate_stats()
    return t


def _enemy(hp, at=0):
    e = Enemy(PATH, "Drone", 1)
    e.health = e.max_health = hp
    e.position_index = at
    return e


def _field(*enemies):
    return SimpleNamespace(enemies=list(enemies), combat_pops=[])


def _fire(t, g, frame=1):
    t.cooldown = 0
    return t.update(g.enemies, frame, g)


def _hybrid(first=Q, second="Plasma Capacitor"):
    return Tower.merge_towers(Tower(0, 0, first), Tower(0, 0, second))


def test_damage_table_and_fixed_cooldown():
    towers = [_tower(i) for i in range(7)]
    assert [t.dmg for t in towers] == [180, 1200, 3600, 10500, 17000, 26000, 26000]
    assert {t.fire_rate for t in towers} == {120}


def test_fires_at_once_then_every_three_seconds():
    t, g = _tower(), _field(_enemy(10**6, 59))
    shots = [f for f in range(300) if t.update(g.enemies, f, g)]
    assert shots == [0, 120, 240]
    assert g.enemies[0].health == 10**6 - 540


def test_strong_holds_target_until_it_dies():
    t, a, b = _tower(), _enemy(500), _enemy(450, 3)
    g = _field(a, b)
    assert t.target_mode == "strongest"
    assert _fire(t, g)[0] is a
    assert _fire(t, g)[0] is a
    assert _fire(t, g) == (a, True)
    assert _fire(t, g)[0] is b


def test_other_modes_repick_each_shot():
    t, a, b = _tower(), _enemy(1000, 5), _enemy(900, 2)
    g = _field(a, b)
    _fire(t, g)
    t.target_mode = "first"
    assert sniper.held_targets(t) == []
    assert _fire(t, g)[0] is a
    b.position_index = 9
    assert _fire(t, g)[0] is b


def test_assim_default_and_merging():
    game = Game(minimal_mode=True)
    apply_to_run(game, ["assim_default"])
    assert _tower().target_mode == "assimilator"
    assert _hybrid("Neural Processor", Q).target_mode == "assimilator"
    Tower.default_target_mode = "first"
    assert _hybrid(Q, "Neural Processor").target_mode == "first"
    assert _hybrid("Plasma Capacitor", Q).target_mode == "strongest"
    a = _tower()
    a.target_mode = "last"
    assert Tower.merge_towers(a, _tower()).target_mode == "last"


def test_hybrid_fires_three_lighter_shots():
    h = _hybrid()
    assert (h.base_type, h.dmg, h.fire_rate) == ("Quantum Burst Engine", 480, 120)
    crowd = [_enemy(1000 + i, i) for i in range(5)]
    _fire(h, _field(*crowd))
    assert [1000 + i - e.health for i, e in enumerate(crowd)] == [0, 0, 480, 480, 480]


def test_upgrades():
    assert _tower(upgrades=["filter_1"]).dmg == 198
    assert _tower(upgrades=["filter_2"]).dmg == 198
    patched = _tower(upgrades=["wild_1"])
    assert (patched.dmg, patched.fire_rate) == (206, 104)

    t = _tower(upgrades=["filter_1"])
    _fire(t, _field(_enemy(10)))
    assert t.cooldown == 71
    _fire(t, _field(_enemy(1000)))
    assert t.cooldown == 119

    eco = Game(minimal_mode=True).economy
    assert not eco.can_apply_upgrade(_tower(), "wild_2")
    assert not eco.can_apply_upgrade(_hybrid(), "wild_2")
    assert eco.can_apply_upgrade(_hybrid(), "wild_1")
    assert "wild_2" not in eco.get_upgrade_choices(_tower(upgrades=["filter_1", "filter_2"]))
    plasma = Tower(0, 0, "Plasma Capacitor")
    plasma.upgrades = ["wild_2", "charge_2"]
    assert Tower.merge_towers(plasma, _tower()).upgrades == ["charge_2"]


def test_new_wave_readies_the_shot():
    game = Game(minimal_mode=True)
    t = _tower()
    t.cooldown = 90
    game.towers = [t]
    game.paused = False
    game.wave_manager.start_next_wave(1, forced=True)
    assert game.wave_active and t.cooldown == 0


def test_saves_keep_choice_and_migrate_old_ones():
    t = _tower()
    t.target_mode = "first"
    blob = dump_tower(t)
    assert load_tower(blob, None).target_mode == "first"
    del blob["sniper"]
    blob["upgrades"] = ["wild_2", "filter_2"]
    old = load_tower(blob, None)
    assert old.target_mode == "strongest" and old.upgrades == ["filter_2"]


def test_dev_tools_table(monkeypatch):
    reset_catalog_for_tests()
    catalog().ensure()
    leaves = {lf.path: lf for lf in catalog().leaves("sniper")}
    reset_catalog_for_tests()
    assert {("cooldown_frames",), ("hybrid_shots",), ("hybrid_share",), ("kill_refund",)} <= set(leaves)
    assert all(leaves[("shot_dmg", f"t{i}")].hi > SNIPER_CONFIG["shot_dmg"][f"t{i}"] for i in range(6))
    monkeypatch.setitem(SNIPER_CONFIG["shot_dmg"], "t0", 300)
    assert "DMG 300" in " ".join(tower_tooltip_lines(Q, cost=5))


def test_copy_and_drawing():
    assert "Target strongest" in tower_tooltip_lines(Q, cost=5)
    pygame.init()
    game = Game(minimal_mode=True)
    r = Renderer(game)
    t, h = _tower(3, ["filter_1"]), _hybrid()
    h.x = 3
    crowd = [Enemy(game.path, "Drone", 30) for _ in range(3)]
    for i, e in enumerate(crowd):
        e.position_index = i * 4
    game.enemies, game.towers = crowd, [t, h]
    for tower in (t, h):
        tower.game = game
        tower.update(game.enemies, 10, game)
    game.open_inspector("tower", t)
    for f in (10, 15, 10 + shot_fx.SNIPE_FRAMES, 80):
        r.draw(f)
    assert any(n.size == 24 for n in r.swarm_fx.damage_numbers)
    row = {"tower": h, "damage": 1, "share": 1.0, "dps": 1.0, "kills": 0}
    assert any("3 shots every 3s" in line for line in damage_row_tooltip_lines(row, True))
