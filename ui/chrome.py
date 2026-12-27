"""Shared HUD chrome: rounded boxes, thicker borders, one contrast language."""
from __future__ import annotations

import pygame

RADIUS = 8
CARD_RADIUS = 6
BORDER = 2
BORDER_SELECTED = 3
BORDER_COLOR = (156, 164, 184)
BORDER_EMPTY = (78, 84, 102)
SELECT_COLOR = (120, 168, 255)


def draw_box(surf, rect, fill, border=BORDER_COLOR, width=BORDER, radius=RADIUS):
    """Fill a rounded rect and stroke it. Width 0 skips the border."""
    rect = pygame.Rect(rect)
    pygame.draw.rect(surf, fill, rect, border_radius=radius)
    if width and border is not None:
        pygame.draw.rect(surf, border, rect, width, border_radius=radius)
    return rect


def draw_card(surf, rect, fill, selected=False, empty=False, accent=None):
    border = SELECT_COLOR if selected else (BORDER_EMPTY if empty else BORDER_COLOR)
    width = BORDER_SELECTED if selected else BORDER
    draw_box(surf, rect, fill, border=border, width=width, radius=CARD_RADIUS)
    if accent and not empty:
        bar = pygame.Rect(rect.x + 4, rect.y + 3, max(4, rect.w - 8), 3)
        pygame.draw.rect(surf, accent, bar, border_radius=2)
    return rect
