"""Loot bag and milestone draft cards: tile shapes, upgrade icons, effects, and fitting towers."""
from __future__ import annotations

import math

import pygame

from core.milestone_draft import offer_label
from data.upgrades import UPGRADE_DEFS
from ui import board_art, kit
from ui.chrome import BORDER, CARD_RADIUS, SELECT_COLOR
from ui.flex import header_and_body
from ui.shop_card import INK, NAME, STRIP, fit_name
from ui.tower_art import draw_tower_art

TILE_C = (100, 170, 220)
UPG_C = (170, 120, 230)
ICON = (228, 205, 255)

_ICONS = {
    "switch_1": "up", "switch_2": "fast", "charge_1": "range", "charge_2": "bolt",
    "resist_1": "cool", "resist_2": "clock", "scan_1": "scan", "block_1": "shield",
    "block_2": "beam", "filter_1": "scope", "filter_2": "stun", "wild_1": "star", "wild_2": "cool",
}
_CACHE = {}


def is_tile(item):
    return isinstance(item, dict)


def tile_cells(item, grid=None):
    grid = grid if grid is not None else (item.get("path_grid") or [])
    return [(x, y) for y, row in enumerate(grid) for x, on in enumerate(row) if on]


def fitting_towers(game, item):
    eco = getattr(game, "economy", None)
    if eco is None or not isinstance(item, str):
        return []
    return [t for t in (getattr(game, "towers", None) or []) if eco.can_apply_upgrade(t, item)]


def effect_text(item):
    if is_tile(item):
        n = len(tile_cells(item))
        return f"Adds {n} tile{'s' if n != 1 else ''} to your path. Rotate it before placing." if n else "Extends your path."
    return str(UPGRADE_DEFS.get(item, {}).get("desc") or "Tower upgrade.")


def draw_shape(surf, grid, area, max_cell=30):
    grid = grid or []
    rows, cols = len(grid), max((len(r) for r in grid), default=0)
    if not rows or not cols:
        return
    k = max(4, min(max_cell, area.w // cols, area.h // rows))
    x0, y0 = area.centerx - cols * k // 2, area.centery - rows * k // 2
    for y in range(rows):
        for x in range(cols):
            kit.box(surf, (x0 + x * k + 1, y0 + y * k + 1, k - 2, k - 2), (34, 38, 54), radius=3)
    cells = tile_cells({}, grid)
    index = {c: i for i, c in enumerate(cells)}
    links = [(i, index[n]) for c, i in index.items() for n in ((c[0] + 1, c[1]), (c[0], c[1] + 1)) if n in index]
    centers = [(x0 + x * k + k // 2, y0 + y * k + k // 2) for x, y in cells]
    board_art.draw_lane(surf, centers, links, k + 2, edge=(200, 130, 72), fill=(96, 62, 40))


def _icon(item, size):
    """Upgrade chip, drawn supersampled and cached."""
    key = ("icon", item, size)
    if key in _CACHE:
        return _CACHE[key]
    S = 192
    s = pygame.Surface((S, S), pygame.SRCALPHA)
    c, h = S // 2, 70
    for o in (-40, 0, 40):
        pygame.draw.line(s, (120, 86, 165), (c + o, 4), (c + o, S - 4), 12)
        pygame.draw.line(s, (120, 86, 165), (4, c + o), (S - 4, c + o), 12)
    kit.box(s, (c - h, c - h, 2 * h, 2 * h), (40, 28, 58), UPG_C, 9, 18)
    u, w = 44, 11
    P = lambda pts: [(c + x * u, c + y * u) for x, y in pts]  # noqa: E731
    line = lambda pts, closed=False: pygame.draw.lines(s, ICON, closed, P(pts), w)  # noqa: E731
    ring = lambda r: pygame.draw.circle(s, ICON, (c, c), int(r * u), w)  # noqa: E731
    kind = _ICONS.get(item, "up")
    if kind == "bolt":
        pygame.draw.polygon(s, ICON, P([(.3, -1.1), (-.75, .15), (-.05, .15), (-.3, 1.1), (.75, -.2), (.05, -.2)]))
    elif kind == "scope":
        ring(.8)
        pygame.draw.circle(s, ICON, (c, c), 8)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            line([(dx * .5, dy * .5), (dx * 1.15, dy * 1.15)])
    elif kind == "range":
        ring(1.05)
        line([(-.5, 0), (.5, 0)])
        line([(0, -.5), (0, .5)])
    elif kind == "fast":
        for o in (-.45, .45):
            line([(o - .35, -.8), (o + .4, 0), (o - .35, .8)])
    elif kind == "cool":
        for i in range(3):
            a = math.pi / 3 * i + math.pi / 2
            dx, dy = math.cos(a), math.sin(a)
            line([(-dx, -dy), (dx, dy)])
    elif kind == "clock":
        ring(1.05)
        line([(0, -.6), (0, 0), (.45, .3)])
    elif kind == "scan":
        for x, y in ((-.6, .5), (.6, .5), (0, -.6)):
            pygame.draw.circle(s, ICON, P([(x, y)])[0], 15)
        line([(-.6, .5), (0, -.6), (.6, .5)])
    elif kind == "shield":
        line([(0, -1), (.85, -.65), (.7, .35), (0, 1), (-.7, .35), (-.85, -.65)], True)
    elif kind == "beam":
        pygame.draw.circle(s, ICON, P([(-.65, .65)])[0], 16)
        line([(-.65, .65), (.9, -.9)])
        line([(.2, -.9), (.9, -.9), (.9, -.2)])
    elif kind == "stun":
        pts = [((1.1 if i % 2 == 0 else .45) * math.cos(i * math.pi / 6), (1.1 if i % 2 == 0 else .45) * math.sin(i * math.pi / 6)) for i in range(12)]
        pygame.draw.polygon(s, ICON, P(pts))
    elif kind == "star":
        pts = [((1.1 if i % 2 == 0 else .48) * math.cos(-math.pi / 2 + i * math.pi / 5), (1.1 if i % 2 == 0 else .48) * math.sin(-math.pi / 2 + i * math.pi / 5)) for i in range(10)]
        pygame.draw.polygon(s, ICON, P(pts))
    else:
        pygame.draw.polygon(s, ICON, P([(0, -1.05), (.95, 0), (.35, 0), (.35, .95), (-.35, .95), (-.35, 0), (-.95, 0)]))
    out = _CACHE[key] = pygame.transform.smoothscale(s, (size, size))
    return out


def draw_art(surf, item, area, grid=None, max_icon=72, max_cell=30):
    if is_tile(item):
        draw_shape(surf, grid if grid is not None else item.get("path_grid"), area, max_cell)
    else:
        size = max(12, min(max_icon, area.w, area.h))
        img = _icon(item, size)
        surf.blit(img, img.get_rect(center=area.center))


def _render_loot(item, grid, w, h, selected):
    accent = TILE_C if is_tile(item) else UPG_C
    name = offer_label(item)
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    surf.fill(kit.mix(STRIP, SELECT_COLOR, 0.3) if selected else STRIP)
    if h < 70:  # extra bag slots wrap into short rows
        art = pygame.Rect(4, 4, max(12, h - 8), max(12, h - 8))
        draw_art(surf, item, art, grid)
        size, rows = fit_name(name, max(20, w - art.right - 4), 100)
        y = h // 2 - len(rows) * (size + 2) // 2
        for row in rows:
            kit.text(surf, row, (art.right + 4, y), color=NAME, f=kit.card_font(size), max_w=max(1, w - art.right - 8))
            y += size + 2
    else:
        size, rows = fit_name(name, w, h)
        text_h = max(2 * 15, len(rows) * (size + 2)) + 8
        top = max(20, h - text_h)
        surf.fill(kit.mix(accent, INK, 0.78), (0, 0, w, top))
        surf.set_clip(pygame.Rect(0, 0, w, top))
        stripe = kit.mix(accent, INK, 0.71)
        for x in range(-top, w, 12):
            pygame.draw.line(surf, stripe, (x, top), (x + top, 0), 4)
        draw_art(surf, item, pygame.Rect(6, 7, w - 12, top - 13), grid, max_icon=56, max_cell=24)
        surf.set_clip(None)
        pygame.draw.line(surf, accent, (0, top), (w, top), 2)
        y = top + (h - top - len(rows) * (size + 2)) // 2
        for row in rows:
            kit.text(surf, row, (w // 2, y), color=NAME, anchor="midtop", f=kit.card_font(size))
            y += size + 2
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=CARD_RADIUS)
    surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    pygame.draw.rect(surf, (240, 245, 255) if selected else accent, surf.get_rect(), 3 if selected else BORDER,
                     border_radius=CARD_RADIUS)
    return surf


def draw_loot_card(r, rect, item, selected=False):
    grid = None
    if is_tile(item):
        grid = item.get("path_grid") or []
        if selected and grid and getattr(r.game, "selected_map_tile", None) is not None:
            grid = r.game._rotate_grid(grid, getattr(r.game, "selected_tile_rotation", 0) or 0)
    key = ("loot", repr(item) if grid is None else (offer_label(item), repr(grid)), rect.w, rect.h, selected)
    img = _CACHE.get(key)
    if img is None:
        if len(_CACHE) > 160:
            _CACHE.clear()
        img = _CACHE[key] = _render_loot(item, grid, max(8, rect.w), max(8, rect.h), selected)
    r.screen.blit(img, rect.topleft)


def draw_draft(r):
    L, surf, game = r.layout, r.screen, r.game
    dim = pygame.Surface((L.WIDTH, L.HEIGHT), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 160))
    surf.blit(dim, (0, 0))
    panel = L.draft_panel_rect()
    draft = game.milestone_draft or {}
    kind = "BOSS" if draft.get("kind") == "boss" else "MINI-BOSS"
    r._hud_panel(panel, (16, 16, 24), f"{kind} DRAFT  ·  WAVE {draft.get('wave', '')}", accent=(140, 90, 190))
    _header, body = header_and_body(panel)
    kit.text(surf, "Choose one reward", (panel.centerx, body.y), 20, kit.TEXT, True, "midtop")
    mouse = pygame.mouse.get_pos()
    for i, item in enumerate(draft.get("offers") or []):
        _draft_card(r, L.draft_card_rect(i), i, item, L.draft_card_rect(i).collidepoint(mouse))


def _draft_card(r, rect, i, item, hover):
    surf, game = r.screen, r.game
    tile = is_tile(item)
    accent = TILE_C if tile else UPG_C
    fill = (30, 32, 44) if tile else (34, 29, 46)
    kit.box(surf, rect, kit.mix(fill, accent, 0.1) if hover else fill, (235, 235, 255) if hover else accent,
            3 if hover else 2, 10)
    key = kit.box(surf, (rect.x + 10, rect.y + 10, 22, 22), kit.WELL, accent, 1, 4)
    kit.text(surf, i + 1, key.center, 13, kit.TEXT, True, "center")
    kit.text(surf, "PATH TILE" if tile else "UPGRADE", (key.right + 8, key.centery), 13, accent, True, "midleft")

    inner_w = rect.w - 28
    traits = []
    if getattr(game, "draft_traits", False) and isinstance(item, str):
        traits = (UPGRADE_DEFS.get(item) or {}).get("traits") or []
    desc = effect_text(item)
    name_size = 17
    while name_size > 12 and kit.font(name_size, True).size(offer_label(item))[0] > inner_w:
        name_size -= 1
    need = 12 + 26 + 3 * 18 + (20 if getattr(game, "draft_traits", False) else 0) + 56
    art_h = max(40, min(120, rect.h - 40 - need))
    art = kit.box(surf, (rect.x + 12, rect.y + 40, rect.w - 24, art_h), (16, 16, 24))
    draw_art(surf, item, art.inflate(-12, -12), max_icon=80, max_cell=34)
    y = art.bottom + 12
    kit.text(surf, offer_label(item), (rect.centerx, y), name_size, kit.TEXT, True, "midtop", max_w=inner_w)
    y = kit.para(surf, desc, (rect.centerx, y + 26), inner_w, 14, (200, 202, 215), center=True, max_lines=3)
    if traits:
        kit.text(surf, "Traits: " + ", ".join(traits), (rect.centerx, y + 2), 13, (200, 170, 240), anchor="midtop",
                 max_w=inner_w)

    fy = rect.bottom - 40
    pygame.draw.line(surf, (60, 60, 80), (rect.x + 12, fy - 8), (rect.right - 12, fy - 8))
    if tile:
        kit.text(surf, "Attaches at the path end", (rect.centerx, fy + 13), 13, kit.MUTED, anchor="center", max_w=inner_w)
        return
    fits = sorted(fitting_towers(game, item), key=lambda t: -int(getattr(t, "merge_generation", 0) or 0))
    if not fits:
        kit.text(surf, "No placed tower fits yet", (rect.centerx, fy + 13), 13, (230, 160, 120), anchor="center",
                 max_w=inner_w)
        return
    label = kit.text(surf, f"Fits {len(fits)} tower{'s' if len(fits) != 1 else ''}", (rect.x + 14, fy + 13), 13,
                     kit.TEXT, anchor="midleft")
    room = max(0, (rect.right - 12 - label.right - 6) // 30)
    for j, t in enumerate(fits[:min(4, room)]):
        draw_tower_art(surf, t, pygame.Rect(rect.right - 40 - j * 30, fy, 26, 26), r.tower_colors, glyph_pad=3,
                       badge=False)
