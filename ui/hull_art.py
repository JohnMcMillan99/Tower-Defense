"""Original procedural backdrops: a machine cube lit from within, and hull plating."""
from __future__ import annotations

import math
import random

import pygame

from ui import chrome
from ui.chrome import SWARM, VOID, mix


def _face(n, seed, shade):
    s = pygame.Surface((n, n))
    base = tuple(int(c * shade) for c in (62, 66, 64))
    chrome.greeble(s, s.get_rect(), seed, base=base, glow=SWARM, density=1.6, scale=n / 520)
    rng = random.Random(seed)
    # Short recessed trenches, broken up by crossing struts.
    for _ in range(7):
        t, ln = max(4, n // 45), rng.randrange(n // 6, n // 2)
        r = pygame.Rect(rng.randrange(n - ln), rng.randrange(n - t), ln, t)
        flip = rng.random() < 0.5
        strip = pygame.Surface((ln + 6, t + 6))
        strip.fill((3, 4, 4))
        strip.fill(mix(SWARM, (0, 0, 0), 0.6), (3, 3, ln, t))
        strip.fill(mix(SWARM, (0, 0, 0), 0.15), (3, 3 + t // 3, ln, max(1, t // 3)))
        x = 3
        while x < ln:
            strip.fill(base if rng.random() < 0.6 else (3, 4, 4), (x, 0, rng.randint(2, 9), t + 6))
            x += rng.randint(8, 40)
        s.blit(pygame.transform.rotate(strip, 90) if flip else strip, (r.y, r.x) if flip else r.topleft)
    for _ in range(9):
        w, h = rng.randrange(n // 12, n // 5), rng.randrange(n // 16, n // 7)
        r = pygame.Rect(rng.randrange(0, n - w), rng.randrange(0, n - h), w, h)
        slab = tuple(min(255, int(c * 1.1)) for c in base)
        s.fill((3, 4, 4), r.move(4, 5))
        chrome.greeble(s, r, rng.random(), base=slab, density=2.0, scale=n / 700)
        s.fill(mix(slab, (255, 255, 255), 0.2), (r.x, r.y, r.w, 2))
    return s


def _project(dst, face, o, u, v):
    """Map a square face onto the parallelogram o + u, o + v."""
    n = face.get_width()
    xs = [o[0], o[0] + u[0], o[0] + v[0], o[0] + u[0] + v[0]]
    ys = [o[1], o[1] + u[1], o[1] + v[1], o[1] + u[1] + v[1]]
    box = pygame.Rect(int(min(xs)), int(min(ys)), int(max(xs) - min(xs)) + 2, int(max(ys) - min(ys)) + 2)
    # Affine map through rotate + non-uniform scale is awkward, so shear column by column.
    steps = max(1, int(math.hypot(*u)))
    length = max(1, int(math.hypot(*v)))
    if abs(v[0]) < 0.5:  # side face: vertical columns
        for i in range(steps):
            f = i / steps
            col = pygame.transform.scale(face.subsurface((min(n - 1, int(f * n)), 0, 1, n)), (2, length))
            dst.blit(col, (int(o[0] + u[0] * f), int(o[1] + u[1] * f)))
        return
    # Top face: rows run along v, each row is a slanted strip.
    rows = max(1, int(abs(v[1]) + abs(u[1])))
    det = u[0] * v[1] - u[1] * v[0]
    for j in range(rows):
        y = box.y + j + 0.5
        # Solve for the span of this scanline inside the parallelogram.
        hits = []
        for (ax, ay), (bx, by) in (((0, 0), u), (u, (u[0] + v[0], u[1] + v[1])), ((u[0] + v[0], u[1] + v[1]), v), (v, (0, 0))):
            ay, by = ay + o[1], by + o[1]
            if (ay <= y < by) or (by <= y < ay):
                hits.append(o[0] + ax + (bx - ax) * (y - ay) / (by - ay))
        if len(hits) < 2:
            continue
        x0, x1 = int(min(hits)), int(max(hits))
        for x in range(x0, x1, 2):
            dx, dy = x - o[0], y - o[1]
            a = (dx * v[1] - dy * v[0]) / det
            b = (u[0] * dy - u[1] * dx) / det
            c = face.get_at((max(0, min(n - 1, int(a * n))), max(0, min(n - 1, int(b * n)))))
            dst.fill(c, (x, int(y), 2, 1))


def _glow(radius, color, strength=90):
    small = pygame.Surface((64, 64), pygame.SRCALPHA)
    for i in range(32, 0, -1):
        a = int(strength * (1 - i / 32) ** 2)
        pygame.draw.circle(small, (*color, a), (32, 32), i)
    return pygame.transform.smoothscale(small, (radius * 2, radius * 2))


def glow(radius, color=SWARM, strength=90):
    return chrome.cached(("glow", radius, color, strength), lambda: _glow(radius, color, strength))


def _cube(size):
    e = size * 0.5
    ax, ay = e * 0.92, e * 0.36
    bx, by = -e * 0.62, e * 0.42
    hgt = e * 0.95
    w, h = int(ax - bx) + 8, int(ay + by + hgt) + 8
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    top = (4 - bx, 4)
    left = (top[0] + bx, top[1] + by)
    right = (top[0] + ax, top[1] + ay)
    mid = (left[0] + ax, left[1] + ay)
    n = 360
    _project(s, _face(n, 11, 1.25), top, (ax, ay), (bx, by))
    _project(s, _face(n, 23, 1.0), left, (ax, ay), (0, hgt))
    _project(s, _face(n, 37, 0.62), mid, (-bx, -by), (0, hgt))
    down = lambda p: (p[0], p[1] + hgt)  # noqa: E731
    pygame.draw.lines(s, (90, 98, 96), False, [left, mid, right], 1)
    pygame.draw.line(s, (70, 78, 76), mid, down(mid), 1)
    pygame.draw.lines(s, (60, 110, 78), True, [top, right, down(right), down(mid), down(left), left], 1)
    # Ragged silhouette.
    edge = [top, right, down(right), down(mid), down(left), left]
    rng = random.Random(3)
    for (x0, y0), (x1, y1) in zip(edge, edge[1:] + edge[:1]):
        for _ in range(40):
            f = rng.random()
            v = rng.randint(22, 60)
            s.fill((v, v + 4, v + 2), (int(x0 + (x1 - x0) * f) - 2, int(y0 + (y1 - y0) * f) - 2, rng.randint(2, 6), rng.randint(2, 5)))
    # Recessed emitter on the lit face.
    cx, cy = int(left[0] + ax * 0.55), int(left[1] + ay * 0.55 + hgt * 0.45)
    r = max(5, int(size * 0.028))
    pygame.draw.circle(s, (5, 6, 6), (cx, cy), r + 10)
    for k in range(8):
        a = k * math.pi / 4
        pygame.draw.line(s, (80, 86, 84), (cx + math.cos(a) * (r + 3), cy + math.sin(a) * (r + 3)),
                         (cx + math.cos(a) * (r + 12), cy + math.sin(a) * (r + 12)), 4)
    pygame.draw.circle(s, (95, 102, 100), (cx, cy), r + 3, 2)
    s.blit(glow(r * 4, SWARM, 150), (cx - r * 4, cy - r * 4))
    pygame.draw.circle(s, (20, 120, 60), (cx, cy), r)
    pygame.draw.circle(s, SWARM, (cx, cy), max(2, r * 2 // 3))
    pygame.draw.circle(s, (225, 255, 230), (cx, cy), max(1, r // 3))
    return s


def cube(size):
    return chrome.cached(("cube", size), lambda: _cube(size))


def _backdrop(w, h, art):
    s = pygame.Surface((w, h))
    s.fill(VOID)
    rng = random.Random(5)
    for _ in range(w * h // 5000):
        v = rng.randint(30, 120)
        s.fill((v, v, v + 10), (rng.randrange(w), rng.randrange(h), 1, 1))
    band = 22
    for r, seed in (((0, 0, w, band), 1), ((0, h - band, w, band), 2), ((0, 0, band, h), 3), ((w - band, 0, band, h), 4)):
        chrome.greeble(s, r, seed, base=(44, 48, 52), glow=mix(SWARM, (0, 0, 0), 0.3), density=1.4, scale=0.6)
    pygame.draw.rect(s, chrome.STEEL_LO, (band, band, w - 2 * band, h - 2 * band), 2)
    if art:
        size = int(min(h * 0.95, w * 0.62))
        c = cube(size)
        cx, cy = int(w * 0.72), h // 2
        g = glow(int(size * 0.75), SWARM, 110)
        s.blit(g, g.get_rect(center=(cx, cy)))
        s.blit(c, c.get_rect(center=(cx, cy)))
    return s


def backdrop(size, art=True):
    return chrome.cached(("backdrop", tuple(size), art), lambda: _backdrop(size[0], size[1], art))


def _well(w, h):
    s = pygame.Surface((w, h))
    chrome.greeble(s, s.get_rect(), 77, base=(24, 27, 31), glow=(20, 70, 45), density=0.8, scale=1.3)
    s.fill((150, 150, 150), special_flags=pygame.BLEND_RGB_MULT)
    return s


def board_well(size):
    """Dim plating behind the centered board."""
    return chrome.cached(("well", tuple(size)), lambda: _well(max(1, size[0]), max(1, size[1])))
