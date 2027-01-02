"""Capped Neural ramp, per-tier range and damage, and old saves."""
from types import SimpleNamespace

import pygame
import pytest

from config import RAMP_CONFIG
from core import neural
from core.checkpoint import load_tower
from core.devtools import DevCatalog
from core.game import Game
from core.scanner import chain_reach, scanner_profile
from data.loader import DataLoader
from models.enemy import Enemy
from models.tower import Tower
from ui.renderer import Renderer
from ui.tooltips import tower_tooltip_lines

N, P, T, R, Q = "Neural Processor", "Plasma Capacitor", "Thermal Regulator", "Signal Router", "Quantum Field Gen"
PATH = [(x, 5) for x in range(20)]


@pytest.fixture(autouse=True)
def _loader():
    Tower.set_data_loader(DataLoader())
    Tower.default_target_mode = "first"
    yield
    Tower._data_loader = None


def _tower(kind=N, tier=0):
    t = Tower(5, 4, kind)
    if tier:
        t.merge_generation, t.parents = tier, [kind, kind]
    t._calculate_stats()
    return t


def _enemy(at=5, hp=10**9):
    e = Enemy(PATH, "Drone", 1)
    e.health = e.max_health = hp
    e.position_index = at
    return e


def _field(*enemies):
    return SimpleNamespace(enemies=list(enemies), enemy_grid=[[[] for _ in range(20)] for _ in range(10)])


def _tick(t, g, frame):
    for row in g.enemy_grid:
        for cell in row:
            cell.clear()
    for e in g.enemies:
        x, y = e.get_position()
        g.enemy_grid[y][x].append(e)
    t.cooldown = 0
    return t.update(g.enemies, frame, g)


def _mult(t):
    return next(iter(t.beam_targets.values()))[0]


def test_ramp_is_linear_and_caps_at_five_seconds():
    t, e = _tower(), _enemy()
    g = _field(e)
    for frame, want in ((0, 1.0), (50, 1.5), (100, 2.0), (200, 3.0), (900, 3.0)):
        before = e.health
        _tick(t, g, frame)
        assert _mult(t) == pytest.approx(want)
        assert before - e.health == int(14 * want)
    assert t.last_shot_ramp == 1.0


def test_beam_holds_target_and_resets_on_kill():
    t, a, b = _tower(), _enemy(5), _enemy(4)
    g = _field(a, b)
    _tick(t, g, 0)
    b.position_index = 6
    assert _tick(t, g, 100)[0] is a
    a.health = 1
    assert _tick(t, g, 110) == (a, True)
    assert _tick(t, g, 112)[0] is b and _mult(t) == 1.0


def test_grace_window():
    t, a, b = _tower(), _enemy(5), _enemy(4)
    g = _field(a, b)
    _tick(t, g, 0)
    a.position_index = 15
    assert _tick(t, g, 50) is None and not t.beam_targets
    a.position_index = 5
    assert _tick(t, g, 70)[0] is a and _mult(t) == pytest.approx(1.7)
    a.position_index = 15
    _tick(t, g, 80)
    assert _tick(t, g, 101)[0] is b and _mult(t) == 1.0


def test_mode_change_and_latch_reset():
    t, g = _tower(), _field(_enemy())
    _tick(t, g, 0)
    t.set_target_mode("first")
    _tick(t, g, 100)
    assert _mult(t) == 2.0
    t.cycle_target_mode()
    _tick(t, g, 110)
    assert _mult(t) == 1.0
    leech = _enemy(15)
    leech.is_latched, leech.latch_target = True, (5, 4)
    g.enemies.append(leech)
    _tick(t, g, 150)
    g.enemies.remove(leech)
    _tick(t, g, 160)
    assert _mult(t) == 1.0


def test_tables():
    tiers = range(6)
    assert [_tower(N, i).range for i in tiers] == [3, 3, 4, 5, 6, 7]
    assert [_tower(P, i).range for i in tiers] == [2, 3, 3, 4, 5, 6]
    assert [_tower(T, i).range for i in tiers] == [4, 5, 6, 7, 8, 10]
    assert [chain_reach(i) for i in tiers] == [2, 3, 3, 4, 5, 6]
    assert [scanner_profile(i)["range"] for i in tiers] == [3, 3, 4, 5, 8, 9]
    assert [_tower(N, i).dmg for i in tiers] == [14, 66, 151, 378, 564, 816]
    assert [_tower(P, i).dmg for i in tiers] == [10, 40, 94, 244, 320, 456]
    assert _tower(R, 2).dmg == 61 and _tower(T, 1).dmg == 12
    assert _tower(N, 7).range == 7


@pytest.mark.parametrize("a,b,rng,dmg", [(N, P, 3, 30), (T, P, 4, 7), (T, R, 5, 4), (N, Q, 51, 20)])
def test_hybrids(a, b, rng, dmg):
    h = Tower.merge_towers(_tower(a), _tower(b))
    assert (h.range, h.dmg) == (rng, dmg)


def test_old_save_gets_new_stats():
    blob = {"x": 1, "y": 1, "base_type": N, "parents": [N, N], "merge_generation": 1,
            "upgrades": ["switch_1"], "target_mode": "last"}
    t = load_tower(blob, None)
    assert (t.range, t.dmg, t.target_mode) == (4, int(int(66 * 1.25) * 1.1), "last")
    h = load_tower({"base_type": "Neural Field Generator", "parents": [N, Q], "merge_generation": 1}, None)
    assert h.dmg == 20 and h.beam_lock is None


def test_dev_tools():
    cat = DevCatalog()
    cat.ensure()
    assert {("start_mult",), ("cap_mult",), ("ramp_frames",), ("grace_frames",)} <= {lf.path for lf in cat.leaves("ramp")}
    assert len(cat.leaves("tower_range")) == 42 and len(cat.leaves("tier_damage")) == 18
    try:
        cat.set("ramp", ("cap_mult",), 5.0)
        cat.set("tower_range", ("neural", "t0"), 6)
        cat.set("tier_damage", ("neural", "t0"), 2.0)
        assert neural.multiplier(200) == 5.0
        assert (_tower().range, _tower().dmg) == (6, 12)
        assert "DMG 12   Range 6" in " ".join(tower_tooltip_lines(N, cost=3))
    finally:
        cat.reset_all()
    assert RAMP_CONFIG["cap_mult"] == 3.0


def test_beam_draws_across_the_ramp():
    pygame.init()
    game = Game(minimal_mode=True)
    r = Renderer(game)
    x, y = game.path[3]
    t = Tower(x, y, N)
    e = Enemy(game.path, "Drone", 40)
    e.position_index = 4
    game.towers, game.enemies = [t], [e]
    game.enemy_grid[game.path[4][1]][game.path[4][0]].append(e)
    game.open_inspector("tower", t)
    for f in (10, 110, 260):
        _ = t.update(game.enemies, f, game)
        t.cooldown = 0
        r.draw(f)
    assert "Now x3.0" in neural.inspector_lines(t)
