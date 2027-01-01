"""Board background: soft grid, inset path lane with arrows, and start/end markers."""
from __future__ import annotations

import pygame

from ui import chrome, kit

FLOOR = (12, 13, 16)
FLOOR_ALT = (15, 17, 20)
TICK = (54, 60, 68)
FRAME = (96, 106, 116)
LANE_EDGE = (170, 108, 60)
LANE = (72, 48, 34)
ARROW = (215, 145, 85)
BLOCKED = (58, 60, 72)
SPAWN = (90, 230, 110)
CORE = (255, 110, 110)


def step(a, b):
    return ((b[0] > a[0]) - (b[0] < a[0]), (b[1] > a[1]) - (b[1] < a[1]))


def draw_lane(surf, centers, links, size, edge=LANE_EDGE, fill=LANE):
    """One continuous lane through `centers`, joined along each (a, b) index pair in `links`."""
    outer = max(4, int(size * 0.72))
    rim = max(1, min(3, size // 12))
    for color, w in ((edge, outer), (fill, max(2, outer - 2 * rim))):
        h = w // 2
        for cx, cy in centers:
            surf.fill(color, (cx - h, cy - h, w, w))
        for i, j in links:
            (ax, ay), (bx, by) = centers[i], centers[j]
            surf.fill(color, (min(ax, bx) - h, min(ay, by) - h, abs(bx - ax) + w, abs(by - ay) + w))


def _center(cell, t):
    return (cell[0] * t + t // 2, cell[1] * t + t // 2)


def draw_mount(surf, rect):
    """Housing around the board: a dark gutter with heavy corner clamps."""
    outer = rect.inflate(12, 12)
    surf.fill((4, 5, 6), outer)
    pygame.draw.rect(surf, chrome.STEEL_LO, outer, 1)
    k, t, c = 40, 4, chrome.STEEL
    for x, sx in ((outer.x, 1), (outer.right, -1)):
        for y, sy in ((outer.y, 1), (outer.bottom, -1)):
            surf.fill(c, (x if sx > 0 else x - k, y if sy > 0 else y - t, k, t))
            surf.fill(c, (x if sx > 0 else x - t, y if sy > 0 else y - k, t, k))
    for f in (0.3, 0.62):
        surf.fill(chrome.mix(chrome.SIGNAL, chrome.HULL, 0.4), (outer.x + int(outer.w * f), outer.y + 2, 28, 2))
        surf.fill(chrome.mix(chrome.SIGNAL, chrome.HULL, 0.4), (outer.right - int(outer.w * f) - 28, outer.bottom - 4, 28, 2))


def render_board(grid, path, t):
    """Cached background surface for one grid and path."""
    rows, cols = len(grid), len(grid[0]) if grid else 0
    surf = pygame.Surface((max(1, cols * t), max(1, rows * t)))
    surf.fill(FLOOR)
    for y in range(rows):
        for x in range(cols):
            if (x + y) % 2:
                surf.fill(FLOOR_ALT, (x * t, y * t, t, t))
    k = max(1, min(3, t // 12))
    for x in range(1, cols):
        for y in range(1, rows):
            surf.fill(TICK, (x * t - k, y * t, 2 * k + 1, 1))
            surf.fill(TICK, (x * t, y * t - k, 1, 2 * k + 1))
    on_path = set(path)
    loose = []
    for y in range(rows):
        for x in range(cols):
            cell = grid[y][x]
            if cell == "X":
                r = pygame.Rect(x * t + 3, y * t + 3, max(1, t - 6), max(1, t - 6))
                kit.box(surf, r, (30, 31, 40), BLOCKED, 1, 3)
                pygame.draw.line(surf, BLOCKED, (r.x + 4, r.bottom - 5), (r.right - 5, r.y + 4), 2)
            elif cell == "P" and (x, y) not in on_path:
                loose.append(_center((x, y), t))
    surf_rect = surf.get_rect()
    pygame.draw.rect(surf, FRAME, surf_rect, 2)
    if loose:
        draw_lane(surf, loose, [], t)
    if not path:
        return surf
    centers = [_center(c, t) for c in path]
    draw_lane(surf, centers, [(i, i + 1) for i in range(len(path) - 1)], t)
    for i in range(1, len(path) - 1):
        kit.chevron(surf, centers[i], step(path[i], path[i + 1]), max(2, t * 0.17), ARROW, max(1, t // 14))
    _marker(surf, centers[0], t, SPAWN, step(path[0], path[1]) if len(path) > 1 else (1, 0))
    if len(path) > 1:
        _marker(surf, centers[-1], t, CORE, None)
    return surf


def _marker(surf, c, t, color, d):
    cx, cy = c
    h = max(4, int(t * 0.42))
    kit.box(surf, (cx - h, cy - h, 2 * h, 2 * h), (14, 14, 20), color, max(1, min(3, t // 12)), max(2, t // 7))
    if d is not None:
        kit.chevron(surf, c, d, max(2, t * 0.2), color, max(2, t // 10))
    else:
        s = max(2, int(t * 0.2))
        pygame.draw.rect(surf, color, (cx - s, cy - s, 2 * s, 2 * s), max(1, min(3, t // 14)))
        q = max(1, s // 2)
        surf.fill(color, (cx - q, cy - q, 2 * q, 2 * q))


def endpoint_labels(path, occupied, t, cols, rows):
    """[(text, color, rect)] in board pixels, each on a free side of its endpoint."""
    if not path or t < 20:
        return []
    taken = set(path) | set(occupied)
    ends = [("IN", SPAWN, path[0])] + ([("CORE", CORE, path[-1])] if len(path) > 1 else [])
    bounds = pygame.Rect(0, 0, cols * t, rows * t)
    out = []
    for label, color, cell in ends:
        img = kit.render(kit.font(12, True), label, color)
        cx, cy = _center(cell, t)
        h = int(t * 0.42)
        for ox, oy in ((0, 1), (0, -1), (-1, 0), (1, 0)):
            n = (cell[0] + ox, cell[1] + oy)
            if n in taken or not (0 <= n[0] < cols and 0 <= n[1] < rows):
                continue
            r = img.get_rect(center=(cx + ox * (h + img.get_width() // 2 + 8), cy + oy * (h + 11))).inflate(8, 4)
            r.clamp_ip(bounds)
            out.append((label, color, r))
            break
    return out


def draw_label(surf, label, color, rect):
    kit.box(surf, rect, (10, 10, 15), radius=3)
    img = kit.render(kit.font(12, True), label, color)
    surf.blit(img, img.get_rect(center=rect.center))
