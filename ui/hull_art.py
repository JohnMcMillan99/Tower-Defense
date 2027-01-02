"""Original procedural backdrops: an armored machine crawler, and hull plating."""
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


def _glow(radius, color, strength=90):
    small = pygame.Surface((64, 64), pygame.SRCALPHA)
    for i in range(32, 0, -1):
        a = int(strength * (1 - i / 32) ** 2)
        pygame.draw.circle(small, (*color, a), (32, 32), i)
    return pygame.transform.smoothscale(small, (radius * 2, radius * 2))


def glow(radius, color=SWARM, strength=90):
    return chrome.cached(("glow", radius, color, strength), lambda: _glow(radius, color, strength))


DARK = (4, 5, 5)


class _Hull:
    """Builds a machine from textured plates in unit coordinates around a center."""

    def __init__(self, size):
        self.n = size
        self.s = pygame.Surface((size, size), pygame.SRCALPHA)
        self.tex = [_alpha(_face(420, seed, k), size)
                    for seed, k in ((11, 1.35), (23, 0.95), (37, 0.6))]

    def p(self, x, y):
        return (self.n / 2 + x * self.n / 2, self.n / 2 + y * self.n / 2)

    def w(self, v):
        return max(1, int(v * self.n / 2))

    def plate(self, pts, tex=1, edge=(104, 112, 110), depth=0.018):
        poly = [self.p(*q) for q in pts]
        d = self.w(depth)
        pygame.draw.polygon(self.s, DARK, [(x + d * 0.6, y + d) for x, y in poly])
        pygame.draw.polygon(self.s, (24, 27, 27), [(x + d * 0.3, y + d * 0.5) for x, y in poly])
        xs, ys = [q[0] for q in poly], [q[1] for q in poly]
        box = pygame.Rect(int(min(xs)), int(min(ys)), int(max(xs) - min(xs)) + 2, int(max(ys) - min(ys)) + 2).clip(self.s.get_rect())
        if box.w < 1 or box.h < 1:
            return
        piece = self.tex[tex].subsurface(box).copy()
        mask = pygame.Surface(box.size, pygame.SRCALPHA)
        pygame.draw.polygon(mask, (255, 255, 255, 255), [(x - box.x, y - box.y) for x, y in poly])
        piece.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        self.s.blit(piece, box)
        pygame.draw.polygon(self.s, DARK, poly, 3)
        # Light catches the edges facing up and left.
        cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
        for a, b in zip(poly, poly[1:] + poly[:1]):
            mx, my = (a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy
            lit = -(mx * 0.6 + my * 0.8) / (math.hypot(mx, my) or 1)
            pygame.draw.line(self.s, mix((40, 44, 44), edge, max(0.0, lit)), a, b, 2 if lit > 0.3 else 1)

    def strut(self, a, b, wa, wb, tex=1):
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy)
        nx, ny = -dy / ln, dx / ln
        m = (a[0] + dx * 0.3, a[1] + dy * 0.3)
        wm = max(wa, wb) * 1.25
        self.plate([(a[0] + nx * wa, a[1] + ny * wa), (m[0] + nx * wm, m[1] + ny * wm), (b[0] + nx * wb, b[1] + ny * wb),
                    (b[0] - nx * wb, b[1] - ny * wb), (m[0] - nx * wm, m[1] - ny * wm), (a[0] - nx * wa, a[1] - ny * wa)], tex)

    def vein(self, pts, width=0.012):
        poly = [self.p(*q) for q in pts]
        pygame.draw.lines(self.s, DARK, False, poly, self.w(width) * 3)
        pygame.draw.lines(self.s, mix(SWARM, (0, 0, 0), 0.45), False, poly, self.w(width) * 2)
        pygame.draw.lines(self.s, SWARM, False, poly, self.w(width))

    def lamp(self, x, y, r):
        c, r = self.p(x, y), max(2, self.w(r))
        pygame.draw.circle(self.s, DARK, c, r + max(2, r // 2))
        pygame.draw.circle(self.s, (96, 104, 102), c, r + max(2, r // 2), 2)
        pygame.draw.circle(self.s, (18, 110, 56), c, r)
        pygame.draw.circle(self.s, SWARM, c, max(1, r * 2 // 3))
        pygame.draw.circle(self.s, (225, 255, 230), c, max(1, r // 3))
        self.s.blit(glow(r * 3, SWARM, 130), (c[0] - r * 3, c[1] - r * 3))


def _alpha(face, size):
    out = pygame.Surface((size, size), pygame.SRCALPHA)
    out.blit(pygame.transform.smoothscale(face, (size, size)), (0, 0))
    return out


def _mirror(pts, side):
    return [(x * side, y) for x, y in pts]


def _crawler(size):
    """A colossal armored crawler seen from above, its core burning between split carapace plates."""
    h = _Hull(size)
    legs = [((0.2, -0.28), (0.55, -0.5), (0.66, -0.9)), ((0.26, -0.1), (0.7, -0.2), (0.95, -0.42)),
            ((0.26, 0.1), (0.7, 0.2), (0.93, 0.5)), ((0.2, 0.3), (0.52, 0.52), (0.56, 0.92))]
    for side in (-1, 1):
        for a, b, c in legs:
            a, b, c = _mirror((a, b, c), side)
            h.strut(b, c, 0.045, 0.006, 2 if side > 0 else 1)
            h.strut(a, b, 0.05, 0.04, 1 if side > 0 else 0)
            h.vein([(a[0] + (b[0] - a[0]) * 0.35, a[1] + (b[1] - a[1]) * 0.35),
                    (a[0] + (b[0] - a[0]) * 0.8, a[1] + (b[1] - a[1]) * 0.8)], 0.006)
            h.lamp(*b, 0.022)
        # Mandibles.
        h.strut((0.1 * side, -0.5), (0.24 * side, -0.7), 0.06, 0.045, 1)
        h.strut((0.24 * side, -0.7), (0.06 * side, -0.95), 0.05, 0.005, 0)
        h.strut((0.08 * side, -0.56), (0.05 * side, -0.74), 0.025, 0.004, 2)
    # Abdomen segments, tail first.
    for i in range(5, -1, -1):
        y, wd = 0.22 + i * 0.115, 0.3 - i * 0.045
        h.plate([(-wd, y), (-wd * 0.6, y - 0.07), (wd * 0.6, y - 0.07), (wd, y), (wd * 0.7, y + 0.13), (0, y + 0.2),
                 (-wd * 0.7, y + 0.13)], 1 if i % 2 else 0)
        h.vein([(-wd * 0.4, y + 0.1), (0, y + 0.145), (wd * 0.4, y + 0.1)], 0.005)
        h.plate([(0, y - 0.02), (0.04, y + 0.05), (0, y + 0.12), (-0.04, y + 0.05)], 0)
    # Head.
    h.plate([(-0.2, -0.36), (-0.22, -0.5), (-0.1, -0.64), (0.1, -0.64), (0.22, -0.5), (0.2, -0.36)], 1)
    for x, y, r in ((0.07, -0.55, 0.026), (0.14, -0.49, 0.018), (0.06, -0.47, 0.014)):
        for side in (-1, 1):
            h.lamp(x * side, y, r)
    # Thorax: dark well, burning core, then armor over its rim.
    h.plate([(0, -0.46), (0.24, -0.36), (0.36, -0.1), (0.32, 0.16), (0.16, 0.32), (-0.16, 0.32), (-0.32, 0.16),
             (-0.36, -0.1), (-0.24, -0.36)], 2)
    c = h.p(0, -0.05)
    pygame.draw.circle(h.s, (5, 14, 9), c, h.w(0.22))
    for rad in (0.19, 0.15):
        pygame.draw.circle(h.s, (16, 90, 46), c, h.w(rad), h.w(0.012))
    h.s.blit(glow(h.w(0.24), SWARM, 200), (c[0] - h.w(0.24), c[1] - h.w(0.24)))
    for k in range(8):
        a = k * math.pi / 4 + 0.4
        at = lambda r, o=0: (math.cos(a + o) * r, -0.05 + math.sin(a + o) * r)  # noqa: E731
        h.plate([at(0.27, -0.16), at(0.27, 0.16), at(0.12, 0.08), at(0.12, -0.08)], 2, depth=0.01)
    h.lamp(0, -0.05, 0.07)
    for side in (-1, 1):
        t = 0 if side < 0 else 1
        h.plate(_mirror([(0.03, -0.47), (0.26, -0.38), (0.4, -0.12), (0.24, -0.1), (0.17, -0.22), (0.03, -0.27)], side), t)
        h.plate(_mirror([(0.4, -0.08), (0.35, 0.18), (0.18, 0.35), (0.03, 0.3), (0.03, 0.17), (0.17, 0.12), (0.24, -0.06)], side), t)
        h.plate(_mirror([(0.27, -0.27), (0.34, -0.15), (0.27, -0.15)], side), 0, depth=0.01)
        h.plate(_mirror([(0.28, 0.0), (0.33, -0.02), (0.3, 0.14), (0.2, 0.24), (0.2, 0.16)], side), 0, depth=0.01)
        h.vein(_mirror([(0.08, -0.36), (0.2, -0.32), (0.25, -0.25)], side), 0.007)
        h.vein(_mirror([(0.08, 0.22), (0.15, 0.26)], side), 0.007)
    return pygame.transform.rotozoom(h.s, 28, 1.0)


def crawler(size):
    return chrome.cached(("crawler", size), lambda: _crawler(size))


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
        size = int(min(h * 0.8, w * 0.48))
        c = crawler(size)
        cx, cy = int(w * 0.72), h // 2
        g = glow(int(size * 0.65), SWARM, 110)
        s.blit(g, g.get_rect(center=(cx, cy)))
        s.blit(c, c.get_rect(center=(cx, cy)))
    return s


def backdrop(size, art=True):
    return chrome.cached(("backdrop", tuple(size), art), lambda: _backdrop(size[0], size[1], art))


def _well(w, h):
    s = pygame.Surface((w, h))
    chrome.greeble(s, s.get_rect(), 77, base=(23, 28, 25), glow=(24, 90, 52), density=0.8, scale=1.3)
    s.fill((150, 150, 150), special_flags=pygame.BLEND_RGB_MULT)
    return s


def board_well(size):
    """Dim plating behind the centered board."""
    return chrome.cached(("well", tuple(size)), lambda: _well(max(1, size[0]), max(1, size[1])))
