"""Shared HUD chrome: chamfered gunmetal plates, heavy corner brackets, and conduit rails."""
from __future__ import annotations

import random

import pygame

RADIUS = 8  # chamfer size
CARD_RADIUS = 7
BORDER = 2
PANEL_GAP = 6  # space between neighbouring HUD panels
BORDER_SELECTED = 3
BORDER_COLOR = (120, 130, 124)
BORDER_EMPTY = (44, 70, 54)
SELECT_COLOR = (70, 235, 120)

VOID = (4, 6, 5)
HULL = (9, 12, 10)
PLATE = (20, 26, 22)
STEEL = (112, 124, 116)
STEEL_HI = (205, 214, 208)
STEEL_LO = (46, 64, 52)
SIGNAL = (70, 235, 120)    # interface accent
SIGNAL_FILL = (18, 78, 42)  # fill behind white text on active controls
SWARM = (70, 235, 120)     # enemy side

_CACHE = {}


def mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a[:3], b[:3]))


def cached(key, build):
    hit = _CACHE.get(key)
    if hit is None:
        if len(_CACHE) > 300:
            _CACHE.clear()
        hit = _CACHE[key] = build()
    return hit


def chamfer(rect, cut, cut2=None):
    """Outline with the top-left and bottom-right corners cut at 45 degrees."""
    r = pygame.Rect(rect)
    x0, y0, x1, y1 = r.x, r.y, r.right - 1, r.bottom - 1
    lim = max(0, min(r.w, r.h) // 3)
    a = max(0, min(int(cut), lim))
    b = max(0, min(int(a // 3 if cut2 is None else cut2), lim))
    return [(x0 + a, y0), (x1 - b, y0), (x1, y0 + b), (x1, y1 - a), (x1 - a, y1), (x0 + b, y1), (x0, y1 - b), (x0, y0 + a)]


def _stroke(surf, rect, cut, color, width, cut2=None):
    rect = pygame.Rect(rect)
    for i in range(max(1, int(width))):
        inner = rect.inflate(-2 * i, -2 * i)
        if inner.w < 2 or inner.h < 2:
            break
        pygame.draw.lines(surf, color, True, chamfer(inner, max(0, cut - i // 2), cut2), 1)


def draw_box(surf, rect, fill, border=BORDER_COLOR, width=BORDER, radius=RADIUS):
    """Fill a chamfered plate and stroke it. Width 0 skips the border."""
    rect = pygame.Rect(rect)
    if rect.w < 2 or rect.h < 2:
        return rect
    cut = int(radius * 1.25) if radius else 0
    if cut <= 0:
        pygame.draw.rect(surf, fill, rect)
        if width and border is not None:
            pygame.draw.rect(surf, border, rect, width)
        return rect
    pygame.draw.polygon(surf, fill, chamfer(rect, cut))
    if width and border is not None:
        _stroke(surf, rect, cut, border, width)
    return rect


def frame_card(surf, color, width=BORDER, cut=CARD_RADIUS):
    """Clip a card surface to the chamfered outline and stroke it."""
    rect = surf.get_rect()
    mask = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), chamfer(rect, cut, 2))
    surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    stroke_card(surf, rect, color, width, cut)


def stroke_card(surf, rect, color, width=BORDER, cut=CARD_RADIUS):
    _stroke(surf, rect, cut, color, width, 2)


def draw_card(surf, rect, fill, selected=False, empty=False, accent=None):
    rect = pygame.Rect(rect)
    border = SELECT_COLOR if selected else (BORDER_EMPTY if empty else BORDER_COLOR)
    width = BORDER_SELECTED if selected else BORDER
    pygame.draw.polygon(surf, fill, chamfer(rect, CARD_RADIUS, 2))
    if empty and rect.w > 30 and rect.h > 30:
        # Empty socket: corner ticks and a center cross.
        c, k = mix(border, fill, 0.3), 7
        i = rect.inflate(-16, -16)
        for (x, y), dx, dy in ((i.topleft, 1, 1), (i.topright, -1, 1), (i.bottomleft, 1, -1), (i.bottomright, -1, -1)):
            pygame.draw.lines(surf, c, False, [(x + dx * k, y), (x, y), (x, y + dy * k)], 1)
        cx, cy = rect.center
        surf.fill(c, (cx - 5, cy, 11, 1))
        surf.fill(c, (cx, cy - 5, 1, 11))
    stroke_card(surf, rect, border, width)
    if accent and not empty:
        surf.fill(accent, (rect.x + CARD_RADIUS + 2, rect.y + 3, max(4, rect.w - CARD_RADIUS - 8), 3))
    return rect


def greeble(surf, rect, seed, base=(30, 34, 38), glow=None, density=1.0, scale=1.0):
    """Layered machine clutter: recessed light, plates, pipes, and 45-degree braces."""
    rect = pygame.Rect(rect)
    rng = random.Random(seed)
    prev = surf.get_clip()
    surf.set_clip(rect.clip(prev))
    surf.fill(mix(base, (0, 0, 0), 0.7), rect)
    u = lambda a, b: max(1, int(rng.uniform(a, b) * scale))  # noqa: E731
    area = rect.w * rect.h / (scale * scale)
    if glow:
        for _ in range(max(1, int(area / 2600 * density))):
            x, y = rng.randrange(rect.x, rect.right), rng.randrange(rect.y, rect.bottom)
            w, h = u(20, 90), u(8, 40)
            if rng.random() < 0.5:
                w, h = h, w
            surf.fill(mix(glow, (0, 0, 0), rng.uniform(0.55, 0.85)), (x, y, w, h))
            surf.fill(mix(glow, (0, 0, 0), rng.uniform(0.2, 0.5)), (x + w // 4, y + h // 4, max(1, w // 2), max(1, h // 2)))
    for layer, (lo, hi, shade, per) in enumerate(((14, 60, 0.55, 700), (6, 30, 0.85, 260), (3, 14, 1.15, 220))):
        for _ in range(int(area / per * density)):
            w, h = u(lo, hi), u(lo * 0.5, hi * 0.6)
            if rng.random() < 0.5:
                w, h = h, w
            x, y = rng.randrange(rect.x - w // 2, rect.right), rng.randrange(rect.y - h // 2, rect.bottom)
            k = shade * rng.uniform(0.7, 1.25)
            col = tuple(min(255, int(c * k)) for c in base)
            surf.fill((0, 0, 0), (x + 2, y + 2, w, h))
            surf.fill(col, (x, y, w, h))
            surf.fill(mix(col, (255, 255, 255), 0.14), (x, y, w, 1))
            if layer == 0 and w > 16 and h > 10 and rng.random() < 0.5:
                for vx in range(x + 4, x + w - 4, 5):
                    surf.fill(mix(col, (0, 0, 0), 0.6), (vx, y + 3, 2, h - 6))
        for _ in range(int(area / 2500 * density)):  # pipes and braces
            x, y = rng.randrange(rect.x, rect.right), rng.randrange(rect.y, rect.bottom)
            a, b, d = u(20, 120), u(8, 30), rng.choice((-1, 1))
            pts = [(x, y), (x + a, y), (x + a + b, y + d * b), (x + a + b + a // 2, y + d * b)]
            if rng.random() < 0.5:
                pts = [(x + py - y, y + px - x) for px, py in pts]
            col = tuple(min(255, int(c * shade * 1.2)) for c in base)
            wd = max(1, int((3 - layer) * scale))
            pygame.draw.lines(surf, (0, 0, 0), False, [(px + 1, py + 2) for px, py in pts], wd + 1)
            pygame.draw.lines(surf, col, False, pts, wd)
    if glow:
        for _ in range(int(area / 1800 * density)):
            s = max(1, int(2 * scale))
            surf.fill(glow, (rng.randrange(rect.x, rect.right), rng.randrange(rect.y, rect.bottom), s, s))
    surf.set_clip(prev)


def _texture(w, h, fill, strength, seed=5):
    """Hull plating faded into a flat fill so text stays readable over it."""
    def build():
        t = pygame.Surface((640, 640))
        greeble(t, t.get_rect(), seed, base=(70, 80, 74), glow=SWARM, density=0.9, scale=0.9)
        return t
    tile = cached(("tex", seed), build)
    s = pygame.Surface((max(1, w), max(1, h)))
    s.fill(fill)
    tile.set_alpha(strength)
    for x in range(0, w, 640):
        for y in range(0, h, 640):
            s.blit(tile, (x, y))
    return s


def texture(size, fill=HULL, strength=34):
    return cached(("texture", tuple(size), tuple(fill), strength), lambda: _texture(size[0], size[1], fill, strength))


def draw_textured(surf, rect, fill=HULL, strength=60, edge=STEEL_LO, radius=8):
    """Chamfered well showing the hull pattern."""
    rect = pygame.Rect(rect)
    cut = int(radius * 1.25)

    def build():
        s = pygame.Surface(rect.size, pygame.SRCALPHA)
        s.blit(_texture(rect.w, rect.h, fill, strength, 9), (0, 0))
        frame_card(s, edge, 1, cut)
        return s
    surf.blit(cached(("well_tex", rect.size, tuple(fill), strength, tuple(edge), cut), build), rect.topleft)
    return rect


def _panel(w, h, fill, edge, cut, heavy, band):
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    r = s.get_rect()
    pygame.draw.polygon(s, (2, 3, 2), chamfer(r, cut, 3))
    inner = r.inflate(-4, -4)
    body = pygame.Surface((w, h), pygame.SRCALPHA)
    body.blit(_texture(w, h, fill, 34), (0, 0))
    if band:
        body.blit(_texture(w, band, fill, 80, 9), (0, 0))
        body.fill(mix(SIGNAL, fill, 0.7), (0, band, w, 1))
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), chamfer(inner, cut - 1, 2))
    body.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    s.blit(body, (0, 0))
    _stroke(s, r.inflate(-2, -2), cut, mix(SIGNAL, fill, 0.6), 1, 3)
    _stroke(s, r.inflate(-10, -10), max(2, cut - 3), mix(edge, fill, 0.8), 1, 1)
    # Heavy brackets on the two square corners, lit bevel on the cut corners.
    k = min(34 if heavy else 20, w // 4, h // 4)
    t = 4 if heavy else 3
    hi = mix(edge, (255, 255, 255), 0.3)
    s.fill(edge, (w - k, 0, k, t))
    s.fill(edge, (w - t, 0, t, k))
    s.fill(edge, (0, h - t, k, t))
    s.fill(edge, (0, h - k, t, k))
    pygame.draw.line(s, hi, (1, cut), (cut, 1), t - 1)
    pygame.draw.line(s, hi, (w - cut - 1, h - 2), (w - 2, h - cut - 1), t - 1)
    s.fill(hi, (cut, 1, k // 2, 2))
    s.fill(hi, (w - cut - k // 2, h - 3, k // 2, 2))
    if heavy and w > 200:
        rng = random.Random(w * 7 + h)
        for _ in range(max(2, w // 160)):
            seg = rng.randint(18, 70)
            x = rng.randint(cut + 30, max(cut + 31, w - seg - 50))
            y = rng.choice((0, h - 5))
            s.fill(mix(edge, fill, 0.3), (x, y, seg, 5))
            s.fill(fill, (x + seg // 3, y + 2, seg // 3, 1))
    return s


def draw_panel(surf, rect, fill=HULL, edge=STEEL_HI, cut=12, heavy=False, band=0):
    rect = pygame.Rect(rect)
    if rect.w < 8 or rect.h < 8:
        return rect
    cut = min(cut, rect.h // 3, rect.w // 3)
    band = min(band, rect.h)
    key = ("panel", rect.w, rect.h, tuple(fill), tuple(edge), cut, heavy, band)
    surf.blit(cached(key, lambda: _panel(rect.w, rect.h, fill, edge, cut, heavy, band)), rect.topleft)
    return rect


def draw_conduit(surf, x, y, w, color, seed=0):
    """Broken double rail with nodes, used beside panel titles."""
    if w < 12:
        return
    dim = mix(color, HULL, 0.55)
    surf.fill(dim, (x, y - 2, w, 1))
    surf.fill(dim, (x + 6, y + 2, max(1, w - 6), 1))
    rng = random.Random(seed or w)
    pos = x
    surf.fill(color, (pos, y - 3, min(w, 36), 3))
    pos += 44
    while pos < x + w - 30:
        seg = rng.randint(10, 60)
        seg = min(seg, x + w - pos - 8)
        surf.fill(mix(color, HULL, 0.25), (pos, y + (1 if rng.random() < 0.5 else -3), seg, 3))
        pos += seg + rng.randint(30, 140)
    surf.fill(color, (x + w - 5, y - 3, 5, 6))


def draw_button(surf, rect, fill=PLATE, edge=STEEL, lit=None):
    """Plate button with a status lamp on its left edge."""
    rect = draw_box(surf, rect, fill, edge, 1 if lit is None else 2, 6)
    if rect.h > 12:
        surf.fill(lit or mix(edge, fill, 0.4), (rect.x + 4, rect.y + 7, 3, max(2, rect.h - 12)))
    return rect
