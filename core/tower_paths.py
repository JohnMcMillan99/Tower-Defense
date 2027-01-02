"""T4 paths for pure towers: one fixed choice at T4, kept at T5 with a capstone."""
from __future__ import annotations

from collections import namedtuple

PATH_TIER = 4
CAPSTONE_TIER = 5

Path = namedtuple("Path", "id line name icon trait gain cost use cap_name cap")

_PATHS = [
    # Plasma
    Path("scatter", "Plasma Capacitor", "Scatter", "stun", "swarm",
         "Hits 6 targets per burst.", "85% damage per hit.", "Crowds",
         "Ricochet", "Each hit chains once to a nearby enemy for half damage."),
    Path("lance", "Plasma Capacitor", "Lance", "beam", "siege",
         "Unused shots hit the first target.", "Only 2 targets.", "Heavy enemies",
         "Impale", "The first target takes 25% more from every Lance hit."),
    Path("arc", "Plasma Capacitor", "Arc", "bolt", "guard",
         "Hits jump once for 50% and slow 20%. On bends, jumps reach 5 and hits slow 40%.", "1 less range and 90% damage.", "Bends in the path",
         "Static Field", "Jumps hit for 75% and stun."),
    # Neural
    Path("overload", "Neural Processor", "Overload", "up", "siege",
         "Ramp reaches 5x.", "Starts at 0.5x and takes 10s.", "Long fights",
         "Meltdown", "Ramp reaches 6x and holds 2s longer when a target slips away."),
    Path("hot_swap", "Neural Processor", "Hot Swap", "fast", "swarm",
         "Ramps in 2s and keeps 75% after a kill.", "Ramp caps at 2.5x.", "Crowds",
         "Chain Kill", "Keeps all of its ramp and ramps in 1.5s."),
    Path("purge", "Neural Processor", "Purge", "shield", "guard",
         "Full ramp on latched Assimilators, targeted first.", "2.5x cap on other enemies.", "Protecting hybrids",
         "Quarantine", "Full ramp on all Assimilators. Kills drain 50% soak on that tower."),
    # Thermal
    Path("blowtorch", "Thermal Regulator", "Blowtorch", "beam", "siege",
         "The first enemy in line takes 200% damage.", "Others take 50%. 4 less range.", "Close heavy enemies",
         "White Heat", "Each hit on the same first enemy adds 5%, up to +25%."),
    Path("fan", "Thermal Regulator", "Fan", "range", "swarm",
         "Fires three parallel lines.", "90% damage and 2 less range.", "Bends and crowds",
         "Firestorm", "Five parallel lines, at 70% damage each."),
    Path("firewall", "Thermal Regulator", "Firewall", "shield", "guard",
         "Slows 40% for 1.5s. Latched Assimilators take 2x.", "85% damage.", "Holding a straight",
         "Backdraft", "Latched Assimilators take 3x and lose soak progress."),
    # Router
    Path("overclock", "Signal Router", "Overclock", "up", "siege",
         "The toughest enemy in the chain takes 200% damage.", "Others take 50%. 3 less reach.", "A tight kill zone",
         "Surge Point", "The toughest enemy takes 250% instead."),
    Path("broadcast", "Signal Router", "Broadcast", "scan", "swarm",
         "Chain reaches 5 more tiles each way.", "90% damage.", "Long, winding paths",
         "Full Mesh", "Chain reaches 8 more tiles each way."),
    Path("choke", "Signal Router", "Choke", "clock", "guard",
         "Slows 35%. Latched Assimilators take 2.5x.", "85% damage.", "Guarding the path",
         "Lockdown", "Slow rises to 50% and hits drain soak from latched Assimilators."),
    # Quantum
    Path("executioner", "Quantum Field Gen", "Executioner", "scope", "siege",
         "280% damage per shot.", "Takes twice as long to fire.", "The toughest enemy",
         "Headhunt", "Deals 40% more to the enemy with the most max HP on the map."),
    Path("volley", "Quantum Field Gen", "Volley", "fast", "swarm",
         "Fires at 4 targets.", "35% damage per shot.", "Spread-out waves",
         "Barrage", "Fires at 6 targets."),
    Path("sentinel", "Quantum Field Gen", "Sentinel", "shield", "guard",
         "Hunts Assimilators, jams survivors, fires 33% faster.", "60% damage.", "Protecting hybrids",
         "Sever", "Hits break a latch and jam for twice as long."),
    # Scanner
    Path("lock_on", "Interlink Scanner", "Lock-on", "scope", "siege",
         "Marked enemy takes +70% damage.", "1 target and 2 less range.", "One heavy enemy",
         "Expose", "Mark rises to +85% and strips all resistance."),
    Path("sweep", "Interlink Scanner", "Sweep", "scan", "swarm",
         "Marks 6 more targets, 50% faster.", "Mark drops to +20% and no longer slows.", "Crowds",
         "Saturation", "Marks 12 more targets at +23%."),
    Path("warden", "Interlink Scanner", "Warden", "shield", "guard",
         "Marks Assimilators first and slows 45%.", "3 fewer targets.", "Protecting hybrids",
         "Bastion", "Marks break latches and jam for twice as long."),
]

PATHS = {p.id: p for p in _PATHS}
LINES = {}
for _p in _PATHS:
    LINES.setdefault(_p.line, []).append(_p.id)

HEADHUNT_MULT = 1.4
JUMP_REACH = 3
BEND_SPAN, BEND_REACH, BEND_SLOW = 2, 5, 40
JUMP_SHARE = {"arc": 0.5, "scatter": 0.5}


def eligible(tower):
    return (getattr(tower, "base_type", None) in LINES
            and int(getattr(tower, "merge_generation", 0) or 0) >= PATH_TIER
            and tower.get_merge_type() == "pure")


def of(tower):
    """The tower's chosen Path, or None."""
    pid = getattr(tower, "spec", None)
    if not pid or not eligible(tower):
        return None
    path = PATHS.get(pid)
    return path if path and path.line == tower.base_type else None


def pid(tower):
    path = of(tower)
    return path.id if path else None


def capped(tower):
    return int(getattr(tower, "merge_generation", 0) or 0) >= CAPSTONE_TIER


def assign(tower, path_id):
    path = PATHS.get(path_id)
    if path is None or not eligible(tower) or path.line != tower.base_type:
        return False
    tower.spec = path_id
    tower.spec_choice = []
    tower.spec_state = {}
    tower._calculate_stats()
    return True


# ---------- choosing ----------

def inherit(result, t1, t2):
    """Carry a path through a merge. Returns the options the player must pick from."""
    if not eligible(result):
        return []
    held = []
    for t in (t1, t2):
        p = pid(t)
        if p and p not in held:
            held.append(p)
    if len(held) == 1:
        assign(result, held[0])
        return []
    return held or list(LINES[result.base_type])


def pending(game):
    """The tower waiting for a path choice, or None."""
    for group in (getattr(game, "bench", None), getattr(game, "towers", None)):
        if isinstance(group, list):
            for t in group:
                if t is not None and isinstance(getattr(t, "spec_choice", None), list) and t.spec_choice:
                    return t
    return None


def is_open(game):
    return pending(game) is not None


def options(game):
    t = pending(game)
    return [PATHS[p] for p in t.spec_choice] if t is not None else []


def choose(game, index):
    t = pending(game)
    if t is None or not 0 <= index < len(t.spec_choice):
        return False
    return assign(t, t.spec_choice[index])


def restore(tower, spec, choice):
    if not eligible(tower):
        return
    if spec and assign(tower, spec):
        return
    tower.spec_choice = [p for p in (choice or []) if p in LINES[tower.base_type]]


# ---------- stats ----------

_DMG = {"scatter": 0.85, "arc": 0.9, "fan": 0.9, "firewall": 0.85,
        "blowtorch": 0.5, "overclock": 0.5, "broadcast": 0.9, "choke": 0.85}
_RANGE = {"arc": -1, "blowtorch": -4, "fan": -2}


def apply_stats(tower):
    p = pid(tower)
    if p is None:
        return
    cap = capped(tower)
    mult = {("fan", True): 0.7}.get((p, cap), _DMG.get(p, 1.0))
    tower.dmg = max(1, int(round(tower.dmg * mult)))
    delta = _RANGE.get(p, 0)
    tower.range = max(1, tower.range + delta)


def chain_reach(tower, reach):
    p = pid(tower)
    if p == "overclock":
        return max(1, reach - 3)
    if p == "broadcast":
        return reach + (8 if capped(tower) else 5)
    return reach


def beam_offsets(tower):
    if pid(tower) != "fan":
        return (0,)
    return (0, -1, 1, -2, 2) if capped(tower) else (0, -1, 1)


def ramp(tower):
    """(ramp frames, cap, grace frames) for a path beam, or None."""
    p = pid(tower)
    if p not in ("overload", "hot_swap", "purge"):
        return None
    from config import RAMP_CONFIG
    frames, cap = int(RAMP_CONFIG.get("ramp_frames", 200)), float(RAMP_CONFIG.get("cap_mult", 3.0))
    grace = int(RAMP_CONFIG.get("grace_frames", 20))
    top = capped(tower)
    if p == "overload":
        return (400, 6.0, grace + 80) if top else (400, 5.0, grace)
    if p == "hot_swap":
        return (60 if top else 80), 2.5, grace
    return frames, 2.5, grace


def ramp_start(tower):
    from config import RAMP_CONFIG
    return 0.5 if pid(tower) == "overload" else float(RAMP_CONFIG.get("start_mult", 1.0))


def snipe(tower, profile):
    p = pid(tower)
    top = capped(tower)
    if p == "executioner":
        profile["dmg"] = int(profile["dmg"] * 2.8)
        profile["cooldown"] = int(round(profile["cooldown"] * 2.0))
    elif p == "volley":
        profile["dmg"] = int(profile["dmg"] * 0.35)
        profile["shots"] = 6 if top else 4
    elif p == "sentinel":
        profile["dmg"] = int(profile["dmg"] * 0.6)
        profile["cooldown"] = max(1, int(round(profile["cooldown"] * 0.75)))
    return profile


def scan(tower, profile):
    p = pid(tower)
    top = capped(tower)
    if p == "lock_on":
        profile["targets"] = 1
        profile["pct"] = 85 if top else 70
        profile["range"] = max(1, profile["range"] - 2)
        if top:
            profile["strip"] = 1.0
    elif p == "sweep":
        profile["targets"] += 12 if top else 6
        profile["pct"] = 23 if top else 20
        profile["pulse"] = max(1, profile["pulse"] * 2 // 3)
        profile["slow"] = 0
    elif p == "warden":
        profile["targets"] = max(1, profile["targets"] - 3)
        profile["slow"] = 45
    return profile


# ---------- combat helpers ----------

def living(game):
    return [e for e in getattr(game, "enemies", None) or []
            if getattr(e, "alive", False) and not getattr(e, "leaked", False) and e.get_position()]


def is_assim(e):
    return getattr(e, "enemy_type", "") == "Assimilator"


def latched(e):
    return bool(getattr(e, "is_latched", False))


def nearby(game, origin, reach, skip=()):
    """Living enemies within reach of a tile, nearest first."""
    taken = {id(e) for e in skip}
    out = []
    for e in living(game):
        if id(e) in taken:
            continue
        x, y = e.get_position()
        d = abs(x - origin[0]) + abs(y - origin[1])
        if d <= reach:
            out.append((d, -int(getattr(e, "position_index", 0)), len(out), e))
    out.sort(key=lambda row: row[:3])
    return [row[3] for row in out]


def hit(tower, enemy, dmg, tags):
    return tower._damage_enemy(enemy, max(1, int(dmg)), tags)


def jam(enemy, frames, sever=False):
    if not is_assim(enemy) or not getattr(enemy, "alive", False):
        return
    if sever and latched(enemy):
        board = getattr(getattr(enemy, "game", None), "board", None)
        enemy.unlatch(getattr(board, "wall_manager", None))
    if "jam" not in enemy.debuffs and (sever or getattr(enemy, "jam_immune_frames", 0) <= 0):
        enemy.debuffs["jam"] = {"amount": 1, "frames_left": frames, "free": True}


def drain_soak(enemy, share):
    if latched(enemy):
        enemy.assimilate_progress = max(0.0, enemy.assimilate_progress - share)


def state(tower):
    s = getattr(tower, "spec_state", None)
    if s is None:
        s = tower.spec_state = {}
    return s


def reset_for_wave(tower):
    if getattr(tower, "spec", None):
        tower.spec_state = {}


# ---------- Plasma ----------

def on_bend(enemy):
    """True when the enemy is within BEND_SPAN steps of a corner in its path."""
    path, i = getattr(enemy, "path", None) or [], int(getattr(enemy, "position_index", 0) or 0)
    for c in range(max(1, i - BEND_SPAN), min(len(path) - 1, i + BEND_SPAN + 1)):
        a, b, d = path[c - 1], path[c], path[c + 1]
        if (b[0] - a[0], b[1] - a[1]) != (d[0] - b[0], d[1] - b[1]):
            return True
    return False


def fire_plasma(tower, frame, game, tags):
    from config import TOWER_CONFIG
    from core.targeting import pick_targets
    p, top = pid(tower), capped(tower)
    count = {"scatter": 6, "lance": 2}.get(p) or max(1, int(TOWER_CONFIG.get("plasma_burst_count", 3) or 1))
    targets = pick_targets(tower._enemies_in_range(game, tower.range), tower.target_mode, count)
    if not targets:
        return None
    spots = [t.get_position() for t in targets]
    killed = False
    if p == "lance":
        first = targets[0]
        boost = 1.25 if top else 1.0
        shots = [(first, boost)] * (count - len(targets) + 1) + [(t, 1.0) for t in targets[1:]]
        for t, m in shots:
            if t.alive:
                killed |= bool(hit(tower, t, tower.dmg * m, tags))
    else:
        bends = [p == "arc" and on_bend(t) for t in targets]
        for t, bent in zip(targets, bends):
            killed |= bool(hit(tower, t, tower.dmg, tags))
            if bent and t.alive:
                t.apply_debuff("slow", BEND_SLOW, 40)
        if p == "arc" or top:
            share = 0.75 if p == "arc" and top else JUMP_SHARE[p]
            struck = list(targets)
            for spot, bent in zip(list(spots), bends):
                jump = nearby(game, spot, BEND_REACH if bent else JUMP_REACH, struck)[:1]
                for e in jump:
                    struck.append(e)
                    spots.append(e.get_position())
                    killed |= bool(hit(tower, e, tower.dmg * share, tags))
                    if p == "arc" and e.alive:
                        e.apply_debuff("slow", BEND_SLOW if bent else 20, 40)
                    if p == "arc" and top:
                        tower._stun_enemy(e)
    tower._commit_shot()
    tower._apply_stun_upgrades(targets, game)
    tower.last_shot_target = spots[0]
    tower.last_shot_targets = spots
    tower.last_shot_frame = frame
    tower.last_shot_style = "burst"
    return targets[0], killed


# ---------- Neural ----------

def beam_priority(tower, nearby_enemies):
    """Target a Purge beam must switch to, or None."""
    if pid(tower) != "purge":
        return None
    from core.targeting import pick_target
    stuck = [e for e in nearby_enemies if latched(e)]
    if not stuck and capped(tower):
        stuck = [e for e in nearby_enemies if is_assim(e)]
    return pick_target(stuck, tower.target_mode) if stuck else None


def beam_start(tower, frame, target=None):
    """Ramp start frame for a new lock."""
    from core.path_traits import headstart
    carry = state(tower).pop("carry", 0) + headstart(tower, target, ramp(tower)[0])
    return frame - carry


def beam_shot(tower, target, held):
    """(multiplier, progress) for one path beam shot."""
    from config import RAMP_CONFIG
    frames, cap, _g = ramp(tower)
    if pid(tower) == "purge" and (latched(target) or (capped(tower) and is_assim(target))):
        return float(RAMP_CONFIG.get("cap_mult", 3.0)), 1.0
    start = ramp_start(tower)
    prog = min(1.0, max(0, held) / max(1, frames))
    return start + (cap - start) * prog, prog


def beam_kill(tower, target, held, game, latch_at):
    p, top = pid(tower), capped(tower)
    if p == "hot_swap":
        frames = ramp(tower)[0]
        state(tower)["carry"] = int(min(held, frames) * (1.0 if top else 0.75))
    elif p == "purge" and top and latch_at is not None:
        for e in living(game):
            if latched(e) and e.latch_target == latch_at:
                drain_soak(e, 0.5)


# ---------- Thermal and Router ----------

def line_tiles(tower, width, height, origin=None):
    ox, oy = origin if origin is not None else (tower.x, tower.y)
    dx, dy = tower.aim_delta()
    px, py = -dy, dx
    out = []
    for off in beam_offsets(tower):
        for dist in range(1, max(1, int(tower.range)) + 1):
            x, y = ox + dx * dist + px * off, oy + dy * dist + py * off
            if not (0 <= x < width and 0 <= y < height):
                break
            out.append((x, y))
    return out


def focus(tower, game, tiles):
    """The enemy an Overclock chain concentrates on."""
    if pid(tower) != "overclock":
        return None
    grid = game.enemy_grid
    seen = [e for x, y in tiles if 0 <= x < len(grid[0]) and 0 <= y < len(grid)
            for e in grid[y][x] if e.alive and not e.leaked]
    return max(seen, key=lambda e: e.max_health, default=None)


def area_hit(tower, enemy, tags, first=False):
    """One hit from a path line or chain."""
    p, top = pid(tower), capped(tower)
    mult = 1.0
    stuck = latched(enemy)
    if p == "blowtorch" and first:
        mult = 4.0  # 0.5 x 4 = 200%
        if top:
            s = state(tower)
            n = s.get("n", 0) + 1 if s.get("on") is enemy else 0
            s["on"], s["n"] = enemy, n
            mult *= 1 + min(0.25, 0.05 * n)
    elif p == "firewall" and stuck:
        mult = 3.0 if top else 2.0
    elif p == "overclock" and first:
        mult = 5.0 if top else 4.0
    elif p == "choke" and stuck:
        mult = 2.5
    killed = hit(tower, enemy, tower.dmg * mult, tags)
    if not killed:
        if p == "firewall":
            enemy.apply_debuff("slow", 40, 60)
            if top:
                drain_soak(enemy, 0.02)
        elif p == "choke":
            enemy.apply_debuff("slow", 50 if top else 35, 40)
            if top and stuck:
                drain_soak(enemy, 0.02)
    return killed


# ---------- Quantum ----------

def snipe_targets(tower, enemies, count, pick):
    if pid(tower) != "sentinel":
        return pick(tower, enemies, count)
    from core.targeting import rank_enemies
    hunters = [e for e in rank_enemies(enemies, "assimilator") if is_assim(e)]
    hunters.sort(key=lambda e: 0 if latched(e) else 1)
    return hunters[:count] if hunters else pick(tower, enemies, count)


def toughest(enemy, game):
    """True when no living enemy on the map has more max HP. Ties all count."""
    return all(e.max_health <= enemy.max_health for e in living(game))


def snipe_hit(tower, target, game, tags):
    p, top = pid(tower), capped(tower)
    dmg = tower.dmg
    if p == "executioner" and top and toughest(target, game):
        dmg = int(dmg * HEADHUNT_MULT)
    killed = tower._damage_enemy(target, dmg, tags)
    if p == "sentinel" and not killed:
        jam(target, 160 if top else 80, sever=top)
    return killed


# ---------- Scanner ----------

def scan_mode(tower, enemies):
    if pid(tower) == "warden" and any(is_assim(e) for e in enemies):
        return "assimilator"
    return tower.target_mode


def after_mark(tower, enemy, profile):
    from core.path_traits import on_mark
    on_mark(tower, enemy)
    if pid(tower) == "warden" and capped(tower) and is_assim(enemy):
        if latched(enemy):
            enemy.debuffs.pop("jam", None)
        jam(enemy, profile["frames"] * 2, sever=True)
        if "jam" in enemy.debuffs:
            enemy.debuffs["jam"]["frames_left"] = profile["frames"] * 2
            enemy.debuffs["jam"]["free"] = True


# ---------- text ----------

def inspector_lines(tower):
    path = of(tower)
    if path is None:
        return []
    lines = [f"Path: {path.name}", f"{path.gain} {path.cost}"]
    if capped(tower):
        lines.append(f"{path.cap_name}: {path.cap}")
    else:
        lines.append(f"T5 {path.cap_name}: {path.cap}")
    return lines
