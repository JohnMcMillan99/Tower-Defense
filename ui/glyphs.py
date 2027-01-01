"""Circuit Relics — 32×32 pixel glyphs. PNG in assets/glyphs/ overrides the fallback."""
from __future__ import annotations

import math
import os
import pygame

from ui import enemy_art

_CACHE = {}
_SIZE = 32

# Identity accents (lineage white/brown stay out of these)
_TOWER_PALETTE = {
    "Neural Processor": ((40, 70, 140), (90, 160, 255)),
    "Plasma Capacitor": ((110, 25, 80), (255, 110, 200)),
    "Thermal Regulator": ((120, 60, 10), (255, 160, 50)),
    "Signal Router": ((70, 30, 110), (190, 110, 255)),
    "Quantum Field Gen": ((90, 80, 20), (255, 210, 60)),
    "Interlink Scanner": ((60, 8, 12), (255, 90, 90)),
    "Nanite Swarm": ((20, 20, 24), (70, 70, 80)),
}

# Enemy silhouettes live in ui/enemy_art.py
_ENEMY_PALETTE = enemy_art.PALETTE

ENEMY_STAMP_ORDER = ("Drone", "Scout", "Harvester", "Adaptor", "Assimilator")


def ordered_composition_names(composition, limit=5):
    """Stable type order for Round Guide stamps. Unknown keys append."""
    if not composition:
        return []
    known = [n for n in ENEMY_STAMP_ORDER if n in composition]
    extra = [k for k in composition if k not in ENEMY_STAMP_ORDER]
    return (known + extra)[: max(0, int(limit))]


def _assets_dir():
    return os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "assets", "glyphs"))


def _slug(name: str) -> str:
    return name.lower().replace(" ", "_")


def _fallback_tower(name: str, size: int) -> pygame.Surface:
    dark, light = _TOWER_PALETTE.get(name, ((50, 50, 60), (180, 180, 190)))
    surf = pygame.Surface((size, size))
    surf.fill((8, 8, 12))
    pygame.draw.rect(surf, dark, (2, 2, size - 4, size - 4))
    pygame.draw.rect(surf, light, (2, 2, size - 4, size - 4), 2)
    mid = size // 2
    pygame.draw.rect(surf, light, (0, mid - 3, 4, 6))
    pygame.draw.rect(surf, light, (size - 4, mid - 3, 4, 6))
    if name == "Neural Processor":
        pygame.draw.line(surf, light, (8, 10), (size - 8, 10), 2)
        pygame.draw.line(surf, light, (mid, 10), (mid, size - 8), 2)
        pygame.draw.rect(surf, light, (mid - 3, size - 12, 6, 6))
    elif name == "Plasma Capacitor":
        for dx, dy in ((0, -6), (-6, 5), (6, 5)):
            pygame.draw.circle(surf, light, (mid + dx, mid + dy), 4)
    elif name == "Thermal Regulator":
        pygame.draw.polygon(surf, light, [(mid, 7), (size - 8, size - 8), (8, size - 8)], 2)
    elif name == "Signal Router":
        pygame.draw.lines(surf, light, False, [(8, 8), (mid, mid), (size - 8, 8)], 2)
        pygame.draw.lines(surf, light, False, [(8, size - 8), (mid, mid), (size - 8, size - 8)], 2)
    elif name == "Quantum Field Gen":
        # Sniper reticle.
        pygame.draw.circle(surf, light, (mid, mid), 8, 2)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            pygame.draw.line(surf, light, (mid + dx * 4, mid + dy * 4), (mid + dx * 11, mid + dy * 11), 2)
        pygame.draw.circle(surf, (255, 245, 210), (mid, mid), 1)
    elif name == "Interlink Scanner":
        # Broadcast antenna: a mast sending arcs to both sides.
        c = (mid, 13)
        pygame.draw.polygon(surf, light, [c, (mid - 5, 26), (mid + 5, 26)], 2)
        pygame.draw.line(surf, light, c, (mid, 26), 2)
        pygame.draw.circle(surf, (255, 220, 220), c, 3)
        for r in (6, 10):
            for side in (1, -1):
                pts = [(c[0] + side * r * math.cos(a / 10), c[1] + r * math.sin(a / 10)) for a in range(-8, 9, 2)]
                pygame.draw.lines(surf, light, False, pts, 2)
    else:
        pygame.draw.lines(surf, light, True, [(mid, 6), (size - 8, 12), (size - 10, size - 8), (10, size - 8), (8, 12)], 2)
    return surf


def _fallback_enemy(name: str, size: int) -> pygame.Surface:
    """Bug silhouettes without chip pins, so they do not read as towers."""
    return enemy_art.sprite(name, size)


def _fallback(name: str, size: int) -> pygame.Surface:
    if name in _ENEMY_PALETTE:
        return _fallback_enemy(name, size)
    return _fallback_tower(name, size)


def get_glyph(name: str, size: int = _SIZE) -> pygame.Surface:
    key = (name, size)
    if key in _CACHE:
        return _CACHE[key]
    path = os.path.join(_assets_dir(), f"{_slug(name)}.png")
    if os.path.isfile(path):
        img = pygame.image.load(path)
        if img.get_size() != (size, size):
            img = pygame.transform.scale(img, (size, size))
        _CACHE[key] = img
        return img
    surf = _fallback(name, size)
    _CACHE[key] = surf
    return surf


_OVERRIDES = {}


def has_override(name):
    if name not in _OVERRIDES:
        _OVERRIDES[name] = os.path.isfile(os.path.join(_assets_dir(), f"{_slug(name)}.png"))
    return _OVERRIDES[name]


def blit_enemy(screen, name, dest_rect, facing=(0, -1)):
    """Map sprite turned along the path. PNG overrides and unknown types use blit_glyph."""
    if enemy_art.has_art(name) and not has_override(name):
        screen.blit(enemy_art.sprite(name, dest_rect.w, facing), dest_rect.topleft)
    else:
        blit_glyph(screen, name, dest_rect, pad=0, valign="center")


def blit_glyph(screen, name, dest_rect, pad=4, valign="top"):
    """Draw a glyph in dest_rect. Shop/bench use top pad; map units use center."""
    inner = max(12, min(dest_rect.w, dest_rect.h) - pad * 2)
    if enemy_art.has_art(name) and not has_override(name):
        scaled = enemy_art.sprite(name, inner)
    else:
        scaled = pygame.transform.scale(get_glyph(name, 32), (inner, inner))
    x = dest_rect.x + (dest_rect.w - inner) // 2
    if valign == "center":
        y = dest_rect.y + (dest_rect.h - inner) // 2
    else:
        y = dest_rect.y + pad
    screen.blit(scaled, (x, y))
