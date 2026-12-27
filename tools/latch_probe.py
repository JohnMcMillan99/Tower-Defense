#!/usr/bin/env python3
"""Headless latch probe — force an Assimilator past a path-adjacent hybrid.

Usage:
  .venv\\Scripts\\python.exe tools/latch_probe.py
  .venv\\Scripts\\python.exe tools/latch_probe.py --frames 600 --chance 1.0

Prints latch_stats plus suppress and conversion. Writes debug.log when
LATCH_CONFIG.debug is on (this script enables it).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import LATCH_CONFIG, DEBUG
import config as cfg
from core.game import Game
from core.latch_convert import tower_is_soaking
from core.run_setup import RunSetup
from models.assimilator import Assimilator
from models.tower import Tower
from data.loader import DataLoader


def _place_hybrid_on_path(game: Game) -> Tower:
    """Put a latchable hybrid beside the first path cell that has a free neighbor."""
    Tower.set_data_loader(DataLoader())
    hybrid = Tower.merge_towers(
        Tower(0, 0, "Neural Processor"),
        Tower(0, 0, "Plasma Capacitor"),
    )
    assert hybrid.can_be_latched()
    for px, py in game.path:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            tx, ty = px + dx, py + dy
            if not (0 <= tx < game.width and 0 <= ty < game.height):
                continue
            if game.grid[ty][tx] != ".":
                continue
            hybrid.x, hybrid.y = tx, ty
            hybrid.game = game
            hybrid.dmg = 0  # don't shoot the probe assimilator
            game.towers.append(hybrid)
            game.grid[ty][tx] = "T"
            return hybrid
    raise RuntimeError("no free cell adjacent to path")


def _tower_at(game: Game, x: int, y: int):
    for tower in game.towers:
        if tower.x == x and tower.y == y:
            return tower
    return None


def main(argv=None):
    p = argparse.ArgumentParser(description="Probe assimilator latch, suppress, and conversion")
    p.add_argument("--frames", type=int, default=400)
    p.add_argument("--chance", type=float, default=1.0, help="Override LATCH_CONFIG.chance_base")
    p.add_argument("--log", action="store_true", help="Also set config.DEBUG")
    args = p.parse_args(argv)

    LATCH_CONFIG["enabled"] = True
    LATCH_CONFIG["debug"] = True
    LATCH_CONFIG["chance_base"] = float(args.chance)
    if args.log:
        cfg.DEBUG = True

    g = Game(minimal_mode=True, run_setup=RunSetup(seed=1, directive_name="PowerSort"))
    hybrid = _place_hybrid_on_path(g)
    tile = (hybrid.x, hybrid.y)
    print(f"hybrid at ({hybrid.x},{hybrid.y}) type={hybrid.get_merge_type()}")

    assim = Assimilator(g.path, wave_num=9, web_mode=False)
    assim.set_game_reference(g)
    assim.health = 10**9
    assim.max_health = 10**9
    g.enemies = [assim]
    g.wave_active = True
    g.spawn_queue = []

    suppressed = False
    converted = False
    walked_on = False
    soak_progress = 0.0
    for frame in range(args.frames):
        g.current_frame = frame
        g.wave_manager.update_wave(frame)
        current = _tower_at(g, tile[0], tile[1])
        if current is not None and tower_is_soaking(g, current):
            suppressed = True
            soak_progress = max(soak_progress, float(assim.assimilate_progress or 0.0))
        if current is not None and current.base_type == "Nanite Swarm":
            converted = True
            if not assim.is_latched:
                walked_on = True
            break
        if not assim.alive or assim.leaked:
            break

    current = _tower_at(g, tile[0], tile[1])
    stats = dict(g.latch_stats)
    report = {
        "stuck": bool(stats.get("sticks", 0) > 0 or assim.is_latched or converted),
        "suppressed": suppressed,
        "converted": converted,
        "walked_on": walked_on,
        "progress": round(float(soak_progress or assim.assimilate_progress or 0.0), 3),
        "target": list(tile),
        "tower": getattr(current, "base_type", None),
        "latched": bool(assim.is_latched),
        "pos": list(assim.get_position() or ()),
        "alive": assim.alive,
        "leaked": assim.leaked,
        "stats": stats,
        "debug_log": "debug.log" if (LATCH_CONFIG.get("debug") or DEBUG) else None,
    }
    print(json.dumps(report, indent=2))
    return 0 if report["stuck"] else 1


if __name__ == "__main__":
    sys.exit(main())
