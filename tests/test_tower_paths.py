"""T4 paths: choice, pause, inheritance, saves, and every path's behavior."""
import random

import pygame
import pytest

from core import scanner, sniper, tower_paths as tp
from core.checkpoint import restore_run, snapshot_run
from core.game import Game
from core.sim_clock import SimClock, tick_app
from models.assimilator import Assimilator
from models.enemy import Enemy
from models.tower import Tower
from ui import path_view
from ui.events import EventHandler
from ui.renderer import Renderer
from ui.tooltips import tower_tooltip_lines

N, P, T, R, Q, S = ("Neural Processor", "Plasma Capacitor", "Thermal Regulator", "Signal Router",
                    "Quantum Field Gen", "Interlink Scanner")
BIG = 10 ** 8


@pytest.fixture
def game():
    random.seed(3)
    g = Game(minimal_mode=True)
    g.gold = 1000
    return g


def pure(kind, tier=4, spec=None):
    t = Tower(0, 0, kind)
    for _ in range(tier):
        t = Tower.merge_towers(t, t)
    if spec:
        assert tp.assign(t, spec)
    return t


def merge(g, a, b):
    g.bench[0], g.bench[1] = a, b
    g.economy.select_for_merge(0, 1)
    g.economy.select_for_merge(1, 1)
    return g.economy.confirm_merge()


def arena(g, spec, tier=4):
    """A straight lane along row 5 with the tower at (2, 5) aiming east, or (5, 6) for a Router."""
    kind = tp.PATHS[spec].line if spec in tp.PATHS else spec
    g.path = [(x, 5) for x in range(3, g.width)]
    g.enemy_grid = [[[] for _ in range(g.width)] for _ in range(g.height)]
    g.enemies, g.towers = [], []
    t = pure(kind, tier, spec if spec in tp.PATHS else None)
    t.x, t.y = (5, 6) if kind == R else (2, 5)
    t.track_direction = 2 if kind == R else 1
    g.economy._bind_tower(t)
    g.towers.append(t)
    return t


def foe(g, x=5, y=5, hp=BIG, assim=False):
    lane = g.path if y == 5 else [(i, y) for i in range(3, g.width)]
    e = Assimilator(lane, 10) if assim else Enemy(lane, "Drone", 10)
    if assim:
        e.set_game_reference(g)
    e.position_index = x - 3
    e.health = e.max_health = hp
    g.enemies.append(e)
    g.enemy_grid[y][x].append(e)
    return e


def latch(g, e):
    e._perform_latch(e.get_position()[0], 4, "tower")
    e.assimilate_progress = 0.8
    return e


def fire(g, t, frame=100):
    t.cooldown = 0
    return t.update(g.enemies, frame, g)


def lost(e):
    return e.max_health - e.health


def test_every_line_has_three_paths():
    assert set(tp.LINES) == {N, P, T, R, Q, S}
    assert all(len(v) == 3 for v in tp.LINES.values())


def test_t4_merge_opens_choice_and_pauses(game):
    game.wave_manager.start_next_wave(0, forced=True)
    assert merge(game, pure(P, 3), pure(P, 3))
    assert [p.id for p in tp.options(game)] == ["scatter", "lance", "arc"]
    before = game.spawn_timer
    game.wave_manager.update_wave(5)
    assert game.spawn_timer == before
    assert not game.economy.can_place_tower_at(0, 0)
    assert tp.choose(game, 1) and not tp.is_open(game)
    assert game.bench[0].spec == "lance"
    game.wave_manager.update_wave(6)
    assert game.spawn_timer == before + 1


def test_sim_clock_holds_during_choice(game):
    class App:
        def __init__(self):
            self.game = game

        def rules(self):
            return type("R", (), {"sim_tick": True})()

        def update(self, f):
            pass
    merge(game, pure(N, 3), pure(N, 3))
    clock = SimClock()
    for _ in range(10):
        tick_app(App(), clock)
    assert clock.frame == 0


def test_auto_merge_stops_at_choice(game):
    game.auto_merge = True
    game.bench[0], game.bench[1] = pure(Q, 3), pure(Q, 3)
    game.economy.select_for_merge(0, 1)
    game.economy.select_for_merge(1, 1)
    assert game.economy.try_auto_merge()
    assert tp.is_open(game)
    game.wave_manager.start_next_wave(0, forced=True)
    assert not game.wave_active


def test_no_choice_below_t4_or_for_hybrids(game):
    assert merge(game, pure(N, 2), pure(N, 2)) and not tp.is_open(game)
    assert merge(game, pure(N, 3), pure(P, 3)) and not tp.is_open(game)
    assert not tp.assign(game.bench[0], "purge")


def test_t5_inherits_or_picks_survivor(game):
    assert merge(game, pure(P, 4, "arc"), pure(P, 4, "arc"))
    assert not tp.is_open(game) and game.bench[0].spec == "arc" and tp.capped(game.bench[0])
    assert merge(game, pure(P, 4, "arc"), pure(P, 4, "lance"))
    assert {p.id for p in tp.options(game)} == {"arc", "lance"}


def test_saves_keep_path_and_pending_choice(game):
    merge(game, pure(T, 3), pure(T, 3))
    game.towers.append(pure(S, 5, "warden"))
    snap = snapshot_run(game)
    g2 = Game(minimal_mode=True)
    restore_run(g2, snap)
    assert g2.towers[0].spec == "warden" and tp.is_open(g2)
    tp.choose(g2, 0)
    g3 = Game(minimal_mode=True)
    restore_run(g3, snapshot_run(g2))
    assert g3.bench[0].spec == "blowtorch" and g3.bench[0].dmg == g2.bench[0].dmg


@pytest.mark.parametrize("spec", list(tp.PATHS))
@pytest.mark.parametrize("tier", [4, 5])
def test_every_path_acts(game, spec, tier):
    t = arena(game, spec, tier)
    a, b = foe(game, 5), foe(game, 6, assim=True)
    fire(game, t)
    assert lost(a) or lost(b) or "mark" in a.debuffs or "mark" in b.debuffs


def test_scatter_and_lance(game):
    base = pure(P).dmg
    t = arena(game, "scatter")
    es = [foe(game, 3 + i % 4) for i in range(8)]
    fire(game, t)
    assert [lost(e) for e in es].count(round(base * 0.6)) == 6
    t = arena(game, "scatter", 5)
    es = [foe(game, 3 + i % 4) for i in range(8)]
    fire(game, t)
    assert all(lost(e) for e in es)
    t = arena(game, "lance")
    e = foe(game)
    fire(game, t)
    assert lost(e) == 2 * round(base * 1.7)


def test_arc(game):
    t = arena(game, "arc")
    assert t.range == pure(P).range - 2
    for _ in range(3):
        foe(game, 2 + t.range)
    far = foe(game, 4 + t.range)
    fire(game, t)
    assert lost(far) == int(t.dmg * 0.5)
    t = arena(game, "arc", 5)
    for _ in range(3):
        foe(game, 2 + t.range)
    far = foe(game, 4 + t.range)
    fire(game, t)
    assert lost(far) == int(t.dmg * 0.75) and "stun" in far.debuffs


def test_neural_paths(game):
    t = arena(game, "overload")
    e = foe(game)
    fire(game, t, 100)
    fire(game, t, 420)
    assert lost(e) == t.dmg + t.dmg * 5
    t = arena(game, "hot_swap")
    e = foe(game)
    fire(game, t, 100)
    e.health = 1
    fire(game, t, 300)
    foe(game)
    fire(game, t, 301)
    assert t.beam_lock["start"] == 201
    t = arena(game, "purge")
    foe(game, 7)
    a = latch(game, foe(game, 4, assim=True))
    fire(game, t)
    assert lost(a) == t.dmg * 3
    t = arena(game, "purge", 5)
    a, b = latch(game, foe(game, 4, hp=1, assim=True)), latch(game, foe(game, 4, assim=True))
    a.position_index = 3
    fire(game, t)
    assert not a.alive and b.assimilate_progress == pytest.approx(0.3)


def test_thermal_and_router_paths(game):
    t = arena(game, "blowtorch")
    a, b = foe(game, 3), foe(game, 4)
    fire(game, t)
    assert lost(a) == int(t.dmg * 2.5) and lost(b) == t.dmg
    t = arena(game, "fan")
    side = foe(game, 4, 6)
    fire(game, t)
    assert lost(side) and (4, 6) in t.hit_tiles(game.width, game.height)
    t = arena(game, "firewall", 5)
    a = latch(game, foe(game, assim=True))
    fire(game, t)
    assert a.debuffs["slow"]["amount"] == 40 and a.assimilate_progress < 0.8
    t = arena(game, "overclock", 5)
    assert t.chain_reach() == pure(R, 5).chain_reach() - 3
    a = foe(game, 5)
    fire(game, t)
    assert lost(a) == int(t.dmg * 3.5)
    assert pure(R, 4, "broadcast").chain_reach() == pure(R).chain_reach() + 5
    t = arena(game, "choke")
    a = foe(game, 5)
    fire(game, t)
    assert a.debuffs["slow"]["amount"] == 35


def test_quantum_paths(game):
    t = arena(game, "executioner", 5)
    assert t.dmg == int(26000 * 1.8) and t.fire_rate == 180
    foe(game, 4, hp=1000)
    b = foe(game, 5, hp=500)
    fire(game, t)
    assert not b.alive
    assert sniper.tower_profile(pure(Q, 4, "volley"))["shots"] == 4
    t = arena(game, "sentinel")
    foe(game, 4)
    a = foe(game, 5, hp=BIG // 2, assim=True)
    fire(game, t)
    assert lost(a) and a.is_jammed()
    for _ in range(80):
        a.move()
    assert not a.is_jammed()
    t = arena(game, "sentinel", 5)
    a = latch(game, foe(game, assim=True))
    fire(game, t)
    assert not a.is_latched and a.is_jammed()


def test_scanner_paths(game):
    p = scanner.tower_profile(pure(S, 5, "lock_on"))
    assert (p["targets"], p["pct"], p["strip"]) == (1, 100, 1.0)
    p = scanner.tower_profile(pure(S, 4, "sweep"))
    assert (p["targets"], p["pct"], p["slow"]) == (12, 20, 0)
    t = arena(game, "warden", 5)
    a = latch(game, foe(game, assim=True))
    fire(game, t)
    assert not a.is_latched and a.debuffs["slow"]["amount"] == 45


def test_menu_click_and_readouts(game):
    pygame.init()
    r = Renderer(game)
    r.screen = pygame.Surface((1280, 720))
    r.update_dimensions()
    h = EventHandler(game, r)
    merge(game, pure(P, 3), pure(P, 3))
    r.draw(10)
    pos = path_view.card_rects(r.layout, 3)[1].center
    h.process_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1), 10)
    t = game.bench[0]
    assert t.spec == "lance"
    assert "Path: Lance" in tower_tooltip_lines(P, tower=t)
    assert "Lance" in path_view.bench_name(t, "")
    assert any(e[0] == "Path: Lance" for e in r._tower_inspector_entries(t))
    cell = next((x, y) for y in range(game.height) for x in range(game.width) if game.grid[y][x] == ".")
    assert game.economy.place_tower(*cell, 0)
    game.inspector_mode, game.inspector_tower = "tower", t
    r.draw(11)
