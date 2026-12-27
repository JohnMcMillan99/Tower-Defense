"""Tiny flex/grid helpers so HUD and menus share padding, gaps, and flow."""
from __future__ import annotations

from typing import Iterable, List, Sequence, Tuple

import pygame

PAD = 10
GAP = 8
HEADER_H = 26
TEXT_PAD = 8
CARD_PAD = 6


def inset(rect, pad=PAD) -> pygame.Rect:
    rect = pygame.Rect(rect)
    pad = int(pad)
    return pygame.Rect(rect.x + pad, rect.y + pad, max(0, rect.w - pad * 2), max(0, rect.h - pad * 2))


def header_and_body(panel, header_h=HEADER_H, pad=PAD, gap=GAP) -> Tuple[pygame.Rect, pygame.Rect]:
    """Reserve a title row, then return the remaining content box."""
    panel = pygame.Rect(panel)
    inner = inset(panel, pad)
    header = pygame.Rect(inner.x, inner.y, inner.w, min(header_h, inner.h))
    body_y = header.bottom + gap
    body = pygame.Rect(inner.x, body_y, inner.w, max(0, inner.bottom - body_y))
    return header, body


def row(rect, count: int, gap=GAP) -> List[pygame.Rect]:
    """Equal-width cells across rect."""
    rect = pygame.Rect(rect)
    count = max(0, int(count))
    if count == 0:
        return []
    gap = int(gap)
    usable = max(0, rect.w - gap * (count - 1))
    cell_w = usable // count
    extra = usable - cell_w * count
    out = []
    x = rect.x
    for i in range(count):
        w = cell_w + (1 if i < extra else 0)
        out.append(pygame.Rect(x, rect.y, max(1, w), rect.h))
        x += w + gap
    return out


def grid(rect, cols: int, rows: int, gap=GAP) -> List[pygame.Rect]:
    """Row-major cells filling rect."""
    rect = pygame.Rect(rect)
    cols = max(1, int(cols))
    rows = max(1, int(rows))
    gap = int(gap)
    row_h = max(1, (rect.h - gap * (rows - 1)) // rows)
    out = []
    y = rect.y
    for r in range(rows):
        band = pygame.Rect(rect.x, y, rect.w, row_h if r < rows - 1 else max(1, rect.bottom - y))
        out.extend(row(band, cols, gap=gap))
        y += row_h + gap
    return out


def stack(rect, count: int, item_h: int, gap=GAP) -> List[pygame.Rect]:
    """Fixed-height rows from the top of rect."""
    rect = pygame.Rect(rect)
    out = []
    y = rect.y
    for _ in range(max(0, int(count))):
        h = min(int(item_h), max(1, rect.bottom - y))
        out.append(pygame.Rect(rect.x, y, rect.w, h))
        y += h + gap
        if y >= rect.bottom:
            break
    return out


def header_actions(header, count: int, action_w: int, gap=GAP) -> Tuple[pygame.Rect, List[pygame.Rect]]:
    """Title box on the left of a header, with equal action chips on the right."""
    header = pygame.Rect(header)
    count = max(0, int(count))
    action_w = max(1, int(action_w))
    gap = int(gap)
    if count == 0:
        return header, []
    actions_w = count * action_w + gap * (count - 1)
    actions_w = min(actions_w, max(1, header.w // 2))
    action_band = pygame.Rect(header.right - actions_w, header.y, actions_w, header.h)
    title = pygame.Rect(header.x, header.y, max(1, action_band.x - gap - header.x), header.h)
    return title, row(action_band, count, gap=gap)


def split_end(rect, end_w: int, gap=GAP) -> Tuple[pygame.Rect, pygame.Rect]:
    """Main area plus a fixed-width box on the right."""
    rect = pygame.Rect(rect)
    end_w = max(1, int(end_w))
    end = pygame.Rect(rect.right - end_w, rect.y, end_w, rect.h)
    main = pygame.Rect(rect.x, rect.y, max(1, end.x - gap - rect.x), rect.h)
    return main, end


def fit_stack(rect, count: int, gap=GAP, min_h=22, max_h=36) -> List[pygame.Rect]:
    """Rows that shrink to keep every item inside rect."""
    rect = pygame.Rect(rect)
    count = max(0, int(count))
    if count == 0:
        return []
    gap = int(gap)
    avail = max(count, rect.h - gap * (count - 1))
    item_h = max(min_h, min(max_h, avail // count))
    total = item_h * count + gap * (count - 1)
    if total > rect.h:
        item_h = max(1, (rect.h - gap * (count - 1)) // count)
    return stack(rect, count, item_h, gap=gap)


def center_box(outer, w: int, h: int) -> pygame.Rect:
    outer = pygame.Rect(outer)
    w = min(int(w), outer.w)
    h = min(int(h), outer.h)
    return pygame.Rect(outer.centerx - w // 2, outer.centery - h // 2, w, h)


def clamp_inside(rect, bounds) -> pygame.Rect:
    rect = pygame.Rect(rect)
    bounds = pygame.Rect(bounds)
    rect.w = min(rect.w, bounds.w)
    rect.h = min(rect.h, bounds.h)
    rect.x = min(max(rect.x, bounds.x), bounds.right - rect.w)
    rect.y = min(max(rect.y, bounds.y), bounds.bottom - rect.h)
    return rect
