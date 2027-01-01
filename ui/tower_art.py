"""Shared tower look for the board, placement ghost, and damage panel."""
from __future__ import annotations

import os

import pygame

from ui import glyphs

BORDER_COLORS = {
    "pure": (255, 255, 255),
    "hybrid": (160, 110, 60),
    "egrem": (80, 255, 80),
}
BASE_BORDER = (220, 220, 255)
HIGHLIGHT = (0, 240, 255)

_FONTS = {}
_BADGES = {}


def merge_type(t):
    return t.get_merge_type() if hasattr(t, "get_merge_type") else "base"


def border_color(t):
    """White for pure, brown for hybrid, green for egrem, light blue for base."""
    return BORDER_COLORS.get(merge_type(t), BASE_BORDER)


def hybrid_parents(t):
    """The two root lineages of a hybrid, in a stable order. Empty otherwise."""
    if merge_type(t) != "hybrid":
        return ()
    loader = getattr(t, "_data_loader", None)
    for tree in (loader.get_hybrid_trees() if loader else []):
        if tree.get("result") == t.base_type and len(tree.get("parents") or []) == 2:
            return tuple(sorted(tree["parents"]))
    roots = sorted({p for p in (t.parents or []) if p != t.base_type})
    return tuple(roots[:2]) if len(roots) >= 2 else ()


def _badge(tier, size, frame):
    key = (tier, size, frame)
    if key in _BADGES and pygame.font.get_init():
        return _BADGES[key]
    if not pygame.font.get_init():
        pygame.font.init()
    font = _FONTS.get(size)
    if font is None:
        path = os.path.join(os.path.dirname(__file__), "..", "assets", "freesansbold.ttf")
        font = _FONTS[size] = pygame.font.Font(path if os.path.isfile(path) else None, size)
    text = font.render(str(tier), True, (255, 255, 255))
    text = text.subsurface(text.get_bounding_rect()).copy()
    h = text.get_height() + 4
    w = max(h, text.get_width() + 5)
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(surf, (12, 12, 18), surf.get_rect(), border_radius=3)
    pygame.draw.rect(surf, frame, surf.get_rect(), 1, border_radius=3)
    surf.blit(text, text.get_rect(center=surf.get_rect().center))
    _BADGES[key] = surf
    return surf


def draw_tower_art(surf, t, r, colors, glyph_pad=6, badge=True, overhang=0):
    """Frame in the pure/hybrid color, type or parent colors inside, symbol, tier number."""
    r = pygame.Rect(r)
    kind = merge_type(t)
    frame = border_color(t)
    width = max(3, min(6, r.w // 7)) if kind in ("pure", "hybrid") else max(1, min(2, r.w // 10))
    pygame.draw.rect(surf, frame, r)
    inner = r.inflate(-2 * width, -2 * width)
    parents = hybrid_parents(t)
    if parents:
        left, right = (colors.get(p, (150, 150, 150)) for p in parents)
        pygame.draw.rect(surf, (12, 12, 18), inner)  # keeps orange apart from the brown frame
        inner = inner.inflate(-2, -2)
        pygame.draw.rect(surf, left, inner)
        pygame.draw.polygon(surf, right, [(inner.right - 1, inner.y), (inner.right - 1, inner.bottom - 1), (inner.x, inner.bottom - 1)])
        # A smaller symbol leaves both parent colors visible.
        side = max(8, int(inner.w * 0.5))
        glyph = pygame.transform.scale(glyphs.get_glyph(t.base_type, 32), (side, side))
        surf.blit(glyph, glyph.get_rect(center=inner.center))
    else:
        pygame.draw.rect(surf, colors.get(t.base_type, (150, 150, 150)), inner)
        glyphs.blit_glyph(surf, t.base_type, r, pad=max(glyph_pad, width + 1), valign="center")
    tier = int(getattr(t, "merge_generation", 0) or 0)
    if badge and tier > 0:
        mark = _badge(tier, max(11, min(16, r.w // 2 + 1)), frame)
        surf.blit(mark, mark.get_rect(bottomright=(r.right + overhang, r.bottom + overhang)))
