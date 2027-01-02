"""Hybrid scaling, exposed and safe placement, resistance, upgrades, and readouts."""
import random

import pygame
import pytest

from config import HYBRID_CONFIG
from core import hybrids
from core.checkpoint import restore_run, snapshot_run
from core.devtools import DevCatalog
from core.game import Game
from core.playtest import _find_tile_placement
from core.strategy_analyzer import StrategyAnalyzer
from models.assimilator import Assimilator
from models.enemy import Enemy
from models.tower import Tower
from ui import hybrid_view
from ui.renderer import Renderer
from ui.tooltips import tower_tooltip_lines

N, P, Q = "Neural Processor", "Plasma Capacitor", "Quantum Field Gen"
NAMES = list(hybrids.HYBRIDS)


@pytest.fixture
def game():
    random.seed(3)
    return Game(minimal_mode=True)


def _make(name, tier=3):
    a, b = hybrids.HYBRIDS[name][2]
    t = Tower.merge_towers(Tower(0, 0, a), Tower(0, 0, b))
    while t.merge_generation < tier:
        t = Tower.merge_towers(t, t)
    return t


def _pure(name, tier):
    t = Tower(0, 0, name)
    for _ in range(tier):
        t = Tower.merge_towers(t, t)
    return t


def _cell(game, exposed):
    return next((x, y) for y in range(game.height) for x in range(game.width)
                if game.grid[y][x] == "." and hybrids.beside_path(game.path, x, y) == exposed)


def _place(game, t, exposed):
    game.bench[0] = t
    assert game.economy.place_tower(*_cell(game, exposed), 0)
    return t


@pytest.mark.parametrize("name,stats", [
    ("Cortex Assimilator", (30, 1)), ("Thermal Plasma Core", (7, 2)), ("Thermal Router", (4, 1)),
    ("Neural Field Generator", (20, 3)), ("Quantum Burst Engine", (480, 120)),
])
def test_t1_is_unchanged_in_both_spots(game, name, stats):
    for exposed in (True, False):
        t = _place(game, _make(name, 1), exposed)
        assert (t.dmg, t.fire_rate) == stats
        assert hybrids.inspector_lines(t) == []


@pytest.mark.parametrize("name,t2,t3,safe", [
    ("Cortex Assimilator", 1.2, 1.5, 0.8), ("Thermal Plasma Core", 1.2, 1.5, 0.8),
    ("Thermal Router", 1.2, 1.5, 0.8), ("Neural Field Generator", 0.7, 0.9, 0.5),
    ("Quantum Burst Engine", 0.45, 0.5, 0.3),
])
def test_damage_follows_parent(game, name, t2, t3, safe):
    for tier, full in ((2, t2), (3, t3), (5, t3)):
        parent = _pure(hybrids.HYBRIDS[name][0], tier)
        t = _make(name, tier)
        assert t.hybrid_dmg == (round(parent.dmg * full), round(parent.dmg * safe))
        assert t.fire_rate == parent.fire_rate


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("upgrades", [[], ["wild_1"], ["wild_1", "switch_1"]])
def test_every_merge_raises_damage_in_both_states(game, name, upgrades):
    t = _make(name, 1)
    t.upgrades = list(upgrades)
    t._calculate_stats()
    for _ in range(7):
        nxt = Tower.merge_towers(t, t)
        for exposed in (True, False):
            assert hybrids.damage_in(nxt, exposed) > hybrids.damage_in(t, exposed)
        t = nxt


def test_low_dev_share_still_grows(game, monkeypatch):
    monkeypatch.setitem(HYBRID_CONFIG["quantum_burst"], "safe", {"t2": 0.0, "t3": 0.0})
    t = _make("Quantum Burst Engine", 1)
    assert hybrids.damage_in(Tower.merge_towers(t, t), False) > t.dmg


@pytest.mark.parametrize("name", ["Cortex Assimilator", "Quantum Burst Engine"])
def test_placement_picks_state_and_survives_save(game, name):
    hot, cold = _place(game, _make(name), True), _place(game, _make(name), False)
    assert hot.dmg == hot.hybrid_dmg[0] and cold.dmg == cold.hybrid_dmg[1]
    cold.update([], 1, game)
    assert cold.dmg == cold.hybrid_dmg[1]
    game.loot_bag[0] = "wild_1"
    assert game.economy.apply_upgrade_from_bench(cold, "wild_1", 0)
    assert cold.dmg == cold.hybrid_dmg[1] < cold.hybrid_dmg[0]
    want = [hot.dmg, cold.dmg]
    restore_run(game, snapshot_run(game))
    assert [t.dmg for t in game.towers] == want


def test_diagonal_is_safe():
    assert hybrids.beside_path([(2, 2)], 3, 2) and not hybrids.beside_path([(2, 2)], 3, 3)


def test_new_path_tile_exposes_a_safe_hybrid(game):
    tile = game.economy._straight_tile()
    spot = _find_tile_placement(game, tile)
    new = [tuple(c) for c in game._get_tile_path_cells(tile, *spot)]
    t = _make("Cortex Assimilator")
    game.economy._bind_tower(t)
    t.x, t.y = next((x + dx, y + dy) for x, y in new for dx, dy in hybrids.SIDES
                    if (x + dx, y + dy) not in new and not hybrids.beside_path(game.path, x + dx, y + dy))
    game.towers.append(t)
    hybrids.refresh(t)
    assert t.dmg == t.hybrid_dmg[1]
    game.place_map_tile(tile, *spot)
    assert t.dmg == t.hybrid_dmg[0]


def test_resistance_counts_once(game):
    t = _place(game, _make("Cortex Assimilator", 1), False)
    assert "neural_plasma" not in t.get_traits()
    e = Enemy(game.path)
    e.adapt_to_profile(StrategyAnalyzer().analyze(game, force=True))
    assert e.get_resistance(t.get_effective_traits()) == pytest.approx(0.925 * 0.91)
    e.resistances = {"hybrid": 0.5, "neural": 0.8, "plasma": 0.6}
    assert e.get_resistance(["hybrid", "neural", "plasma"]) == pytest.approx(0.3)


def test_parent_upgrades_without_synergy_or_emp(game):
    can = game.economy.can_apply_upgrade
    cortex = _make("Cortex Assimilator")
    assert can(cortex, "switch_1") and can(cortex, "charge_1") and not can(cortex, "resist_1")
    for name in NAMES:
        assert not can(_make(name), "charge_2")
    router = _make("Thermal Router")
    assert can(router, "resist_1") and can(router, "block_1") and not can(router, "block_2")
    burst = _make("Quantum Burst Engine")
    assert can(burst, "filter_1") and can(burst, "charge_1") and not can(burst, "wild_2")
    assert set(game.economy.get_upgrade_choices(cortex)) & {"switch_1", "switch_2", "charge_1"}
    before, rng = cortex.hybrid_dmg, cortex.range
    cortex.upgrades = ["switch_1"]
    cortex._calculate_stats()
    assert cortex.hybrid_dmg == tuple(int(d * 1.25) for d in before) and cortex.range == rng


def test_stack_cap_only_on_hybrids(game):
    def rate(t, stack):
        a = Assimilator(game.path)
        a.set_game_reference(game)
        a.latch_target, a.latch_target_type, a.stack_count = (t.x, t.y), "tower", stack
        return a._calculate_corruption_rate()
    h = _place(game, _make("Cortex Assimilator"), True)
    base = _place(game, Tower(0, 0, N), True)
    assert rate(h, 4) == pytest.approx(2 * rate(h, 1))
    assert rate(base, 4) == pytest.approx(5 * rate(base, 1))


def test_dev_tools_table():
    cat = DevCatalog()
    cat.ensure()
    paths = {lf.path for lf in cat.leaves("hybrids")}
    assert {("standard", "exposed", "t3"), ("quantum_burst", "safe", "t2"), ("stack_cap_mult",)} <= paths


def test_readouts(game, monkeypatch):
    pygame.init()
    r = Renderer(game)
    r.screen = pygame.Surface((1280, 720))
    r.update_dimensions()
    t = _make("Cortex Assimilator", 2)
    game.bench[0], game.bench[1] = t, _make("Cortex Assimilator", 2)
    game.gold = 500
    game.economy.select_for_merge(0, 1)
    game.economy.select_for_merge(1, 1)
    full, low = game.merge_preview.hybrid_dmg
    rows = [row[0] for row in hybrid_view.merge_rows(game.merge_preview)]
    assert str(full) in rows[1] and str(low) in rows[2]
    r.draw(10)
    assert r.layout.board_area().contains(hybrid_view.draw_merge(r))
    game.economy.cancel_merge()

    assert any("Exposed" in line for line in tower_tooltip_lines(t.base_type, tower=t))
    game.economy.select_for_merge(0, 1)
    for exposed in (True, False):
        cell = _cell(game, exposed)
        monkeypatch.setattr(pygame.mouse, "get_pos", lambda c=cell: r._tile_center(*c))
        state, rows = hybrid_view.ghost_rows(t, game.path, *cell)
        assert state == exposed and str(hybrids.damage_in(t, exposed)) in rows[0][0]
        r.draw(11)
        assert r.layout.board_area().contains(r._draw_hybrid_ghost())
    game.economy.cancel_merge()
    _place(game, t, False)
    assert r._tower_inspector_entries(t)[2][0].startswith("SAFE")
