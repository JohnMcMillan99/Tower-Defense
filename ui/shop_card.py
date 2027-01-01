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
