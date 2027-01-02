"""Compare each T4/T5 path with its pathless tower inside a started game.

Usage: python3 tools/path_balance.py [line ...]
heavy: one enemy that never dies, 24s.  crowd: eight that never die, 24s.
stream: 24 walking enemies that can die, on a long winding lane.
bend: stream damage on a tight U bend.  real: Thermal stream damage on six real maps.
guard: seconds to kill a latched Assimilator while tougher decoys walk past.
traits: `python3 tools/path_balance.py traits` compares each pair bonus on and off in real waves.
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


def stream(g, line, tier, spec, lane=None, at=None, size=(30, 16), hp=None, count=24, gap=12, frames=1600, slow=None):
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
            if slow is not None and e.alive:
                slow.append(e.debuffs.get("slow", {}).get("amount", 0))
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


def bend(g, tier, spec, slow=None):
    """Stream damage on a tight U bend, Arc's niche."""
    lane = [(x, 5) for x in range(2, 13)] + [(12, y) for y in (6, 7, 8)] + [(x, 9) for x in range(12, 1, -1)]
    return stream(g, P, tier, spec, lane, (10, 7, 1), hp=STREAM_HP[P] * (1.5 if tier >= 5 else 1), slow=slow)


def bend_slow(g, tier, spec):
    """Average slow on enemies walking the U bend."""
    slow = []
    bend(g, tier, spec, slow)
    return sum(slow) / max(1, len(slow))


def row(g, line, tier, spec):
    return {"heavy": static(g, line, tier, spec, 1), "crowd": static(g, line, tier, spec, 8),
            "stream": stream(g, line, tier, spec), "guard": guard(g, line, tier, spec)}


# ---------- pair traits in real waves ----------

TRAIT_PAIRS = {
    "siege": [("overload", "lance"), ("overload", "executioner"), ("lance", "overclock"),
              ("blowtorch", "lock_on"), ("overload", "lock_on")],
    "swarm": [("scatter", "hot_swap"), ("fan", "broadcast"), ("volley", "scatter"),
              ("sweep", "scatter"), ("sweep", "volley")],
    "guard": [("arc", "choke"), ("purge", "sentinel"), ("firewall", "warden")],
}


def place_best(g, t):
    """Place a tower where it covers the most path."""
    ps = {tuple(p) for p in g.path}
    taken = {(o.x, o.y) for o in g.towers}
    best = (-1, None)
    dirs = range(4) if t.hit_shape_kind() in ("line", "tile") else (1,)
    for y in range(g.height):
        for x in range(g.width):
            if g.grid[y][x] != "." or (x, y) in taken:
                continue
            for d in dirs:
                t.track_direction = d
                n = sum(tuple(c) in ps for c in t.hit_tiles(g.width, g.height, (x, y), g.path))
                if n > best[0]:
                    best = (n, (x, y, d))
    return put(g, t, *best[1])


def real_wave(seed, wave, specs, tier=5, on=True, support=(), hybrids=0, interval=None):
    """Play one real wave with the pair bonus on or off. Returns totals for that wave."""
    from core import path_traits as tr
    from core.playtest import _empty_cells_near_path
    g = new_game(seed)
    orch = getattr(g, "sort_orchestrator", None)
    while orch and g.round_num < wave:
        orch.skip_wave_slot()
        g.round_num += 1
    g.round_num, g.lives = wave, 10 ** 6
    if interval:
        g.spawn_interval = interval
    for s in specs:
        place_best(g, make(tp.PATHS[s].line, tier, s))
    for line in support:
        place_best(g, make(line, tier))
    for _ in range(hybrids):
        h = Tower.merge_towers(Tower(0, 0, N), Tower(0, 0, P))
        put(g, h, *_empty_cells_near_path(g)[len(g.path) // 3])
    towers = list(g.towers)
    out = {"blast": 0, "bonus": 0, "latched": 0}
    saved = tr.PAIR, tr.on_kill, tr.before_hit

    def on_kill(*a):
        before = sum(t.damage_dealt_this_wave for t in towers)
        saved[1](*a)
        out["blast"] += sum(t.damage_dealt_this_wave for t in towers) - before

    def before_hit(t, e, dmg):
        new = saved[2](t, e, dmg)
        out["bonus"] += new - dmg
        return new

    tr.PAIR, tr.on_kill, tr.before_hit = (saved[0] if on else 99), on_kill, before_hit
    try:
        g.wave_manager.start_next_wave(0, forced=True)
        foes = list(g.spawn_queue)
        out["hp"] = sum(e.max_health for e in foes)
        f = 0
        while g.wave_active and f < 12000:
            f += 1
            g.current_frame = f
            g.wave_manager.update_wave(f)
            out["latched"] += sum(1 for e in g.enemies if tp.latched(e))
    finally:
        tr.PAIR, tr.on_kill, tr.before_hit = saved
    stats = g.latch_stats or {}
    out.update(frames=f, dmg=sum(e.max_health - max(0, e.health) for e in foes),
               kills=sum(1 for e in foes if e.health <= 0), count=len(foes),
               sticks=stats.get("sticks", 0), soaks=stats.get("soaks", 0))
    return out


def trait_report(waves=(30, 40, 50, 60, 70, 79), seeds=(1, 2, 3)):
    for trait, pairs in TRAIT_PAIRS.items():
        for wave in waves:
            tier = 4 if wave <= 40 else 5
            tot = {True: {}, False: {}}
            peak = 0
            for pair in pairs:
                for s in seeds:
                    for on in (True, False):
                        r = real_wave(s, wave, pair, tier, on, support=(N, P) if trait == "swarm" else (),
                                      hybrids=4 if trait == "guard" else 0)
                        for k, v in r.items():
                            tot[on][k] = tot[on].get(k, 0) + v
                        if on and r["dmg"]:
                            peak = max(peak, r["blast"] / r["dmg"])
            a, b = tot[True], tot[False]
            print(f"{trait} w{wave} T{tier} dmg {a['dmg'] / max(1, b['dmg']) - 1:+.1%} "
                  f"kills {b['kills']}->{a['kills']}/{a['count']} time {a['frames'] / b['frames'] - 1:+.1%} "
                  f"siege bonus {a['bonus'] / max(1, a['dmg']):.1%} blast {a['blast'] / max(1, a['dmg']):.1%} "
                  f"(peak {peak:.1%}) sticks {b['sticks']}->{a['sticks']} soaks {b['soaks']}->{a['soaks']} "
                  f"latched {b['latched']}->{a['latched']}", flush=True)


def trait_stress(waves=(60, 70, 75, 79, 80)):
    """Swarm with six extra T5 Neurals, at normal and 4x spawn density; Guard against many latches."""
    for iv in (None, 8):
        rs = [real_wave(1, w, p, 5, True, (N,) * 6, interval=iv) for w in waves for p in TRAIT_PAIRS["swarm"]]
        share = sum(r["blast"] for r in rs) / sum(r["dmg"] for r in rs)
        print(f"swarm stress interval {iv or 'normal'}: blast {share:.1%} "
              f"(peak {max(r['blast'] / r['dmg'] for r in rs):.1%})", flush=True)
    for on in (False, True):
        rs = [real_wave(2, w, p, 4, on, hybrids=6) for w in (40, 50) + waves[:2] + waves[3:]
              for p in TRAIT_PAIRS["guard"]]
        print(f"guard stress {'on' if on else 'off'}: "
              + " ".join(f"{k} {sum(r[k] for r in rs)}" for k in ("sticks", "soaks", "latched", "kills", "dmg")),
              flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["traits"]:
        trait_report()
        trait_stress()
        sys.exit()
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
                    extra = f" bend {bend(g, tier, spec):.0f} slow {bend_slow(g, tier, spec):.1f}%"
                print(name, " ".join(f"{k} {v:.1f}" if k == "guard" else f"{k} {v:.0f}" for k, v in r.items()) + extra,
                      flush=True)
