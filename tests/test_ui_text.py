"""Shared text fitting and shop tooltip copy."""
import pygame

from ui.chrome import draw_box
from ui.text import blit_in, blit_wrapped, ellipsize, wrap_lines
from ui.tooltips import loot_tooltip_lines, tower_tooltip_lines

pygame.init()


def test_ellipsize_keeps_short_text():
    font = pygame.font.Font(None, 16)
    assert ellipsize(font, "Shop", 200) == "Shop"


def test_ellipsize_fits_narrow_width():
    font = pygame.font.Font(None, 16)
    shown = ellipsize(font, "Neural Processor", 48)
    assert shown.endswith("...")
    assert font.size(shown)[0] <= 48


def test_wrap_lines_respects_width_and_max_lines():
    font = pygame.font.Font(None, 16)
    lines = wrap_lines(font, "Locks one target and ramps damage", 70, max_lines=2)
    assert 1 <= len(lines) <= 2
    assert all(font.size(line)[0] <= 70 for line in lines)


def test_shop_tooltip_includes_role_and_stats():
    lines = tower_tooltip_lines("Thermal Regulator", cost=3)
    blob = " ".join(lines)
    assert "Thermal Regulator" in blob
    assert "DMG 4" in blob
    assert "Range 3" in blob
    assert "Cost $3" in blob
    assert "Click to buy" in blob


def test_loot_upgrade_tooltip_uses_upgrade_desc():
    lines = loot_tooltip_lines("switch_1")
    blob = " ".join(lines)
    assert "Overclock Driver" in blob
    assert "+25% dmg" in blob


def test_blit_in_clips_to_rect():
    surf = pygame.Surface((80, 40))
    surf.fill((0, 0, 0))
    font = pygame.font.Font(None, 20)
    blit_in(surf, font, "OVERFLOWING LABEL", pygame.Rect(8, 8, 40, 12), (255, 255, 255), pad=4)
    assert surf.get_at((4, 4))[:3] == (0, 0, 0)
    assert surf.get_at((60, 30))[:3] == (0, 0, 0)


def test_blit_wrapped_stays_inside_short_rect():
    surf = pygame.Surface((80, 40))
    surf.fill((0, 0, 0))
    font = pygame.font.Font(None, 16)
    blit_wrapped(surf, font, "Neural Processor Extra Words", pygame.Rect(4, 4, 50, 18), (255, 255, 255), pad=1, max_lines=2)
    # Pixels below the clip rect stay untouched.
    assert surf.get_at((10, 30))[:3] == (0, 0, 0)


def test_rounded_box_draws_without_error():
    surf = pygame.Surface((80, 40))
    draw_box(surf, pygame.Rect(2, 2, 76, 36), (40, 40, 55), border=(156, 164, 184), width=2, radius=8)
    assert surf.get_at((40, 20))[:3] == (40, 40, 55)
