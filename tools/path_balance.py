"""Compare each T4/T5 path with its pathless tower inside a started game.

Usage: python3 tools/path_balance.py [line ...]
heavy: one enemy that never dies, 24s.  crowd: eight that never die, 24s.
stream: 24 walking enemies that can die, on a long winding lane.
bend: stream damage on a tight U bend.  real: Thermal stream damage on six real maps.
guard: seconds to kill a latched Assimilator while tougher decoys walk past.
"""
import os
import random
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import tower_paths as tp  # noqa: E402
from core.game import Game  # noqa: E402
from core.run_setup import RunSetup  # noqa: E402
from core.scanner import active_mark  # noqa: E402
from models.assimilator import Assimilator  # noqa: E402
from models.enemy import Enemy  # noqa: E402
from models.tower import Tower  # noqa: E402

BIG = 10 ** 12
N, P, T, R, Q, S = ("Neural Processor", "Plasma Capacitor", "Thermal Regulator", "Signal Router",
                    "Quantum Field Gen", "Interlink Scanner")
# HP per stream enemy at T4, scaled so no path clears the whole stream.
STREAM_HP = {N: 16000, P: 20000, T: 8000, R: 30000, Q: 9000}


def make(line, tier=4, spec=None):
    t = Tower(0, 0, line, parents=[line, line])
    t.merge_generation = tier
    t._calculate_stats()
    if spec:
        tp.assign(t, spec)
    return t


def new_game(seed=1):
    random.seed(seed)
    return Game(minimal_mode=True, run_setup=RunSetup(seed=seed, directive_name="PowerSort", directive_hidden=False))


def serpentine(w=30, h=16):
    """Rows two apart, joined at alternating ends: 100+ tiles."""
    lane, x = [], 2
    for i, y in enumerate(range(4, 13, 2)):
        xs = range(2, w - 2) if i % 2 == 0 else range(w - 3, 1, -1)
        lane += [(x, y) for x in xs]
        if y < 12:
            lane.append((lane[-1][0], y + 1))
    return lane


def stage(g, lane, w=30, h=16):
    g.width, g.height, g.path = w, h, list(lane)
    g.enemies, g.towers = [], []
    g.enemy_grid = [[[] for _ in range(w)] for _ in range(h)]


def put(g, t, x, y, d=1):
    t.x, t.y, t.track_direction = x, y, d
    g.economy._bind_tower(t)
    g.towers.append(t)
    return t


def spawn(g, idx, hp, assim=False):
    e = Assimilator(g.path, 30) if assim else Enemy(g.path, "Drone", 30)
    if assim:
        e.set_game_reference(g)
    e.position_index = idx
    e.health = e.max_health = int(hp)
    g.enemies.append(e)
    return e


def regrid(g):
    for row in g.enemy_grid:
        for c in row:
            c.clear()
    for e in g.enemies:
        p = e.get_position()
        if p and e.alive:
            g.enemy_grid[p[1]][p[0]].append(e)


def spot(line):
    return {T: (1, 6, 1), R: (14, 7, 2)}.get(line, (14, 7, 1))


def static(g, line, tier, spec, n):
    lane = [(x, 6) for x in range(2, 28)]
    stage(g, lane)
    t = put(g, make(line, tier, spec), *spot(line))
    start = 0 if line == T else 10
    for i in range(n):
        spawn(g, start + (i % 4 if n > 1 else (1 if line != R else 2)), BIG)
    regrid(g)
    for f in range(1, 961):
        t.update(g.enemies, f, g)
    return t.damage_dealt_this_wave / 24


def stream(g, line, tier, spec, lane=None, at=None, size=(30, 16), hp=None, count=24, gap=12, frames=1600):
    stage(g, lane or serpentine(), *size)
    t = put(g, make(line, tier, spec), *(at or spot(line)))
    hp = hp or STREAM_HP[line] * (1.5 if tier >= 5 else 1)
    left = count
    for f in range(1, frames + 1):
        if left and f % gap == 1:
            spawn(g, 0, hp)
            left -= 1
        regrid(g)
        t.update(g.enemies, f, g)
        for e in g.enemies:
            e.move()
        g.enemies = [e for e in g.enemies if e.alive]
        if not left and not g.enemies:
            break
    return t.damage_dealt_this_wave


def guard(g, line, tier, spec, hp=None):
    """Seconds until a latched Assimilator dies among six tougher decoys."""
    lane = [(x, 6) for x in range(2, 28)]
    stage(g, lane)
    t = put(g, make(line, tier, spec), *spot(line))
    hp = hp or {N: 60000, P: 15000, T: 8000, R: 15000, Q: 40000}[line] * (1.5 if tier >= 5 else 1)
    idx = 2 if line == T else 12
    for i in range(6):
        spawn(g, idx + 1 + i % 2, hp * 1.5)
    a = spawn(g, idx, hp, True)
    a._perform_latch(lane[idx][0], 5, "tower")
    regrid(g)
    for f in range(1, 2400):
        t.update(g.enemies, f, g)
        if not a.alive:
            return f / 40
    return 60.0


def best_thermal(g, t):
    ps = {tuple(p) for p in g.path}
    best = (-1, None)
    for y in range(g.height):
        for x in range(g.width):
            if g.grid[y][x] == ".":
                for d in range(4):
                    t.track_direction = d
                    n = sum(c in ps for c in t.hit_tiles(g.width, g.height, (x, y)))
                    if n > best[0]:
                        best = (n, (x, y, d))
    return best[1]


def real_thermal(tier, spec, seeds=range(1, 7)):
    """Total stream damage on real starting maps, each tower at its best spot."""
    total = 0
    for s in seeds:
        g = new_game(s)
        at = best_thermal(g, make(T, tier, spec))
        total += stream(g, T, tier, spec, [tuple(p) for p in g.path], at, (g.width, g.height))
    return total


def scan_score(g, tier, spec, count, gap=12):
    """(average damage bonus over enemy time in a kill zone, average slow)."""
    stage(g, [(x, 6) for x in range(2, 28)])
    t = put(g, make(S, tier, spec), 12, 7)
    left, bonus, slow, n = count, 0, 0, 0
    for f in range(1, 1400):
        if left and f % gap == 1:
            spawn(g, 0, BIG)
            left -= 1
        regrid(g)
        t.update(g.enemies, f, g)
        for e in g.enemies:
            if 8 <= e.position_index <= 20:
                m = active_mark(e)
                bonus += m["amount"] if m else 0
                slow += e.debuffs.get("slow", {}).get("amount", 0)
                n += 1
            e.move()
        g.enemies = [e for e in g.enemies if e.alive]
    return bonus / n, slow / n


def bend(g, tier, spec):
    """Stream damage on a tight U bend, Arc's niche."""
    lane = [(x, 5) for x in range(2, 13)] + [(12, y) for y in (6, 7, 8)] + [(x, 9) for x in range(12, 1, -1)]
    return stream(g, P, tier, spec, lane, (10, 7, 1), hp=STREAM_HP[P] * (1.5 if tier >= 5 else 1))


def row(g, line, tier, spec):
    return {"heavy": static(g, line, tier, spec, 1), "crowd": static(g, line, tier, spec, 8),
            "stream": stream(g, line, tier, spec), "guard": guard(g, line, tier, spec)}


if __name__ == "__main__":
    g = new_game()
    for line, ids in tp.LINES.items():
        if sys.argv[1:] and not any(a.lower() in line.lower() for a in sys.argv[1:]):
            continue
        for tier in (4, 5):
            for spec in [None] + ids:
                name = f"T{tier} {spec or line}"
                if line == S:
                    print(name, "one %.0f/%.0f" % scan_score(g, tier, spec, 1),
                          "few %.0f/%.0f" % scan_score(g, tier, spec, 6, 30),
                          "crowd %.0f/%.0f" % scan_score(g, tier, spec, 30, 4), flush=True)
                    continue
                r = row(g, line, tier, spec)
                extra = f" real {real_thermal(tier, spec):.0f}" if line == T else ""
                if line == P:
                    extra = f" bend {bend(g, tier, spec):.0f}"
                print(name, " ".join(f"{k} {v:.1f}" if k == "guard" else f"{k} {v:.0f}" for k, v in r.items()) + extra,
                      flush=True)
