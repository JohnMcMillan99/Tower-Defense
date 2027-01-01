"""Split Panel shop cards."""
import pygame
import pytest

from core.game import Game
from data.units import UNIT_TYPES
from ui import shop_card
from ui.layout import UILayout
from ui.renderer import Renderer


@pytest.fixture(autouse=True)
def _pygame():
    pygame.init()


@pytest.mark.parametrize("viewport", [None, (1024, 600), (1024, 768), (1280, 720), (1600, 900), (1920, 1080)])
def test_names_fit_without_truncation(viewport):
    rect = UILayout(Game(minimal_mode=True), viewport=viewport).shop_card_rect(0)
    for unit in UNIT_TYPES:
        size, lines = shop_card.fit_name(unit["name"], rect.w, rect.h)
        assert " ".join(lines) == unit["name"]
        assert all(shop_card._font(size).size(line)[0] <= rect.w - 8 for line in lines)


def _pixels(surf, rect):
    return pygame.image.tostring(surf.subsurface(rect), "RGB")


def _has_color(surf, rect, color):
    return any(tuple(surf.get_at((x, y)))[:3] == color
               for x in range(rect.x, rect.right) for y in range(rect.y, rect.bottom))


def test_shop_states_render():
    game = Game(minimal_mode=True)
    r = Renderer(game)
    r.screen = pygame.Surface((1280, 720))
    r.update_dimensions()
    game.shop = [{"type": "Neural Processor", "cost": 3}, None, None, None, None]
    game.shop_locked = [False] * 5
    card, empty = r.layout.shop_card_rect(0), r.layout.shop_card_rect(1)

    game.gold = 3
    r._draw_shop()
    bought_ok = _pixels(r.screen, card)
    assert _has_color(r.screen, card, r.tower_colors["Neural Processor"])
    assert tuple(r.screen.get_at((empty.centerx + 12, empty.centery + 12)))[:3] == r.CARD_EMP

    game.gold = 2
    r._draw_shop()
    assert _pixels(r.screen, card) != bought_ok
    assert _has_color(r.screen, card, shop_card.TOO_PRICEY)

    game.gold = 3
    game.shop_locked[0] = True
    r._draw_shop()
    assert _has_color(r.screen, card, shop_card.LOCK)


def test_unknown_type_and_tiny_rects_do_not_crash():
    surf = pygame.Surface((200, 200))
    for size in ((1, 1), (20, 20), (44, 98), (264, 114)):
        shop_card.draw_shop_card(surf, (0, 0, *size), "Mystery Tower Of Doom", 12, None, False, True)
