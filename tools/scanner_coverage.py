"""Measure the share of enemies one Interlink Scanner marks on real waves.

Usage: python3 -m tools.scanner_coverage
Each wave runs through the live wave manager with a single Scanner and no
damage, so every enemy walks the whole path. Latching is off.
"""
import os
import random
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import LATCH_CONFIG  # noqa: E402
from core.game import Game  # noqa: E402
from core.run_setup import RunSetup  # noqa: E402
from core.scanner import active_mark  # noqa: E402
from models.tower import Tower  # noqa: E402


def make_scanner(tier):
    tower = Tower(0, 0, "Interlink Scanner")
    if tier:
        tower.merge_generation = tier
        tower.parents = ["Interlink Scanner"] * 2
        tower._calculate_stats()
    return tower


def spots(game, reach):
    """Free cells ranked by how much path they cover."""
    ranked = []
    for y in range(game.height):
        for x in range(game.width):
            if game.grid[y][x] == ".":
                n = sum(1 for px, py in game.path if abs(px - x) + abs(py - y) <= reach)
                if n:
                    ranked.append((n, x, y))
    ranked.sort(reverse=True)
    return [(x, y) for _n, x, y in ranked]


def measure(tier, seed=1, directive="PowerSort", waves=(1, 40), pick="best"):
    """(marked, spawned) over an inclusive wave range."""
    random.seed(seed)
    game = Game(minimal_mode=True, run_setup=RunSetup(seed=seed, directive_name=directive))
    tower = make_scanner(tier)
    cells = spots(game, tower.range)
    tower.x, tower.y = cells[0] if pick == "best" else cells[len(cells) // 4]
    tower.game = game
    game.towers.append(tower)
    game.auto_mode = False
    was = LATCH_CONFIG.get("enabled", True)
    LATCH_CONFIG["enabled"] = False
    seen = marked = frame = 0
    try:
        while game.round_num <= waves[1]:
            game.milestone_draft = None
            game.paused = False
            game.lives = 1000
            tower.cooldown = 0
            wave = game.round_num
            game.wave_manager.start_next_wave(frame, forced=True)
            if not game.wave_active:
                break
            if wave < waves[0]:
                game.spawn_queue.clear()
                game.wave_manager.update_wave(frame)
                if game.round_num == wave:
                    break
                continue
            crowd = list(game.spawn_queue)
            hit = set()
            while game.wave_active:
                frame += 1
                game.current_frame = frame
                game.wave_manager.update_wave(frame)
                hit.update(id(e) for e in game.enemies if active_mark(e))
            seen += len(crowd)
            marked += len(hit)
    finally:
        LATCH_CONFIG["enabled"] = was
    return marked, seen


def coverage(tier, runs=6, **kw):
    from core.sort_directives import list_directives
    names = list(list_directives())
    marked = seen = 0
    for i in range(runs):
        m, s = measure(tier, seed=i + 1, directive=names[i % len(names)], **kw)
        marked += m
        seen += s
    return marked / max(1, seen)


if __name__ == "__main__":
    print("tier  waves 1-40 best  1-40 typical  17-40 best  17-40 typical")
    for tier in range(6):
        row = [coverage(tier, waves=w, pick=p) for w in ((1, 40), (17, 40)) for p in ("best", "typical")]
        print(f"T{tier}  " + "  ".join(f"{v:8.1%}" for v in row))
