"""Small shared drawing helpers for the HUD modules."""
from __future__ import annotations

import sys

import pygame

from ui.shop_card import _font as card_font, _greedy, _mix as mix  # noqa: F401
from ui.text import ellipsize

TEXT = (232, 235, 238)
MUTED = (152, 160, 170)
INK = (12, 12, 18)
WELL = (10, 11, 13)
EDGE = (74, 82, 92)
GOLD = (240, 200, 80)
DANGER = (255, 110, 110)

_FONTS = {}
_TEXT = {}


def font(size, bold=False):
    """Consolas like the rest of the HUD; the bundled font on the web."""
    if sys.platform == "emscripten":
        return card_font(size)
    if not pygame.font.get_init():
        pygame.font.init()
        _FONTS.clear()
        _TEXT.clear()
    key = (size, bold)
    f = _FONTS.get(key)
    if f is not None:
        try:
            f.get_height()
        except pygame.error:
            _FONTS.clear()
            _TEXT.clear()
            f = None
    if f is None:
        f = _FONTS[key] = pygame.font.SysFont("consolas", size, bold=bold)
    return f


def render(f, s, color):
    key = (id(f), s, tuple(color))
    hit = _TEXT.get(key)
    if hit is None or hit[0] is not f:
        if len(_TEXT) > 800:
            _TEXT.clear()
        hit = _TEXT[key] = (f, f.render(s, True, color))
    return hit[1]


def text(surf, s, pos, size=13, color=TEXT, bold=False, anchor="topleft", max_w=None, f=None):
    f = f or font(size, bold)
    s = str(s)
    if max_w is not None:
        s = ellipsize(f, s, max_w)
    img = render(f, s, color)
    rect = img.get_rect(**{anchor: pos})
    surf.blit(img, rect)
    return rect


def lines(f, s, w):
    return _greedy(f, str(s).split(), max(1, w))


def para(surf, s, pos, w, size=13, color=TEXT, bold=False, center=False, lh=None, max_lines=8, f=None):
    """Wrapped text. Returns the y below the last line."""
    f = f or font(size, bold)
    x, y = pos
    rows = lines(f, s, w)
    if len(rows) > max_lines:
        rows = rows[:max_lines - 1] + [" ".join(rows[max_lines - 1:]) + "..."]
    for row in rows:
        text(surf, row, (x, y), color=color, anchor="midtop" if center else "topleft", max_w=w, f=f)
        y += lh or size + 4
    return y


def box(surf, rect, fill, edge=None, width=2, radius=6):
    from ui.chrome import draw_box
    return draw_box(surf, rect, fill, edge, width if edge else 0, radius)


def bar(surf, rect, ratio, color, track=(44, 49, 56)):
    """Segmented gauge."""
    rect = pygame.Rect(rect)
    surf.fill(track, rect)
    ratio = max(0.0, min(1.0, ratio))
    if ratio > 0:
        surf.fill(color, (rect.x, rect.y, max(4, int(rect.w * ratio)), rect.h))
    if rect.w >= 60:
        for x in range(rect.x + 10, rect.right - 2, 10):
            surf.fill(INK, (x, rect.y, 2, rect.h))


def chevron(surf, center, d, k, color, width=3):
    (x, y), (dx, dy) = center, d
    px, py = -dy, dx
    pygame.draw.lines(surf, color, False, [
        (x - dx * k * 0.6 + px * k, y - dy * k * 0.6 + py * k),
        (x + dx * k * 0.5, y + dy * k * 0.5),
        (x - dx * k * 0.6 - px * k, y - dy * k * 0.6 - py * k),
    ], max(1, int(width)))
