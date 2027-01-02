"""Shared pair traits on T4+ path towers."""
import random

import pygame
import pytest

from core import path_traits as tr, tower_paths as tp
from core.game import Game
from tests.test_tower_paths import N, P, Q, S, arena, fire, foe, latch, lost, merge, pure
from ui import path_view
from ui.renderer import Renderer
from ui.tooltips import tower_tooltip_lines


@pytest.fixture
def game():
    random.seed(3)
    g = Game(minimal_mode=True)
    g.gold = 1000
    return g


def add(g, spec, x=2, y=6):
    t = pure(tp.PATHS[spec].line, 4, spec)
    t.x, t.y = x, y
    g.economy._bind_tower(t)
    g.towers.append(t)
    return t


def test_each_line_covers_every_trait():
    for ids in tp.LINES.values():
        assert sorted(tp.PATHS[i].trait for i in ids) == sorted(tr.TRAITS)


def test_pairs_count_placed_towers_and_cap(game):
    arena(game, "lance")
    game.bench[0] = pure(Q, 4, "executioner")
    assert not tr.active(game, "siege")
    add(game, "executioner")
    add(game, "overload")
    assert tr.active(game, "siege") and tr.shown(game) == [("siege", 2)]


def test_siege(game):
    t = arena(game, "lance")
    e = foe(game)
    assert tr.before_hit(t, e, 100) == 100
    n = add(game, "overload")
    assert tr.before_hit(t, e, 100) == 100
    assert tr.before_hit(t, e, 100) == 100
    fire(game, n, 200)
    assert n.beam_lock["start"] == 100
    assert tr.before_hit(n, e, 100) == 125
    game.current_frame = 1000
    assert tr.before_hit(t, e, 100) == 100


def test_swarm(game):
    t = arena(game, "scatter")
    a = foe(game, 4, hp=1000)
    others = [foe(game, 5, hp=1000) for _ in range(5)]
    t._damage_enemy(a, 5000, None)
    assert not any(lost(e) for e in others)
    add(game, "fan")
    t._damage_enemy(foe(game, 4, hp=1000), 5000, None)
    assert sorted(lost(e) for e in others) == [0, 0, 150, 150, 150]


def test_swarm_blast_from_marked_kill(game):
    s = arena(game, "sweep")
    add(game, "fan")
    a, b = foe(game, 4, hp=1000), foe(game, 5, hp=1000)
    fire(game, s)
    killer = pure(P, 1)
    game.economy._bind_tower(killer)
    assert killer._damage_enemy(a, 5000, None)
    assert lost(b) > 0


def test_traits_in_real_waves():
    from tools import path_balance as b
    assert b.real_wave(1, 30, ("overload", "lance"), 4)["bonus"] > 0
    assert b.real_wave(1, 30, ("overload", "lance"), 4, on=False)["bonus"] == 0
    r = b.real_wave(1, 30, ("scatter", "hot_swap"), 4, support=(N, P))
    assert 0 < r["blast"] < 0.3 * r["dmg"]
    assert tr.PAIR == 2


def test_guard(game):
    arena(game, "purge")
    a = latch(game, foe(game, 4, assim=True))
    solo = a._calculate_corruption_rate()
    add(game, "sentinel")
    add(game, "warden")
    assert a._calculate_corruption_rate() == pytest.approx(solo * 0.6)
    assert tr.soak_mult(game, (30, 30)) == 1.0


@pytest.mark.parametrize("size", [(1280, 720), (1600, 900)])
def test_traits_visible(game, size):
    pygame.init()
    r = Renderer(game)
    r.screen = pygame.Surface(size)
    r.update_dimensions()
    assert path_view.tracker_rect(r) is None
    cells = [(x, y) for y in range(game.height) for x in range(game.width) if game.grid[y][x] == "."]
    for c, (k, s) in zip(cells, [(P, "lance"), (N, "overload"), (S, "warden")]):
        game.bench[0] = pure(k, 4, s)
        game.economy.place_tower(*c, 0)
    t = game.towers[0]
    assert "Trait: Siege 2/2 active" in [e[0] for e in r._tower_inspector_entries(t)]
    assert "Siege 2/2 active" in path_view.tracker_tooltip(r, path_view.tracker_rect(r).center)
    r.draw(5)
    game.bench[0] = pure(Q, 4, "volley")
    assert any("Swarm" in line for line in tower_tooltip_lines(Q, tower=game.bench[0]))
    merge(game, pure(P, 3), pure(P, 3))
    r.draw(6)
