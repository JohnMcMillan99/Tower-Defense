"""Headless playtest harness: repeatable bot runs and baseline reports.

This does not change live combat, gold, or HP. It drives Game the same way
the desktop loop does: shop, place, merge, loot, then 60 FPS wave ticks.
"""
from __future__ import annotations

import random
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence

from config import ECONOMY_CONFIG, RUN_FLOW_CONFIG, WAVE_CONFIG
from core.economy import _is_tile_slot, _is_upgrade_slot
from core.game import Game
from core.run_setup import RunSetup
from core.sort_directives import list_directives
from models.tower import Tower

FPS = 60
DEFAULT_SEEDS = (1, 7, 42)
DEFAULT_STRATEGIES = ("idle", "greedy", "merge")
DEFAULT_DIRECTIVE = "PowerSort"


@dataclass
class RunReport:
    seed: int
    directive: str
    strategy: str
    outcome: str
    wave: int
    frames: int
    seconds: float
    gold: int
    lives: int
    leaks: int
    buys: int
    rerolls: int
    merges: int
    egrems: int
    towers_placed: int
    tiles_placed: int
    upgrades_applied: int
    loot_misses: int
    latch_sticks: int
    latch_soaks: int
    latch_unlatches: int
    intel: int
    path_len: int
    tower_types: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def _seed_run(seed: int) -> None:
    random.seed(int(seed))


def _empty_cells_near_path(game: Game) -> List[tuple]:
    occupied = {(t.x, t.y) for t in game.towers}
    cells = []
    seen = set()
    for px, py in game.path:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            x, y = px + dx, py + dy
            if (x, y) in seen:
                continue
            seen.add((x, y))
            if not (0 <= x < game.width and 0 <= y < game.height):
                continue
            if game.grid[y][x] != "." or (x, y) in occupied:
                continue
            cells.append((x, y))
    if cells:
        return cells
    for y in range(game.height):
        for x in range(game.width):
            if game.grid[y][x] == "." and (x, y) not in occupied:
                cells.append((x, y))
    return cells


def _find_tile_placement(game: Game, tile: dict) -> Optional[tuple]:
    if not game.path:
        return None
    ex, ey = game.path[-1]
    for rot in range(4):
        for radius in range(0, 4):
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    gx, gy = ex + dx, ey + dy
                    if game.can_place_tile(tile, gx, gy, rot):
                        return gx, gy, rot
    return None


def _bench_indices(game: Game) -> List[int]:
    return [i for i, tower in enumerate(game.bench) if tower is not None]


def _shop_cards(game: Game) -> List[tuple]:
    cards = []
    for i, card in enumerate(game.shop):
        if card:
            cards.append((i, card))
    return cards


class PlayBot:
    """Simple legal-action bot. Strategies change buy / merge / loot choices."""

    def __init__(self, strategy: str):
        if strategy not in DEFAULT_STRATEGIES:
            raise ValueError(f"unknown strategy: {strategy}")
        self.strategy = strategy
        self.buys = 0
        self.rerolls = 0
        self.merges = 0
        self.egrems = 0
        self.towers_placed = 0
        self.tiles_placed = 0
        self.upgrades_applied = 0

    def act(self, game: Game) -> None:
        if game.game_over:
            return
        self._pick_milestone_draft(game)
        from core import tower_paths
        while tower_paths.choose(game, 0):
            pass
        if self.strategy == "idle":
            return
        self._spend_loot(game)
        if self.strategy == "merge":
            self._buy_hold_merge(game)
        else:
            self._buy_and_place(game)
        self._spend_loot(game)

    def _buy_and_place(self, game: Game) -> None:
        eco = game.economy
        guard = 0
        while guard < 12:
            guard += 1
            placed = self._place_bench(game)
            bought = self._buy_one(game)
            if not placed and not bought:
                if self._should_reroll(game) and eco.reroll_shop():
                    self.rerolls += 1
                    continue
                break

    def _buy_hold_merge(self, game: Game) -> None:
        """Keep towers on the bench long enough to merge, then place leftovers."""
        eco = game.economy
        guard = 0
        while guard < 12:
            guard += 1
            bought = self._buy_one(game)
            self._merge_bench(game)
            if bought:
                continue
            if self._should_reroll(game) and eco.reroll_shop():
                self.rerolls += 1
                continue
            break
        self._merge_bench(game)
        if self._find_merge_pair(game) is None:
            self._place_bench(game)

    def _buy_one(self, game: Game) -> bool:
        if None not in game.bench:
            return False
        cards = _shop_cards(game)
        affordable = [(i, c) for i, c in cards if game.gold >= int(c.get("cost", 0))]
        if not affordable:
            return False
        if self.strategy == "merge":
            affordable.sort(key=lambda item: (int(item[1].get("cost", 0)), item[1].get("type", "")))
        else:
            affordable.sort(key=lambda item: (int(item[1].get("cost", 0)), item[1].get("type", "")))
        idx, _card = affordable[0]
        if game.economy.move_to_bench(idx):
            self.buys += 1
            return True
        return False

    def _should_reroll(self, game: Game) -> bool:
        if None not in game.bench:
            return False
        if game.gold < int(game.reroll_cost):
            return False
        cards = _shop_cards(game)
        if not cards:
            return True
        return not any(game.gold >= int(c.get("cost", 0)) for _i, c in cards)

    def _place_bench(self, game: Game) -> bool:
        cells = _empty_cells_near_path(game)
        if not cells:
            return False
        placed_any = False
        for idx in _bench_indices(game):
            if not cells:
                break
            gx, gy = cells.pop(0)
            if game.economy.place_tower(gx, gy, idx):
                self.towers_placed += 1
                placed_any = True
        return placed_any

    def _merge_bench(self, game: Game) -> None:
        eco = game.economy
        guard = 0
        while guard < 8:
            guard += 1
            pair = self._find_merge_pair(game)
            if pair is None:
                eco.cancel_merge()
                return
            i, j = pair
            eco.cancel_merge()
            eco.select_for_merge(i)
            eco.select_for_merge(j)
            if game.merge_preview is None:
                eco.cancel_merge()
                return
            if eco.confirm_merge():
                self.merges += 1
                from core import tower_paths
                if tower_paths.is_open(game):
                    tower_paths.choose(game, self.merges % len(tower_paths.options(game)))
            else:
                eco.cancel_merge()
                return

    def _find_merge_pair(self, game: Game) -> Optional[tuple]:
        bench = list(enumerate(game.bench))
        for i, t1 in bench:
            if t1 is None:
                continue
            for j, t2 in bench:
                if j <= i or t2 is None:
                    continue
                if not Tower.can_merge(t1, t2):
                    continue
                cost = (t1.get_merge_tier() * 10) + (t2.get_merge_tier() * 10)
                if game.gold >= cost:
                    return i, j
        return None

    def _pick_milestone_draft(self, game: Game) -> None:
        from core.milestone_draft import bot_pick_index, draft_is_open

        if not draft_is_open(game):
            return
        idx = bot_pick_index(game)
        if idx is None:
            return
        game.economy.pick_milestone_draft(idx)

    def _spend_loot(self, game: Game) -> None:
        eco = game.economy
        for idx, item in enumerate(list(game.loot_bag)):
            if item is None:
                continue
            if _is_tile_slot(item):
                spot = _find_tile_placement(game, item)
                if spot and game.can_place_tile(item, spot[0], spot[1], spot[2]):
                    game.place_map_tile(item, spot[0], spot[1], spot[2])
                    tile_cells = game._get_tile_path_cells(item, spot[0], spot[1], spot[2])
                    if game.should_expand_map(tile_cells):
                        game.expand_grid(tile_cells)
                    game.loot_bag[idx] = None
                    self.tiles_placed += 1
            elif _is_upgrade_slot(item):
                target = self._upgrade_target(game, item)
                if target is not None and eco.apply_upgrade_from_bench(target, item, idx):
                    self.upgrades_applied += 1

    def _upgrade_target(self, game: Game, upgrade_id: str):
        eco = game.economy
        for tower in game.towers:
            if eco.can_apply_upgrade(tower, upgrade_id):
                return tower
        return None


def run_one(
    seed: int,
    directive: str = DEFAULT_DIRECTIVE,
    strategy: str = "greedy",
    max_waves: Optional[int] = None,
    max_frames: Optional[int] = None,
    act_every: int = 20,
) -> RunReport:
    """Play one seeded run and return the baseline metrics."""
    _seed_run(seed)
    setup = RunSetup(seed=seed, directive_name=directive, directive_hidden=False)
    game = Game(minimal_mode=True, run_setup=setup)
    game.auto_mode = True
    bot = PlayBot(strategy)

    start_lives = int(game.lives)
    leaks = 0
    latch = Counter()
    wave_cap = int(max_waves or RUN_FLOW_CONFIG.get("victory_waves", 80) or 80)
    frame_cap = int(max_frames or (wave_cap * 20 * FPS))
    frame = 0
    was_active = False

    bot.act(game)
    game.wave_manager.start_next_wave(frame, forced=True)
    was_active = bool(game.wave_active)

    while frame < frame_cap and not game.game_over:
        frame += 1
        game.current_frame = frame
        if frame % max(1, int(act_every)) == 0:
            bot.act(game)
        lives_before = int(game.lives)
        game.wave_manager.update_wave(frame)
        if int(game.lives) < lives_before:
            leaks += lives_before - int(game.lives)
        if was_active and not game.wave_active:
            stats = game.latch_stats or {}
            latch["sticks"] += int(stats.get("sticks", 0) or 0)
            latch["soaks"] += int(stats.get("soaks", 0) or 0)
            latch["unlatches"] += int(stats.get("unlatches", 0) or 0)
            bot.act(game)
        was_active = bool(game.wave_active)
        if game.round_num > wave_cap and not game.wave_active:
            break

    if game.game_over:
        outcome = game.run_over_reason or "defeat"
        wave = int(game.final_wave or game.round_num)
        gold = int(game.final_gold if game.final_gold is not None else game.gold)
    elif frame >= frame_cap:
        outcome = "timeout"
        wave = int(game.round_num)
        gold = int(game.gold)
    else:
        outcome = "stopped"
        wave = int(game.round_num)
        gold = int(game.gold)

    types = Counter(t.base_type for t in game.towers)
    return RunReport(
        seed=int(seed),
        directive=directive,
        strategy=strategy,
        outcome=outcome,
        wave=wave,
        frames=frame,
        seconds=round(frame / float(FPS), 2),
        gold=gold,
        lives=int(game.lives),
        leaks=leaks,
        buys=bot.buys,
        rerolls=bot.rerolls,
        merges=bot.merges,
        egrems=bot.egrems,
        towers_placed=bot.towers_placed,
        tiles_placed=bot.tiles_placed,
        upgrades_applied=bot.upgrades_applied,
        loot_misses=int(getattr(game, "loot_misses", 0) or 0),
        latch_sticks=int(latch["sticks"]),
        latch_soaks=int(latch["soaks"]),
        latch_unlatches=int(latch["unlatches"]),
        intel=int(getattr(game, "intel", 0) or 0),
        path_len=len(game.path or []),
        tower_types=dict(types),
    )


def run_suite(
    seeds: Sequence[int] = DEFAULT_SEEDS,
    directives: Optional[Sequence[str]] = None,
    strategies: Sequence[str] = DEFAULT_STRATEGIES,
    max_waves: Optional[int] = None,
    max_frames: Optional[int] = None,
) -> List[RunReport]:
    names = list(directives) if directives else [DEFAULT_DIRECTIVE]
    reports = []
    for directive in names:
        for strategy in strategies:
            for seed in seeds:
                reports.append(
                    run_one(
                        seed=seed,
                        directive=directive,
                        strategy=strategy,
                        max_waves=max_waves,
                        max_frames=max_frames,
                    )
                )
    return reports


def summarize(reports: Sequence[RunReport]) -> dict:
    groups: Dict[tuple, List[RunReport]] = {}
    for report in reports:
        groups.setdefault((report.directive, report.strategy), []).append(report)

    rows = []
    for (directive, strategy), items in groups.items():
        waves = [r.wave for r in items]
        rows.append({
            "directive": directive,
            "strategy": strategy,
            "runs": len(items),
            "avg_wave": round(sum(waves) / len(waves), 2),
            "min_wave": min(waves),
            "max_wave": max(waves),
            "avg_seconds": round(sum(r.seconds for r in items) / len(items), 2),
            "avg_gold": round(sum(r.gold for r in items) / len(items), 2),
            "avg_leaks": round(sum(r.leaks for r in items) / len(items), 2),
            "avg_merges": round(sum(r.merges for r in items) / len(items), 2),
            "avg_latch_sticks": round(sum(r.latch_sticks for r in items) / len(items), 2),
            "victories": sum(1 for r in items if r.outcome == "victory"),
            "defeats": sum(1 for r in items if r.outcome == "defeat"),
        })
    rows.sort(key=lambda row: (row["directive"], row["strategy"]))
    return {
        "balance": {
            "hp_mult": WAVE_CONFIG.get("hp_mult"),
            "kill_gold_mult": ECONOMY_CONFIG.get("kill_gold_mult"),
            "wave_bonus_mult": ECONOMY_CONFIG.get("wave_bonus_mult"),
        },
        "runs": [r.to_dict() for r in reports],
        "summary": rows,
    }


def format_summary(payload: dict) -> str:
    lines = [
        "Playtest baseline",
        f"hp_mult={payload['balance']['hp_mult']}  "
        f"kill_gold_mult={payload['balance']['kill_gold_mult']}  "
        f"wave_bonus_mult={payload['balance']['wave_bonus_mult']}",
        "",
        f"{'directive':<20} {'strategy':<8} {'n':>3} {'avgW':>6} {'min':>4} {'max':>4} "
        f"{'sec':>7} {'gold':>6} {'leaks':>6} {'merge':>6} {'latch':>6}",
    ]
    for row in payload["summary"]:
        lines.append(
            f"{row['directive']:<20} {row['strategy']:<8} {row['runs']:>3} "
            f"{row['avg_wave']:>6.2f} {row['min_wave']:>4} {row['max_wave']:>4} "
            f"{row['avg_seconds']:>7.2f} {row['avg_gold']:>6.1f} {row['avg_leaks']:>6.1f} "
            f"{row['avg_merges']:>6.1f} {row['avg_latch_sticks']:>6.1f}"
        )
    return "\n".join(lines)


def parse_csv_ints(text: str) -> List[int]:
    return [int(part.strip()) for part in text.split(",") if part.strip()]


def parse_csv_names(text: str) -> List[str]:
    return [part.strip() for part in text.split(",") if part.strip()]


def known_strategies() -> Iterable[str]:
    return DEFAULT_STRATEGIES


def known_directives() -> List[str]:
    return list_directives()
