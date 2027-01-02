"""T4 path choice menu and path labels."""
import pygame

from core import path_traits, tower_paths
from ui import chrome, kit, menus, reward_card
from ui.flex import row
from ui.tower_art import draw_tower_art

ACCENT = (70, 220, 118)
COST = (240, 150, 120)
ICONS = {"stun": "filter_2", "beam": "block_2", "bolt": "charge_2", "up": "switch_1", "fast": "switch_2",
         "shield": "block_1", "range": "charge_1", "scan": "scan_1", "clock": "resist_2", "scope": "filter_1"}


COLORS = {"siege": (255, 150, 80), "swarm": (200, 140, 255), "guard": (100, 200, 255)}


def accent(path):
    return COLORS[path.trait]


def panel_rect(L):
    w = min(900, max(360, L.WIDTH - 80))
    h = min(640, max(300, L.HEIGHT - 40))
    return pygame.Rect((L.WIDTH - w) // 2, (L.HEIGHT - h) // 2, w, h)


def card_rects(L, n):
    p = panel_rect(L)
    body = pygame.Rect(p.x + 24, p.y + 112, p.w - 48, max(1, p.h - 136))
    if n == 2:
        body = body.inflate(-body.w // 4, 0)
    return row(body, n, gap=14)


def card_at(L, game, pos):
    for i, rect in enumerate(card_rects(L, len(tower_paths.options(game)))):
        if rect.collidepoint(pos):
            return i
    return None


def draw_menu(r):
    game, surf = r.game, r.screen
    tower = tower_paths.pending(game)
    if tower is None or game.game_over:
        return
    opts = tower_paths.options(game)
    menus.dim(surf, 200)
    top = tower_paths.capped(tower)
    tier = tower.merge_generation
    title = "KEEP ONE PATH" if len(opts) < len(tower_paths.LINES[tower.base_type]) else f"T{tier} PATH"
    sub = f"T{tier} {tower.base_type}  ·  Choose one path  ·  Combat paused"
    menus.window(surf, panel_rect(r.layout), title, sub, ACCENT)
    mouse = pygame.mouse.get_pos()
    for i, (path, rect) in enumerate(zip(opts, card_rects(r.layout, len(opts)))):
        _card(r, rect, i, path, tower, top, rect.collidepoint(mouse))


def _card(r, rect, i, path, tower, top, hover):
    surf = r.screen
    edge = accent(path)
    fill = chrome.mix(chrome.PLATE, edge, 0.08)
    kit.box(surf, rect, kit.mix(fill, edge, 0.1) if hover else fill, (255, 255, 255) if hover else edge,
            3 if hover else 2, 14)
    key = kit.box(surf, (rect.x + 16, rect.y + 10, 22, 22), kit.WELL, edge, 1, 4)
    kit.text(surf, i + 1, key.center, 13, kit.TEXT, True, "center")
    kit.text(surf, header(path), (key.right + 8, key.centery), 13, edge, True, "midleft")

    w, cx = rect.w - 28, rect.centerx
    foot = footer_height()
    art_h = max(36, min(90, rect.h - 215 - foot))
    art = chrome.draw_textured(surf, (rect.x + 12, rect.y + 40, rect.w - 24, art_h), strength=70)
    side = max(16, min(56, art_h - 12))
    draw_tower_art(surf, tower, pygame.Rect(cx - side - 10, art.centery - side // 2, side, side), r.tower_colors,
                   glyph_pad=4, badge=False)
    reward_card.draw_art(surf, ICONS.get(path.icon, "switch_1"),
                         pygame.Rect(cx + 6, art.centery - side // 2 - 4, side + 8, side + 8), max_icon=64)
    y = art.bottom + 10
    kit.text(surf, path.name, (cx, y), 19, kit.TEXT, True, "midtop", max_w=w)
    y = kit.para(surf, path.gain, (cx, y + 28), w, 14, (204, 232, 212), center=True, max_lines=3)
    y = kit.para(surf, path.cost, (cx, y + 4), w, 14, COST, center=True, max_lines=2)
    y += 8
    chrome.draw_conduit(surf, rect.x + 14, y, rect.w - 28, chrome.mix(edge, fill, 0.4), i + 1)
    kit.text(surf, f"{'Capstone' if top else 'At T5'}: {path.cap_name}", (cx, y + 10), 14, kit.GOLD, True, "midtop",
             max_w=w)
    kit.para(surf, path.cap, (cx, y + 30), w, 13, kit.TEXT if top else kit.MUTED, center=True, max_lines=3)
    footer(r, rect, path, tower, foot)


def header(path):
    return path_traits.TRAITS[path.trait][0].upper()


def footer_height():
    return 100


def footer(r, rect, path, tower, h):
    surf, edge = r.screen, accent(path)
    kit.text(surf, f"Best for: {path.use}", (rect.centerx, rect.bottom - h - 8), 13, kit.MUTED, anchor="midbottom",
             max_w=rect.w - 24)
    box = kit.box(surf, (rect.x + 10, rect.bottom - h, rect.w - 20, h - 10), kit.WELL, chrome.mix(edge, kit.WELL, 0.5),
                  1, 6)
    kit.text(surf, path_traits.status(r.game, path.trait, 1), (box.centerx, box.y + 8), 14, edge, True, "midtop",
             max_w=box.w - 12)
    kit.para(surf, path_traits.TRAITS[path.trait][1], (box.centerx, box.y + 28), box.w - 16, 12, (204, 212, 207),
             center=True, lh=16, max_lines=4)


def tracker_rect(r):
    """Trait tracker under the damage dock, or in the board's bottom-left corner."""
    L, rows = r.layout, path_traits.shown(r.game)
    if not rows:
        return None
    h = 34 + 20 * len(rows)
    dock = L.stats_dock_rect()
    if L.dock_w and dock.bottom + h + 8 <= L.HEIGHT:
        return pygame.Rect(dock.x + 4, dock.bottom + 6, dock.w - 8, h)
    area = L.board_area()
    return pygame.Rect(area.x + 8, area.bottom - h - 8, 190, h)


def draw_tracker(r):
    rect = tracker_rect(r)
    if rect is None:
        return None
    kit.box(r.screen, rect, (10, 13, 12), chrome.STEEL_HI, 2)
    kit.text(r.screen, "TRAITS", (rect.x + 10, rect.y + 7), 13, kit.TEXT, True)
    y = rect.y + 28
    for k, n in path_traits.shown(r.game):
        on = n >= path_traits.PAIR
        color = COLORS[k] if on else kit.MUTED
        kit.text(r.screen, path_traits.TRAITS[k][0], (rect.x + 10, y), 14, color, on)
        kit.text(r.screen, f"{n}/{path_traits.PAIR}" + ("  ON" if on else ""), (rect.right - 10, y), 14, color, on,
                 "topright")
        y += 20
    return rect


def tracker_tooltip(r, pos):
    rect = tracker_rect(r)
    if rect is None or not rect.collidepoint(pos):
        return None
    lines = ["Traits"]
    for k, _n in path_traits.shown(r.game):
        lines += [path_traits.status(r.game, k), path_traits.TRAITS[k][1]]
    return lines


def draw_board_labels(r):
    """Path name under each placed path tower."""
    for t in r.game.towers:
        path = tower_paths.of(t)
        if path is None:
            continue
        cell = r._tower_rect(t.x, t.y, t)
        f = kit.font(12, True)
        label = path.name + ("+" if tower_paths.capped(t) else "")
        tw, th = f.size(label)
        box = pygame.Rect(0, 0, tw + 10, th + 4)
        box.midtop = (cell.centerx, cell.bottom + 4)
        kit.box(r.screen, box, (10, 13, 12), accent(path), 1, 3)
        kit.text(r.screen, label, box.center, color=accent(path), anchor="center", f=f)


SHORT = {"Neural Processor": "Neural", "Plasma Capacitor": "Plasma", "Thermal Regulator": "Thermal",
         "Signal Router": "Router", "Quantum Field Gen": "Quantum", "Interlink Scanner": "Scanner"}


def bench_name(t, name):
    path = tower_paths.of(t)
    if path is None:
        return name
    return f"{path.name}\n{SHORT[t.base_type]}"


def inspector_entries(t):
    path = tower_paths.of(t)
    if path is None:
        return []
    lines = tower_paths.inspector_lines(t)
    cap = kit.GOLD if tower_paths.capped(t) else kit.MUTED
    head, desc = path_traits.inspector_lines(t)
    return [(lines[0], accent(path), None), (lines[1], kit.TEXT, None), (lines[2], cap, None),
            (head, accent(path), None), (desc, kit.MUTED, None)]
