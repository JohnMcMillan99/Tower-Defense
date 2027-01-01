"""Interlink Scanner marks and the Signal Router chain."""
import json
import random
from types import SimpleNamespace

import pygame
import pytest

from config import SCANNER_CONFIG, TOWER_CONFIG
from core import scanner
from core.checkpoint import dump_tower, load_tower, restore_run, snapshot_run
from core.game import Game
from core.run_setup import RunSetup
from core.strategy_analyzer import StrategyAnalyzer, lineage_scores, tuning_from_profile
from core.swarm_spawn import resolve_shop_lineages
from data.units import UNIT_TYPES
from data.upgrades import UPGRADE_DEFS
from models.assimilator import Assimilator
from models.enemy import Enemy
from models.tower import Tower

NAME = "Interlink Scanner"
PATH = [(x, 5) for x in range(6)] + [(5, y) for y in range(6, 12)]


@pytest.fixture
def game():
    random.seed(3)
    return Game(minimal_mode=True, run_setup=RunSetup(seed=7, directive_name="PowerSort"))


def make(tier=0, kind=NAME, x=0, y=0):
    t = Tower(x, y, kind)
    if tier:
        t.merge_generation = tier
        t.parents = [kind, kind]
        t._calculate_stats()
    return t


def field(*enemies):
    grid = [[[] for _ in range(12)] for _ in range(12)]
    for e in enemies:
        x, y = e.get_position()
        grid[y][x].append(e)
    return SimpleNamespace(enemy_grid=grid, enemies=list(enemies), towers=[], path=PATH)


def enemy(i, hp=1000, cls=Enemy):
    e = cls(PATH, wave_num=1)
    e.position_index = i
    e.health = e.max_health = hp
    return e


def mark(e, tier, source=None):
    return scanner.apply_mark(e, scanner.scanner_profile(tier), source)


def hit(e, tags=("neural",), dmg=100):
    before = e.health
    e.take_damage(dmg, set(tags))
    return before - e.health


def tuned():
    a = enemy(1, hp=10000, cls=Assimilator)
    a.attuned, a.tuned_tag, a.tuned_resist = True, "neural", 0.4
    return a


def test_shop_merge_and_no_hybrids(game):
    seen = {}
    for _ in range(40):
        game.economy.generate_shop(clear_existing=True)
        seen.update({c["type"]: c["cost"] for c in game.shop})
    assert seen[NAME] == 4
    for i in (0, 1):
        game.shop[0] = {"type": NAME, "cost": 4}
        assert game.economy.move_to_bench(0)
    game.economy.select_for_merge(0)
    game.economy.select_for_merge(1)
    assert game.economy.confirm_merge()
    merged = next(t for t in game.bench if t)
    assert (merged.base_type, merged.merge_generation, merged.get_merge_type()) == (NAME, 1, "pure")
    assert not merged.can_be_latched()
    for u in UNIT_TYPES:
        if u["name"] != NAME:
            assert not Tower.can_merge(make(), make(kind=u["name"]))
    assert resolve_shop_lineages([NAME]) == [NAME]


def test_ladder_is_cumulative_with_fixed_pulse():
    rows = [scanner.scanner_profile(t) for t in range(7)]
    assert [r["pct"] for r in rows[:3]] == [20, 25, 30]
    assert [bool(r["strip"]) for r in rows] == [False, False] + [True] * 5
    assert [r["jam"] for r in rows] == [False] * 3 + [True] * 4
    assert [r["slow"] for r in rows] == [0] * 4 + [25] * 3
    assert rows[6]["targets"] == rows[5]["targets"]
    for t in range(6):
        s = make(t)
        assert (s.dmg, s.fire_rate, s.range) == (0, SCANNER_CONFIG["pulse_frames"], rows[t]["range"])


def test_pulse_marks_without_damage_and_prefers_unmarked():
    s = make(0, x=2, y=4)
    a, b = enemy(1), enemy(3)
    g = field(a, b)
    s.update(g.enemies, 0, g)
    assert scanner.active_mark(b) and not scanner.active_mark(a)
    assert a.health == b.health == 1000 and s.heat == 0
    for f in range(1, SCANNER_CONFIG["pulse_frames"]):
        s.update(g.enemies, f, g)
    assert not scanner.active_mark(a)
    s.update(g.enemies, 999, g)
    assert scanner.active_mark(a) and s.last_shot_frame == 999


def test_one_mark_highest_tier_wins():
    e = enemy(0)
    mark(e, 2)
    for _ in range(10):
        e.move()
    left = scanner.active_mark(e)["frames_left"]
    assert not mark(e, 1)
    assert scanner.active_mark(e)["frames_left"] == left
    assert mark(e, 2) and scanner.active_mark(e)["frames_left"] == SCANNER_CONFIG["mark_frames"]
    assert mark(e, 3) and hit(e) == 130
    for _ in range(SCANNER_CONFIG["mark_frames"]):
        e.tick_mark()
    assert not scanner.active_mark(e) and hit(e) == 100


def test_weakness_does_not_stack_and_strip_halves_resist():
    a = tuned()
    mark(a, 1)
    assert hit(a, ("plasma",)) == 150
    assert hit(a) == 75  # 0.6 * 1.25
    mark(a, 2)
    assert hit(a) == 104  # 0.8 * 1.3
    e = enemy(0)
    e.resistances = {"hybrid": 0.6}
    mark(e, 2)
    assert hit(e, ("hybrid",)) == 104


def test_bonus_goes_to_scanner_and_not_to_retune():
    s, n = make(1), make(kind="Neural Processor")
    a = tuned()
    mark(a, 1, s)
    n._damage_enemy(a, 100, {"neural"})
    assert (n.damage_dealt_this_wave, s.damage_dealt_this_wave) == (60, 15)
    assert a.lineage_damage["neural"] == 60


def test_jam_blocks_latch_delays_retune_and_expires():
    a = tuned()
    mark(a, 3)
    assert a.is_jammed() and not a.latch_to(0, 0, "tower", None)
    a._record_lineage_damage({"plasma"}, 1500)
    assert a.tuned_tag == "neural"
    for _ in range(100):
        a.tick_mark()
    mark(a, 3)  # a refresh cannot hold the jam open
    for _ in range(60):
        a.tick_mark()
    assert scanner.active_mark(a) and not a.is_jammed()
    mark(a, 3)
    assert not a.is_jammed()
    a._record_lineage_damage({"plasma"}, 1)
    assert a.tuned_tag == "plasma"
    for _ in range(SCANNER_CONFIG["jam_immune_frames"]):
        a.tick_mark()
    mark(a, 3)
    assert a.is_jammed()


def test_jam_leaves_existing_latch_and_ticks_while_latched(game):
    a = enemy(0, cls=Assimilator)
    a._perform_latch(0, 0, "tower")
    mark(a, 3)
    assert a.is_latched
    for _ in range(SCANNER_CONFIG["mark_frames"]):
        a.move()
    assert not scanner.active_mark(a)


def test_slow_from_t4_keeps_strongest():
    e = enemy(0)
    mark(e, 3)
    assert "slow" not in e.debuffs
    mark(e, 4)
    assert e.debuffs["slow"]["amount"] == 25
    e.apply_debuff("slow", 40, 10)
    mark(e, 4)
    assert e.debuffs["slow"]["amount"] == 40


def test_scanner_is_outside_lineage_scoring(game):
    game.towers = [make(5), make(1, "Plasma Capacitor")]
    profile = StrategyAnalyzer().analyze(game, force=True)
    assert list(lineage_scores(profile)) == ["plasma"]
    assert tuning_from_profile(profile)[0] == "plasma"


def test_only_scanner_upgrades_apply(game):
    s = make()
    assert {u for u in UPGRADE_DEFS if game.economy.can_apply_upgrade(s, u)} == {"resist_2", "scan_1"}
    assert set(game.economy.get_upgrade_choices(s)) == {"resist_2", "scan_1"}
    assert not game.economy.can_apply_upgrade(make(kind="Thermal Regulator"), "resist_2")
    s.upgrades = ["resist_2", "scan_1"]
    s._calculate_stats()
    base, up = scanner.scanner_profile(0), scanner.scanner_profile(0, s.upgrades)
    assert up["frames"] == base["frames"] + 80 and up["targets"] == base["targets"] + 1
    assert (s.dmg, s.range) == (0, base["range"])


def free_cell(game):
    for x, y in game.path:
        for d, (dx, dy) in enumerate(Tower.AIM_DELTAS):
            cx, cy = x - dx, y - dy
            if game.economy.can_place_tower_at(cx, cy):
                return cx, cy, d


def test_save_round_trip_and_old_throttle(game):
    x, y, _ = free_cell(game)
    s = make(3)
    s.upgrades, s.target_mode = ["scan_1"], "strongest"
    game.bench[0] = s
    assert game.economy.place_tower(x, y, 0)
    game.bench[1] = make(1)
    other = Game(minimal_mode=True)
    restore_run(other, json.loads(json.dumps(snapshot_run(game))))
    t = other.towers[0]
    assert (t.base_type, t.fire_type, t.merge_generation, t.upgrades, t.target_mode) == (NAME, "Scan", 3, ["scan_1"], "strongest")
    assert t.range == scanner.scanner_profile(3)["range"]
    assert other.bench[1].base_type == NAME
    blob = dump_tower(make(kind="Thermal Regulator"))
    blob["upgrades"] = ["resist_2"]
    assert load_tower(blob, game).upgrades == ["resist_1"]


def test_dev_tools_expose_and_apply_live(game):
    from core.devtools import DevCatalog
    cat = DevCatalog()
    cat.ensure()
    paths = {leaf.path for leaf in cat.leaves("scanner")}
    for key in ("pulse_frames", "mark_frames", "strip_share", "jam_immune_frames", "jam_retune_mult", "slow_pct", "slow_tier"):
        assert (key,) in paths
    for key in ("range", "targets", "mark_pct"):
        assert (key, "t4") in paths
    assert ("router_chain_base",) in {leaf.path for leaf in cat.leaves("tower_roles")}
    assert any(leaf.path[0] == NAME for leaf in cat.leaves("shop"))
    try:
        cat.set("scanner", ("range", "t0"), 5)
        cat.set("scanner", ("slow_tier",), 0)
        s, e = make(0, x=0, y=1), enemy(1)
        g = field(e)
        s.update(g.enemies, 0, g)
        assert s.range == 5 and "slow" in e.debuffs
    finally:
        cat.reset_table("scanner")
    assert SCANNER_CONFIG["slow_tier"] == 4


def test_router_chain_follows_bends_both_ways():
    r = make(kind="Signal Router", x=6, y=6)
    r.track_direction = 0  # W onto (5, 6), index 6
    crowd = [enemy(i) for i in range(3, 10)]
    g = field(*crowd)
    r.update(g.enemies, 1, g)
    assert [e.position_index for e in crowd if e.health < 1000] == [4, 5, 6, 7, 8]
    assert all(not e.debuffs for e in crowd)
    tiles = r.hit_tiles(12, 12, path=PATH)
    assert tiles[0] == (5, 6) and set(tiles) == set(PATH[4:9])
    assert [scanner.chain_reach(t) for t in range(7)] == [2, 3, 4, 5, 6, 7, 7]
    assert "router_slow_pct" not in TOWER_CONFIG


def test_coverage_goals(monkeypatch):
    from config import RUN_FLOW_CONFIG
    from tools.scanner_coverage import coverage
    monkeypatch.setitem(RUN_FLOW_CONFIG, "victory_waves", 80)
    assert 0.18 <= coverage(0, runs=2, waves=(17, 24)) <= 0.33
    assert coverage(4, runs=2, waves=(17, 24)) >= 0.93


def test_ui_surfaces(game, monkeypatch):
    from ui.damage_panel import damage_snapshot
    from ui.glyphs import get_glyph
    from ui.renderer import Renderer
    from ui.tooltips import damage_row_tooltip_lines, tower_tooltip_lines
    pygame.init()
    r = Renderer(game)
    red, green, blue = r.tower_colors[NAME]
    assert red > 200 and green < 80 and blue < 80
    assert pygame.image.tostring(get_glyph(NAME), "RGB") != pygame.image.tostring(get_glyph("?"), "RGB")
    assert "+20% taken" in " ".join(tower_tooltip_lines(NAME, cost=4))
    x, y, d = free_cell(game)
    s = make(4)
    game.bench[0] = s
    game.economy.place_tower(x, y, 0)
    text = " ".join(e[0] for e in r._tower_inspector_entries(s))
    for part in ("+30% taken", "Strip", "Jam", "Slow 25%"):
        assert part in text
    assert "Heat" not in text and "D:0" not in text
    s.damage_dealt_last_wave = 500
    row = damage_snapshot(game)["rows"][0]
    assert "bonus dmg" in " ".join(damage_row_tooltip_lines(row, False))
    e = Enemy(game.path, "Drone", 1)
    mark(e, 4)
    game.enemies.append(e)
    assert r.live_debuff_marks(e) == ["slow", "mark"]
    s.last_shot_style, s.last_shot_frame, s.last_shot_targets = "scan_pulse", 95, [game.path[0]]
    x2, y2, d2 = free_cell(game)
    router = make(2, "Signal Router")
    router.track_direction = d2
    game.bench[0] = router
    game.economy.place_tower(x2, y2, 0)
    router.last_shot_style, router.last_shot_frame, router.last_chain_frame = "tile_pulse", 98, 98
    router.last_shot_target = router.hit_tiles(game.width, game.height)[0]
    game.bench[0] = make(2)
    game.selected_tower = 0
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: r._tile_center(*game.path[0]))
    for mode, target in (("tower", s), ("tower", router), ("enemy", e), ("stats", None)):
        game.open_inspector(mode, target)
        r.draw(100)
