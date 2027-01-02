"""Split Panel shop cards: tinted art panel, dark name strip, cost tab on the divider."""
from __future__ import annotations

import os

import pygame

from data.units import UNIT_TYPES
from ui.chrome import BORDER, BORDER_COLOR, CARD_RADIUS
from ui.glyphs import get_glyph
from ui.text import ellipsize, wrap_lines

INK = (14, 14, 20)
STRIP = (30, 30, 42)
NAME = (240, 240, 245)
NAME_DIM = (160, 160, 170)
TOO_PRICEY = (255, 95, 95)
LOCK = (230, 200, 90)
MIN_FONT = 9

_FONTS = {}
_CARDS = {}
_CACHE_LIMIT = 96


def _font_path():
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    for candidate in (os.path.join(root, "assets", "freesansbold.ttf"), os.path.join(root, "freesansbold.ttf")):
        if os.path.isfile(candidate):
            return candidate
    return None


def _font(size):
    """Bundled FreeSans Bold, so names fit the same on every platform."""
    if not pygame.font.get_init():
        pygame.font.init()
        _FONTS.clear()
    font = _FONTS.get(size)
    if font is not None:
        try:
            font.get_height()
        except pygame.error:  # font module was restarted since caching
            _FONTS.clear()
            font = None
    if font is None:
        try:
            font = pygame.font.Font(_font_path(), size)
        except Exception:
            font = pygame.font.Font(None, size)
        _FONTS[size] = font
    return font


def _mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def _muted(color):
    v = int(sum(color[:3]) / 3 * 0.45)
    return _mix((v, v, v + 6), color, 0.18)


def _greedy(font, words, width):
    lines, cur = [], ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if cur and font.size(trial)[0] > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def _base_size(w, h):
    return max(12, min(15, min(w // 9, h // 8)))


def _line_h(size):
    return size + 2


def fit_name(text, w, h):
    """Return (font size, lines) that show the whole name when possible."""
    width = max(1, w - 8)
    words = str(text).split()
    base = _base_size(w, h)
    for max_lines, floor in ((2, 10), (3, MIN_FONT)):
        for size in range(base, floor - 1, -1):
            font = _font(size)
            lines = _greedy(font, words, width)
            if len(lines) <= max_lines and all(font.size(line)[0] <= width for line in lines):
                return size, lines
    font = _font(MIN_FONT)
    return MIN_FONT, wrap_lines(font, text, width, max_lines=3)


def _chip(name, size):
    glyph = get_glyph(name, 32)
    if size % 32 == 0 or glyph.get_bitsize() < 24:
        return pygame.transform.scale(glyph, (size, size))
    # Upscale with hard pixels first, then smooth down, to keep the art crisp.
    big = pygame.transform.scale(glyph, (128, 128) if size < 128 else (256, 256))
    return pygame.transform.smoothscale(big, (size, size))


def _pill(surf, font, text, pos, anchor, fill, fg, edge):
    image = font.render(text, True, fg)
    rect = pygame.Rect(0, 0, image.get_width() + 12, image.get_height() + 4)
    setattr(rect, anchor, pos)
    pygame.draw.rect(surf, fill, rect, border_radius=rect.h // 2)
    pygame.draw.rect(surf, edge, rect, 1, border_radius=rect.h // 2)
    surf.blit(image, image.get_rect(center=rect.center))
    return rect


def _render(name, cost, color, w, h, affordable, locked):
    accent = color if affordable else _muted(color)
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    surf.fill(STRIP)

    base = _base_size(w, h)
    cost_font = _font(base)
    tab_h = cost_font.get_height() + 4
    size, lines = fit_name(name, w, h)
    gap = tab_h // 2 + 2
    # Reserve the same space on every card so dividers line up across the row.
    one_row = all(_font(base).size(u["name"])[0] <= w - 8 for u in UNIT_TYPES)
    reserve = _line_h(base) + 6 if one_row else 2 * _line_h(base)
    text_h = max(reserve, len(lines) * _line_h(size))
    top = max(tab_h, h - (gap + text_h + 3))

    surf.set_clip(pygame.Rect(0, 0, w, top))
    surf.fill(_mix(accent, INK, 0.72))
    stripe = _mix(accent, INK, 0.64)
    for x in range(-top, w, 12):
        pygame.draw.line(surf, stripe, (x, top), (x + top, 0), 4)
    surf.set_clip(None)
    pygame.draw.line(surf, accent, (0, top), (w, top), 2)

    label = f"${cost}"
    tab_w = cost_font.size(label)[0] + 12
    chip = max(12, min(64, top - 16, w - 12))
    cx, cy = w // 2, top // 2
    # Shift the icon left only when it would crowd the cost tab.
    if cx + chip // 2 > w - 4 - tab_w - 8:
        cx = max(chip // 2 + 4, cx - 10)
    if locked and cx + chip // 2 > w - 48:
        chip = max(12, chip - 10)
        cy = top // 2 + 5
    image = _chip(name, chip)
    surf.blit(image, image.get_rect(center=(cx, cy)))

    if not affordable:
        veil = pygame.Surface((w, h), pygame.SRCALPHA)
        veil.fill((15, 15, 20, 90))
        surf.blit(veil, (0, 0))

    font = _font(size)
    block_h = len(lines) * _line_h(size)
    y = top + gap + max(0, (text_h - block_h) // 2)
    for line in lines:
        text = font.render(line, True, NAME if affordable else NAME_DIM)
        surf.blit(text, text.get_rect(midtop=(w // 2, y)))
        y += _line_h(size)

    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=CARD_RADIUS)
    surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    pygame.draw.rect(surf, accent, surf.get_rect(), BORDER, border_radius=CARD_RADIUS)

    fill, fg, edge = (accent, INK, INK) if affordable else (INK, TOO_PRICEY, TOO_PRICEY)
    _pill(surf, cost_font, label, (w - 4, top), "midright", fill, fg, edge)
    if locked:
        lock_font = _font(10 if w >= 96 else 9)
        _pill(surf, lock_font, ellipsize(lock_font, "LOCK", max(1, w - 20)), (w - 4, 4), "topright", INK, LOCK, LOCK)
    return surf


def draw_shop_card(screen, rect, name, cost, color=None, affordable=True, locked=False):
    rect = pygame.Rect(rect)
    if rect.w < 16 or rect.h < 16:
        return
    key = (name, cost, tuple((color or BORDER_COLOR)[:3]), rect.w, rect.h, bool(affordable), bool(locked))
    card = _CARDS.get(key)
    if card is None:
        if len(_CARDS) >= _CACHE_LIMIT:
            _CARDS.clear()
        card = _CARDS[key] = _render(*key)
    screen.blit(card, rect.topleft)


# --- Bench cards -----------------------------------------------------------

PURE_STRIP = (236, 236, 242)
HYBRID_STRIP = (120, 80, 50)
SELECTED = (120, 190, 255)
_BENCH = {}


def _bench_geometry(w, h):
    size = 11 if h < 80 else 12
    line_h = size + 1
    top = max(20, h - (2 * line_h + 8))
    return size, line_h, top


def bench_art_rect(rect):
    """The art panel of a bench card, in screen coordinates."""
    rect = pygame.Rect(rect)
    return pygame.Rect(rect.x, rect.y, rect.w, _bench_geometry(rect.w, rect.h)[2])


def fit_bench_name(text, w, h):
    width = max(1, w - 10)
    words = str(text).split()
    base = _bench_geometry(w, h)[0]
    for size in range(base, MIN_FONT - 1, -1):
        font = _font(size)
        lines = _greedy(font, words, width)
        if len(lines) <= 2 and all(font.size(line)[0] <= width for line in lines):
            return size, lines
    return MIN_FONT, wrap_lines(_font(MIN_FONT), text, width, max_lines=2)


def _tag(surf, font, text, pos, anchor, fill, fg, edge):
    image = font.render(text, True, fg)
    rect = pygame.Rect(0, 0, image.get_width() + 8, image.get_height() + 2)
    setattr(rect, anchor, pos)
    pygame.draw.rect(surf, fill, rect, border_radius=rect.h // 2)
    pygame.draw.rect(surf, edge, rect, 1, border_radius=rect.h // 2)
    surf.blit(image, image.get_rect(center=rect.center))
    return rect


def _render_bench(glyph, name, tier, stat, kind, color, color2, frame, w, h, selected, glow):
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    strip, fg = {"pure": (PURE_STRIP, INK), "hybrid": (HYBRID_STRIP, NAME)}.get(kind, (STRIP, NAME))
    surf.fill(strip)
    base, line_h, top = _bench_geometry(w, h)

    art = pygame.Rect(0, 0, w, top)
    surf.set_clip(art)
    if kind == "hybrid":
        surf.fill(_mix(color, INK, 0.3))
        pygame.draw.polygon(surf, _mix(color2, INK, 0.3), [(w, 0), (w, top), (0, top)])
    else:
        surf.fill(_mix(color, INK, 0.85 if kind == "egrem" else 0.72))
        if kind != "egrem":
            stripe = _mix(color, INK, 0.64)
            for x in range(-top, w, 12):
                pygame.draw.line(surf, stripe, (x, top), (x + top, 0), 4)
    if glow >= 2:
        sheen = pygame.Surface((w, top), pygame.SRCALPHA)
        for y in range(top):
            pygame.draw.line(sheen, (255, 255, 255, int(55 * (1 - y / top))), (0, y), (w, y))
        if glow >= 4:
            for n in range(5 + glow):
                pygame.draw.circle(sheen, (255, 255, 255, 210), ((n * 37 + 11) % w, (n * 23 + 7) % top), 1)
        surf.blit(sheen, (0, 0))
    surf.set_clip(None)
    pygame.draw.line(surf, frame, (0, top), (w, top), 2)
    if glow >= 3:
        pygame.draw.line(surf, (255, 215, 0), (0, top - 1), (w, top - 1), min(3, glow - 1))

    tag_font = _font(base)
    tier_w = tag_font.size(tier)[0] + 8
    stat_w = tag_font.size(stat)[0] + 8 if stat else 0
    room = w - tier_w - stat_w - 14
    if kind != "egrem":
        if room >= 22:
            chip = min(40, top - 10, room)
            cx = (tier_w + 7 + w - stat_w - 7) // 2
            if len(glyph) == 2:
                side = max(12, min(chip, (room + 4) * 2 // 3))
                for k, (g, d) in enumerate(zip(glyph, (-1, 1))):
                    image = _chip(g, side)
                    surf.blit(image, image.get_rect(center=(cx + d * (side // 3), top // 2 + 1 + d * 3)))
            else:
                image = _chip(glyph[0], chip)
                surf.blit(image, image.get_rect(center=(cx, top // 2 + 1)))
        else:
            chip = max(12, min(24, top - tag_font.get_height() - 8))
            image = _chip(glyph[0], chip)
            surf.blit(image, image.get_rect(center=(w // 2, top - chip // 2 - 2)))

    size, lines = fit_bench_name(name, w, h)
    font = _font(size)
    step = size + 1
    y = top + 1 + (h - top - 1 - len(lines) * step) // 2
    for line in lines:
        text = font.render(line, True, (80, 255, 100) if kind == "egrem" else fg)
        surf.blit(text, text.get_rect(midtop=(w // 2, y)))
        y += step

    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=CARD_RADIUS)
    surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    width = 3 if kind in ("pure", "hybrid") else BORDER
    pygame.draw.rect(surf, frame, surf.get_rect(), width, border_radius=CARD_RADIUS)
    if selected:
        pygame.draw.rect(surf, SELECTED, surf.get_rect().inflate(-2 * width, -2 * width), 2, border_radius=3)

    ty = top // 2 + 1 if room >= 22 else 5 + (tag_font.get_height() + 2) // 2
    tier_fill, tier_fg = {"pure": (PURE_STRIP, INK), "hybrid": (HYBRID_STRIP, NAME)}.get(kind, (color, INK))
    _tag(surf, tag_font, tier, (5, ty), "midleft", tier_fill, tier_fg, INK if kind != "hybrid" else frame)
    if stat:
        _tag(surf, tag_font, stat, (w - 5, ty), "midright", INK, NAME, color)
    return surf


def draw_bench_card(screen, rect, glyph, name, tier, stat, kind, color, color2=None, frame=None, selected=False, glow=0):
    rect = pygame.Rect(rect)
    if rect.w < 16 or rect.h < 24:
        return
    color = tuple((color or BORDER_COLOR)[:3])
    glyph = (glyph,) if isinstance(glyph, str) else tuple(glyph)
    key = (glyph, name, tier, stat, kind, color, tuple((color2 or color)[:3]), tuple((frame or color)[:3]),
           rect.w, rect.h, bool(selected), min(int(glow), 8))
    card = _BENCH.get(key)
    if card is None:
        if len(_BENCH) >= _CACHE_LIMIT:
            _BENCH.clear()
        card = _BENCH[key] = _render_bench(*key)
    screen.blit(card, rect.topleft)
    if selected:
        pygame.draw.rect(screen, SELECTED, rect.inflate(6, 6), 3, border_radius=CARD_RADIUS + 3)


def draw_bench_hint(screen, rect, text, affordable=True):
    """Merge cost shown on a partner card while one bench card is selected."""
    rect = pygame.Rect(rect)
    fg = (255, 214, 90) if affordable else TOO_PRICEY
    _tag(screen, _font(10), text, (rect.centerx, rect.y - 1), "center", INK, fg, fg)
