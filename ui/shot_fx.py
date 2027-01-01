"""Plasma split-orb, Scanner sweep, and Quantum sniper effects. Drawing only; combat never reads this."""
import math

import pygame

PLASMA_FRAMES = 12   # one full orb animation, 0.3s at 1x
PLASMA_SPLIT = 0.4   # share of the flight spent as a single orb
PLASMA_FLIGHT = 9    # frames until impact; the rest is the impact pop
SCAN_FRAMES = 28     # 0.7s at 1x

SCAN_RED = (255, 50, 55)
SCAN_LIGHT = (255, 120, 120)
INK = (10, 10, 14)


def _lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def plasma_volley(tower, frame):
    """(age, target tiles) of the orb in flight. Shots fired mid-flight don't restart it."""
    volley = getattr(tower, "fx_volley", None)
    if volley is not None:
        age = frame - volley[0]
        if 0 <= age < PLASMA_FRAMES:
            return age, volley[1]
    shot = int(getattr(tower, "last_shot_frame", 0) or 0)
    targets = [tuple(p) for p in (getattr(tower, "last_shot_targets", None) or []) if p]
    if getattr(tower, "last_shot_style", None) != "burst" or not targets:
        return None
    if not 0 <= frame - shot < PLASMA_FRAMES or (volley is not None and volley[2] == shot):
        return None
    tower.fx_volley = (frame, targets, shot)
    return 0, targets


def plasma_path(origin, targets, t):
    """(split point, orb positions) at flight progress t in 0..1."""
    if len(targets) == 1:
        return None, [_lerp(origin, targets[0], t)]
    mid = (sum(p[0] for p in targets) / len(targets), sum(p[1] for p in targets) / len(targets))
    split = _lerp(origin, mid, 0.45)
    if t < PLASMA_SPLIT:
        return split, [_lerp(origin, split, t / PLASMA_SPLIT)]
    u = (t - PLASMA_SPLIT) / (1 - PLASMA_SPLIT)
    return split, [_lerp(split, p, u) for p in targets]


def _orb(surf, pos, radius, color):
    c = (int(pos[0]), int(pos[1]))
    r = max(2, int(radius))
    glow = pygame.Surface((r * 4, r * 4), pygame.SRCALPHA)
    pygame.draw.circle(glow, (*color, 70), (r * 2, r * 2), r * 2)
    surf.blit(glow, (c[0] - r * 2, c[1] - r * 2))
    pygame.draw.circle(surf, color, c, r)
    pygame.draw.circle(surf, (255, 235, 248), c, max(1, r // 2))


def _trail(surf, a, b, color, width):
    if math.dist(a, b) < 1:
        return
    x0, y0 = int(min(a[0], b[0])) - 4, int(min(a[1], b[1])) - 4
    layer = pygame.Surface((int(abs(a[0] - b[0])) + 9, int(abs(a[1] - b[1])) + 9), pygame.SRCALPHA)
    pygame.draw.line(layer, (*color, 150), (a[0] - x0, a[1] - y0), (b[0] - x0, b[1] - y0), width)
    surf.blit(layer, (x0, y0))


def draw_plasma(surf, origin, targets, age, color, tile):
    """One orb leaves the tower, splits, and each piece pops on its target."""
    size = max(5.0, tile * 0.22)
    t = min(1.0, (age + 1) / PLASMA_FLIGHT)
    split, orbs = plasma_path(origin, targets, t)
    if age >= PLASMA_FLIGHT:
        k = (age - PLASMA_FLIGHT + 1) / (PLASMA_FRAMES - PLASMA_FLIGHT)
        for x, y in targets:
            r = int(tile * (0.25 + 0.25 * k))
            layer = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
            alpha = int(255 * (1.2 - k * 0.8))
            pygame.draw.circle(layer, (*color, alpha // 4), (r + 2, r + 2), r)
            pygame.draw.circle(layer, (*color, alpha), (r + 2, r + 2), r, 2)
            surf.blit(layer, (int(x) - r - 2, int(y) - r - 2))
        return
    if split is None or t < PLASMA_SPLIT:
        _trail(surf, origin, orbs[0], color, 3)
        _orb(surf, orbs[0], size, color)
        return
    _trail(surf, origin, split, color, 3)
    for orb in orbs:
        _trail(surf, split, orb, color, 2)
    pygame.draw.circle(surf, color, (int(split[0]), int(split[1])), max(2, int(size * 0.5)), 1)
    for orb in orbs:
        _orb(surf, orb, size * 0.8, color)


def draw_outline(surf, rects, fill, edge, width=2, skip=()):
    """Light fill over a set of tiles with only the outer boundary stroked."""
    cells = dict(rects)
    if not cells:
        return
    box = list(cells.values())[0].unionall(list(cells.values()))
    layer = pygame.Surface(box.size, pygame.SRCALPHA)
    for cell, rect in cells.items():
        if cell not in skip:
            layer.fill(fill, rect.move(-box.x, -box.y))
    for (gx, gy), rect in cells.items():
        r = rect.move(-box.x, -box.y)
        for (dx, dy), (a, b) in (
            ((0, -1), (r.topleft, r.topright)), ((0, 1), (r.bottomleft, r.bottomright)),
            ((-1, 0), (r.topleft, r.bottomleft)), ((1, 0), (r.topright, r.bottomright)),
        ):
            if (gx + dx, gy + dy) not in cells:
                pygame.draw.line(layer, edge, (min(a[0], r.right - 1), min(a[1], r.bottom - 1)),
                                 (min(b[0], r.right - 1), min(b[1], r.bottom - 1)), width)
    surf.blit(layer, box)


def draw_scan_sweep(surf, rects, center, extent, age, color=SCAN_RED):
    """A diamond wavefront expands while a radar arm turns once, clipped to the live tiles."""
    rects_l = list(dict(rects).values())
    if not rects_l:
        return
    box = rects_l[0].unionall(rects_l)
    layer = pygame.Surface(box.size, pygame.SRCALPHA)
    cx, cy = center[0] - box.x, center[1] - box.y
    t = (age + 1) / SCAN_FRAMES
    fade = 1.0 if t < 0.7 else max(0.0, (1 - t) / 0.3)
    reach = max(1.0, extent)

    arm = t * 2 * math.pi
    far = reach * 1.5
    for i in range(8, 0, -1):
        a0, a1 = arm - i * 0.14, arm - (i - 1) * 0.14
        pts = [(cx, cy)] + [(cx + far * math.cos(a), cy + far * math.sin(a)) for a in (a0, a1)]
        pygame.draw.polygon(layer, (*color, int((90 - i * 10) * fade)), pts)

    front = t * reach
    for i in range(6, -1, -1):
        d = front - i * 5
        if d <= 2:
            continue
        pts = [(cx + d, cy), (cx, cy + d), (cx - d, cy), (cx, cy - d)]
        pygame.draw.polygon(layer, (*color, int((210 if i == 0 else 110 - i * 16) * fade)), pts, 3 if i == 0 else 6)

    mask = pygame.Surface(box.size, pygame.SRCALPHA)
    for rect in rects_l:
        mask.fill((255, 255, 255, 255), rect.move(-box.x, -box.y))
    layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(layer, box)


def draw_debuff(surf, center, size, mark, jammed=False):
    """Red scan lines over the enemy and a cracked-shield badge at its side."""
    cx, cy = int(center[0]), int(center[1])
    half = size // 2
    layer = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(layer, (*SCAN_RED, 85), (half, half), half)
    for y in range(3, size - 2, 4):
        inset = int(half - math.sqrt(max(0, half * half - (y - half) ** 2)))
        pygame.draw.line(layer, (*SCAN_LIGHT, 190), (inset, y), (size - inset, y))
    surf.blit(layer, (cx - half, cy - half))

    s = max(7, int(size * 0.36))
    bx, by = cx + half + s // 2, cy + half // 3
    shield = [(bx - s, by - s), (bx + s, by - s), (bx + s, by), (bx, by + s + 2), (bx - s, by)]
    pygame.draw.polygon(surf, SCAN_RED, shield)
    pygame.draw.polygon(surf, INK, shield, 1)
    if mark.get("strip", 0) > 0:
        pygame.draw.lines(surf, INK, False, [(bx + 1, by - s), (bx - 2, by - s // 3), (bx + 2, by), (bx, by + s)], 2)
    else:
        pygame.draw.lines(surf, (255, 240, 240), False, [(bx - s // 2, by - s // 2), (bx, by + 1), (bx + s // 2, by - s // 2)], 2)
    if jammed:
        pygame.draw.line(surf, (255, 240, 240), (bx - s - 1, by - s - 3), (bx + s + 1, by - s - 3), 2)


SNIPE_FRAMES = 20    # 0.5s at 1x
SNIPE_GOLD = (255, 200, 50)


def draw_reticle(surf, center, radius, color=SNIPE_GOLD, width=2):
    """Ring with four ticks crossing it."""
    cx, cy, r = int(center[0]), int(center[1]), max(5, int(radius))
    inner, outer = int(r * 0.55), int(r * 1.35)
    ticks = [((cx + dx * inner, cy + dy * inner), (cx + dx * outer, cy + dy * outer))
             for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    for col, w in ((INK, width + 2), (color, width)):
        pygame.draw.circle(surf, col, (cx, cy), r + (1 if col == INK else 0), w)
        for a, b in ticks:
            pygame.draw.line(surf, col, a, b, w)


def draw_snipe_line(surf, origin, target, age, color=SNIPE_GOLD):
    """Thin tracer that fades out."""
    fade = max(0.0, 1.0 - age / SNIPE_FRAMES)
    x0, y0 = int(min(origin[0], target[0])) - 6, int(min(origin[1], target[1])) - 6
    layer = pygame.Surface((int(abs(origin[0] - target[0])) + 13, int(abs(origin[1] - target[1])) + 13), pygame.SRCALPHA)
    a, b = (origin[0] - x0, origin[1] - y0), (target[0] - x0, target[1] - y0)
    pygame.draw.line(layer, (*color, int(90 * fade)), a, b, 6)
    pygame.draw.line(layer, (*color, int(255 * fade)), a, b, 3)
    pygame.draw.line(layer, (255, 250, 225, int(255 * fade)), a, b, 1)
    surf.blit(layer, (x0, y0))


def draw_snipe_impact(surf, center, age, color, tile):
    """A reticle snaps shut on the target and sparks fly off it."""
    t = min(1.0, age / SNIPE_FRAMES)
    r = tile * (0.75 - 0.3 * min(1.0, t * 3))
    if t < 0.8:
        draw_reticle(surf, center, r, color, 3 if t < 0.4 else 2)
    cx, cy = center
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        d0, d1 = r * (0.8 + t), r * (1.2 + t)
        pygame.draw.line(surf, color, (int(cx + d0 * math.cos(a)), int(cy + d0 * math.sin(a))),
                         (int(cx + d1 * math.cos(a)), int(cy + d1 * math.sin(a))), 2)


def draw_charge_bar(surf, rect, share, color=SNIPE_GOLD):
    """Bar along the top of the tower that fills as the next shot charges."""
    rect = pygame.Rect(rect)
    h = max(4, min(7, rect.h // 6))
    bar = pygame.Rect(rect.x, rect.y - h // 2, rect.w, h)
    pygame.draw.rect(surf, INK, bar)
    fill = bar.inflate(-2, -2)
    fill.w = int(fill.w * min(1.0, max(0.0, share)))
    if fill.w > 0:
        pygame.draw.rect(surf, (255, 245, 200) if share >= 1.0 else color, fill)


def draw_beam(surf, origin, target, share, color, zoom=1.0):
    """Beam that thickens and brightens with ramp progress (0..1)."""
    share = min(1.0, max(0.0, share))
    width = max(2, int(round((2 + 9 * share) * zoom)))
    a, b = (int(origin[0]), int(origin[1])), (int(target[0]), int(target[1]))
    pygame.draw.line(surf, color, a, b, width)
    if share > 0.15:
        core = tuple(int(c + (255 - c) * share) for c in color)
        pygame.draw.line(surf, core, a, b, max(1, width // 3))
    pygame.draw.circle(surf, color, b, max(4, width + 2), 2)
