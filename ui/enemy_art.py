"""Procedural enemy sprites: green and black cyber-bugs, one silhouette per type.

Sprites face up. Shapes are authored in a 64x64 space and drawn supersampled.
"""
from __future__ import annotations

import math

import pygame

INK = (6, 10, 8)
EYE = (225, 255, 225)

# (shell, light). Every type stays in the green family; Assimilator keeps a violet eye for latching.
PALETTE = {
    "Drone": ((14, 62, 34), (50, 225, 110)),
    "Scout": ((16, 70, 52), (140, 255, 190)),
    "Harvester": ((52, 64, 14), (175, 225, 60)),
    "Adaptor": ((10, 64, 60), (50, 225, 185)),
    "Assimilator": ((22, 48, 30), (90, 240, 90)),
}
LATCH = (225, 100, 255)

# Relative size on the board.
SCALE = {"Drone": 0.95, "Scout": 0.9, "Harvester": 1.08, "Adaptor": 1.0, "Assimilator": 1.12}

_CACHE = {}


class _Pen:
    def __init__(self, px):
        self.k = px / 64.0
        self.surf = pygame.Surface((px, px), pygame.SRCALPHA)

    def p(self, pts):
        return [(x * self.k, y * self.k) for x, y in pts]

    def w(self, v):
        return max(1, int(round(v * self.k)))

    def poly(self, pts, fill, edge=None, width=3):
        pts = self.p(pts)
        if edge:
            pygame.draw.polygon(self.surf, INK, pts)
            pygame.draw.lines(self.surf, INK, True, pts, self.w(width + 4))
            for q in pts:
                pygame.draw.circle(self.surf, INK, q, self.w(width + 4) // 2)
        pygame.draw.polygon(self.surf, fill, pts)
        if edge:
            pygame.draw.lines(self.surf, edge, True, pts, self.w(width))
            for q in pts:
                pygame.draw.circle(self.surf, edge, q, max(1, self.w(width) // 2))

    def line(self, pts, color, width=3, ink=False):
        pts = self.p(pts)
        for col, wd in (((INK, width + 4), (color, width)) if ink else ((color, width),)):
            pygame.draw.lines(self.surf, col, False, pts, self.w(wd))
            for q in pts:
                pygame.draw.circle(self.surf, col, q, max(1, self.w(wd) // 2))

    def dot(self, c, r, color):
        pygame.draw.circle(self.surf, color, (c[0] * self.k, c[1] * self.k), max(1, r * self.k))

    def both(self, pts, color, width=3, ink=True):
        self.line(pts, color, width, ink)
        self.line([(64 - x, y) for x, y in pts], color, width, ink)


def _ngon(n, r, cx=32, cy=32, rot=-90):
    return [(cx + r * math.cos(math.radians(rot + i * 360 / n)), cy + r * math.sin(math.radians(rot + i * 360 / n)))
            for i in range(n)]


def _drone(p, shell, light):
    """Round beetle with six stubby legs and a split shell."""
    for y, dy in ((24, -8), (33, 0), (42, 8)):
        p.both([(22, y), (11, y + dy * 0.4), (7, y + dy)], light, 3)
    p.both([(28, 16), (23, 7)], light, 2.5)
    body = [(32 + 16 * math.cos(a / 12 * math.pi), 34 + 20 * math.sin(a / 12 * math.pi)) for a in range(24)]
    p.poly(body, shell, light, 3.5)
    p.line([(18, 27), (32, 31), (46, 27)], light, 2.5)
    p.line([(32, 31), (32, 52)], light, 2.5)
    p.line([(24, 21), (29, 23)], EYE, 4)
    p.line([(40, 21), (35, 23)], EYE, 4)
    p.both([(27, 36), (23, 40), (23, 45)], light, 2.5, False)


def _scout(p, shell, light):
    """Narrow dart with swept wings and speed streaks."""
    p.both([(24, 50), (22, 60)], light, 2.5)
    p.line([(32, 46), (32, 58)], light, 2.5, True)
    p.poly([(32, 5), (40, 26), (58, 50), (38, 42), (32, 48), (26, 42), (6, 50), (24, 26)], shell, light, 3.5)
    p.poly([(32, 14), (36, 30), (32, 38), (28, 30)], light)
    p.dot((32, 28), 2.5, EYE)


def _harvester(p, shell, light):
    """Wide armored crab with front pincers and plated back."""
    p.both([(18, 24), (8, 16), (12, 6), (20, 10)], light, 5)
    p.both([(14, 40), (6, 46)], light, 3.5)
    p.both([(16, 48), (10, 57)], light, 3.5)
    p.poly([(18, 20), (46, 20), (56, 32), (52, 50), (42, 57), (22, 57), (12, 50), (8, 32)], shell, light, 4)
    p.line([(14, 35), (50, 35)], light, 3)
    p.line([(16, 45), (48, 45)], light, 3)
    p.line([(26, 27), (38, 27)], EYE, 3.5)


def _adaptor(p, shell, light):
    """Diamond virus with knobbed spikes and a hollow core."""
    for x, y in ((32, 7), (57, 32), (32, 57), (7, 32)):
        p.line([(32, 32), (x, y)], light, 3, True)
        p.dot((x, y), 6, INK)
        p.dot((x, y), 4, light)
    for x, y in ((14, 14), (50, 14), (50, 50), (14, 50)):
        p.line([(32, 32), (x, y)], light, 2.5, True)
    p.poly(_ngon(4, 20), shell, light, 3.5)
    p.poly(_ngon(4, 10), INK)
    p.poly(_ngon(4, 5.5), EYE)


def _assimilator(p, shell, light):
    """Cube-like core with circuit traces, a single eye, and injection tendrils."""
    p.both([(24, 16), (20, 8), (26, 4)], light, 3)
    p.both([(14, 26), (5, 22)], light, 3)
    p.both([(14, 40), (5, 46), (9, 54)], light, 3)
    p.both([(26, 50), (24, 60)], light, 3)
    p.poly([(20, 13), (44, 13), (52, 21), (52, 45), (44, 53), (20, 53), (12, 45), (12, 21)], shell, light, 4)
    p.line([(16, 33), (22, 33)], light, 2.5)
    p.line([(42, 33), (48, 33)], light, 2.5)
    p.line([(32, 43), (32, 49)], light, 2.5)
    p.line([(32, 17), (32, 23)], light, 2.5)
    for c in ((21, 22), (43, 44), (21, 44), (43, 22)):
        p.dot(c, 2.5, light)
    p.dot((32, 33), 11, INK)
    p.dot((32, 33), 8, LATCH)
    p.dot((32, 33), 3.5, (255, 235, 255))


_DRAW = {"Drone": _drone, "Scout": _scout, "Harvester": _harvester, "Adaptor": _adaptor, "Assimilator": _assimilator}


def has_art(name):
    return name in _DRAW


def accent(name):
    return PALETTE.get(name, (None, (0, 200, 80)))[1]


def sprite(name, size, facing=(0, -1)):
    """Cached sprite of `size` pixels, turned to face `facing`."""
    size = max(8, int(size))
    key = (name, size, facing)
    hit = _CACHE.get(key)
    if hit is not None:
        return hit
    if facing != (0, -1):
        angle = {(1, 0): -90, (0, 1): 180, (-1, 0): 90}.get(facing, 0)
        out = pygame.transform.rotate(sprite(name, size), angle)
    else:
        pen = _Pen(max(128, size * 3))
        _DRAW[name](pen, *PALETTE[name])
        out = pygame.transform.smoothscale(pen.surf, (size, size))
    if len(_CACHE) > 200:
        _CACHE.clear()
    _CACHE[key] = out
    return out


def facing_of(enemy):
    """Direction the enemy is walking along its path."""
    path = getattr(enemy, "path", None) or []
    i = getattr(enemy, "position_index", 0)
    if len(path) < 2 or not 0 <= i < len(path):
        return (0, -1)
    a, b = (path[i], path[i + 1]) if i + 1 < len(path) else (path[i - 1], path[i])
    d = ((b[0] > a[0]) - (b[0] < a[0]), (b[1] > a[1]) - (b[1] < a[1]))
    return d if (d[0] == 0) != (d[1] == 0) else (0, -1)
