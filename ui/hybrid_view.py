"""Exposed and safe readouts for hybrids while placing and merging."""
import pygame

from core import hybrids
from ui import chrome, kit

EXPOSED = (255, 176, 64)
SAFE = (110, 200, 255)
BACK = (10, 13, 12)


def color(exposed):
    return EXPOSED if exposed else SAFE


def _panel(surf, rows, edge, place, bounds):
    """rows: [(text, color, bold)]. place(w, h) gives the wanted top-left."""
    fonts = [kit.font(15 if bold else 13, bold) for _t, _c, bold in rows]
    w = max(f.size(t)[0] for f, (t, _c, _b) in zip(fonts, rows)) + 24
    h = sum(f.get_height() + 4 for f in fonts) + 12
    rect = pygame.Rect(*place(w, h), w, h)
    rect.clamp_ip(pygame.Rect(bounds).inflate(-8, -8))
    kit.box(surf, rect, BACK, edge, 2)
    y = rect.y + 8
    for f, (t, c, _b) in zip(fonts, rows):
        kit.text(surf, t, (rect.centerx, y), color=c, anchor="midtop", f=f)
        y += f.get_height() + 4
    return rect


def ghost_rows(tower, path, gx, gy):
    """(exposed, rows) for a hybrid held over this cell, or None."""
    if not hybrids.is_scaled(tower):
        return None
    exposed = hybrids.beside_path(path, gx, gy)
    here, other = hybrids.damage_in(tower, exposed), hybrids.damage_in(tower, not exposed)
    risk = "Assimilators can latch here" if exposed else "Out of latch reach"
    return exposed, [
        (f"{hybrids.label(exposed).upper()} · {here} dmg", color(exposed), True),
        (risk, kit.TEXT, False),
        (f"{hybrids.label(not exposed)} cells: {other} dmg", kit.MUTED, False),
    ]


def mark_exposed_cells(r):
    """Faint amber on every open cell beside the path."""
    game = r.game
    cells = {(x + dx, y + dy) for x, y in game.path for dx, dy in hybrids.SIDES}
    for x, y in cells:
        if 0 <= x < game.width and 0 <= y < game.height and game.grid[y][x] == ".":
            pygame.draw.rect(r.screen, (150, 100, 36), r._tile_rect(x, y).inflate(-4, -4), 1)


def draw_ghost(r, tower, gx, gy):
    info = ghost_rows(tower, r.game.path, gx, gy)
    if info is None:
        return None
    exposed, rows = info
    cell = r._tile_rect(gx, gy)
    pygame.draw.rect(r.screen, color(exposed), cell.inflate(4, 4), 3)
    bounds = r.layout.board_area()

    def place(w, h):
        y = cell.y - h - 10
        return cell.centerx - w // 2, y if y >= bounds.y + 4 else cell.bottom + 10

    return _panel(r.screen, rows, color(exposed), place, bounds)


def merge_rows(tower):
    if not hybrids.is_scaled(tower):
        return []
    exposed, safe = hybrids.pair_lines(tower)
    return [(f"T{tower.merge_generation} {tower.get_display_name()}", kit.TEXT, True),
            (exposed, EXPOSED, True), (safe, SAFE, True)]


def draw_merge(r):
    info = r.game.economy.get_merge_preview_info()
    rows = merge_rows(r.game.merge_preview) if info else []
    if not rows:
        return None
    x1, _ = r.layout.bench_card_center(info["idx1"])
    x2, _ = r.layout.bench_card_center(info["idx2"])
    bounds = r.layout.board_area()
    return _panel(r.screen, rows, chrome.STEEL_HI, lambda w, h: ((x1 + x2) // 2 - w // 2, bounds.y + 6), bounds)
