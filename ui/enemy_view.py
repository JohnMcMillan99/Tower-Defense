"""Enemies on the board: scaled sprites, health bars, and decluttered name plates."""
from __future__ import annotations

import pygame

from config import HUD_CONFIG
from ui import enemy_art, kit
from ui.glyphs import blit_enemy

EGREM = (80, 255, 80)
GROUP_TILES = 3  # one name per group of the same type within this many tiles


def enemy_size(tile, name=None):
    return max(14, int(tile * 0.84 * enemy_art.SCALE.get(name, 1.0)))


def pick_labels(candidates, taken, tile, bounds):
    """Choose which name plates to show. candidates: [(name, center, image, forced)], best first."""
    shown, seen = [], {}
    for name, (cx, cy), img, forced in candidates:
        near = seen.setdefault(name, [])
        if not forced and any(abs(cx - x) + abs(cy - y) < tile * GROUP_TILES for x, y in near):
            continue
        off = tile // 2 + 9
        for dy in (-off, off - 1):
            r = img.get_rect(center=(cx, cy + dy)).inflate(8, 2)
            if forced or (bounds.contains(r) and r.collidelist(taken) < 0):
                shown.append((r, img))
                taken.append(r.inflate(6, 4))
                near.append((cx, cy))
                break
    return shown


def draw_enemies(r):
    show_bars = bool(HUD_CONFIG.get("enemy_health_bars", True))
    show_names = bool(HUD_CONFIG.get("enemy_names", True))
    surf, game, tile = r.screen, r.game, int(r.TILE)
    picked = getattr(game, "inspector_enemy", None) if getattr(game, "inspector_mode", None) == "enemy" else None
    live = []
    for e in game.enemies:
        pos = e.get_position()
        if pos:
            cx, cy = r._tile_center(*pos)
            name = getattr(e, "enemy_type", "Drone")
            live.append((e, (int(cx), int(cy)), name, enemy_size(tile, name)))
    if not live:
        return

    taken = [r._tile_rect(t.x, t.y).inflate(4, 4) for t in game.towers] + list(getattr(r, "_endpoint_rects", []))
    for e, c, name, size in live:
        stamp = pygame.Rect(0, 0, size, size)
        stamp.center = c
        pygame.draw.circle(surf, (8, 12, 10), c, max(6, int(size * 0.42)))
        blit_enemy(surf, name, stamp, enemy_art.facing_of(e))
        if getattr(e, "is_egrem_spawned", False):
            pygame.draw.circle(surf, EGREM, c, max(7, size // 2), 2)
        if getattr(e, "attuned", False):
            r._draw_shield_ring(e, c, size)
        taken.append(stamp)

    candidates = []
    for e, (cx, cy), name, size in live:
        if show_bars:
            bw, bh = max(12, int(tile * 0.7)), max(3, min(5, tile // 10))
            bx, by = cx - bw // 2, cy - tile // 2 + 1
            ratio = max(0.0, min(1.0, e.health / max(1, getattr(e, "max_health", 1))))
            surf.fill((8, 8, 12), (bx - 1, by - 1, bw + 2, bh + 2))
            surf.fill(r.HP_BG, (bx, by, bw, bh))
            fill = (220, 70, 70) if ratio < 0.3 else (220, 180, 60) if ratio < 0.6 else r.HP_FILL
            surf.fill(fill, (bx, by, int(bw * ratio), bh))
        r._draw_debuff_marks(e, (cx, cy), size)
        if show_names:
            label = str(getattr(e, "display_name", None) or name)
            color = EGREM if getattr(e, "is_egrem_spawned", False) else r.enemy_accents.get(name, (0, 200, 80))
            rank = (e is not picked, name != "Assimilator", -getattr(e, "position_index", 0))
            candidates.append((rank, (label, (cx, cy), kit.render(kit.font(12, True), label, color), e is picked)))

    if candidates:
        candidates.sort(key=lambda item: item[0])
        x0, y0 = r.world_to_screen(0, 0)
        bounds = pygame.Rect(x0, y0, game.width * tile, game.height * tile)
        for rect, img in pick_labels([c for _rank, c in candidates], taken, tile, bounds):
            kit.box(surf, rect, (10, 10, 15), radius=3)
            surf.blit(img, img.get_rect(center=rect.center))
