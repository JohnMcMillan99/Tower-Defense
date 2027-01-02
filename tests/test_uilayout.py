"""UILayout rect helpers — draw and click share one source of truth."""
import pygame

pygame.init()


def test_shop_and_reroll_rects():
    from ui.layout import UILayout
    from unittest.mock import MagicMock

    game = MagicMock()
    game.width = 18
    game.height = 14
    game.minimal_mode = True
    L = UILayout(game)
    shop = L.shop_region()
    header = L.shop_header_rect()
    card0 = L.shop_card_rect(0)
    card4 = L.shop_card_rect(4)
    assert card0.y >= header.bottom
    assert card0.x >= shop.x + 8
    assert card4.right <= L.reroll_rect().x
    assert shop.contains(card0) and shop.contains(card4)
    rr = L.reroll_rect()
    assert rr.w >= 32 and rr.h >= 48
    assert rr.right <= L.shop_col_w
    assert L.SHOP_H + L.BENCH_H >= 180


def test_top_row_shop_map_split_5_3():
    from ui.layout import UILayout
    from unittest.mock import MagicMock

    game = MagicMock()
    game.width = 18
    game.height = 14
    game.loot_bag = [None] * 4
    game.bench = [None] * 5
    L = UILayout(game)
    assert L.shop_col_w + L.map_col_w == L.GRID_W
    assert L.shop_col_w == (L.GRID_W * 5) // 8
    shop = L.shop_region()
    maps = L.map_column_region()
    assert shop.right == maps.left
    assert shop.top == maps.top == 0
    assert shop.h == maps.h == L.SHOP_H
    # Loot cards sit in the map column, above the tower bench
    card0 = L.loot_card_rect(0)
    assert maps.collidepoint(card0.center)
    assert card0.bottom < L.SHOP_H
    assert card0.y >= L.loot_header_rect().bottom
    assert card0.h >= 40
    assert card0.w >= 48
    left, right = L.rotate_button_rects()
    assert L.loot_header_rect().contains(left) and L.loot_header_rect().contains(right)
    assert not card0.colliderect(left)
    # Tower bench is 5 slots under both columns
    bench0 = L.bench_card_rect(0)
    assert bench0.y >= L.bench_header_rect().bottom
    assert L.bench_card_rect(4).right <= L.GRID_W
    assert L.tower_slots == 5
    assert L.loot_slots == 4
    left, right = L.rotate_button_rects()
    assert left.bottom <= L.SHOP_H
    assert right.bottom <= L.SHOP_H
    assert L.loot_card_rect(3).bottom <= L.SHOP_H - 8


def test_merge_action_rect_shared():
    from ui.layout import UILayout
    from unittest.mock import MagicMock

    game = MagicMock()
    game.width = 18
    game.height = 14
    game.bench = [None] * 5
    L = UILayout(game)
    font = pygame.font.Font(None, 20)
    a = L.merge_action_rect(0, 1, "Merge", font)
    b = L.merge_action_rect(0, 1, "Merge", font)
    assert a == b
    assert a.collidepoint(a.center)


def test_panel_buttons_do_not_overlap():
    from ui.layout import UILayout
    from unittest.mock import MagicMock

    game = MagicMock()
    game.width = 18
    game.height = 14
    game.minimal_mode = True
    L = UILayout(game)
    play, nxt, auto = L.panel_control_rects(show_spl=False)
    assert nxt.bottom <= auto.y and not play.colliderect(auto)
    play2, nxt2, auto2 = L.panel_control_rects(show_spl=True)
    assert nxt2.bottom <= auto2.y and not play2.colliderect(auto2)
    rail = L.core_rail_rect()
    assert rail.contains(play) and rail.contains(auto)


def test_inspector_target_chips_sit_above_sell():
    from ui.layout import UILayout
    from unittest.mock import MagicMock

    game = MagicMock()
    game.width = 18
    game.height = 14
    game.minimal_mode = True
    L = UILayout(game, viewport=(1280, 728))
    sell, _close = L.inspector_sell_close_rects()
    content = L.inspector_content_rect()
    for rect in L.inspector_target_rects():
        assert content.contains(rect)
        assert rect.bottom <= sell.y
        assert rect.w >= 60
    for rect in L.inspector_direction_rects():
        assert content.contains(rect)
        assert rect.bottom <= sell.y


def test_inspector_tabs_are_wide_enough_for_full_labels():
    import pygame
    from ui.layout import UILayout
    from unittest.mock import MagicMock

    pygame.font.init()
    font_s = pygame.font.SysFont("consolas", 13, bold=True)
    game = MagicMock()
    game.width = 18
    game.height = 14
    game.minimal_mode = True
    L = UILayout(game, viewport=(1280, 728))
    tabs = L.inspector_tab_rects()
    for name, label in (("tower", "Tower"), ("enemy", "Enemy")):
        assert tabs[name].w >= font_s.size(label)[0] + 8
    content = L.inspector_content_rect()
    from data.upgrades import UPGRADE_DEFS
    from ui.text import wrap_lines
    from ui.tooltips import INSPECTOR_UPGRADE_HINT
    hint = wrap_lines(font_s, INSPECTOR_UPGRADE_HINT, content.w - 8, max_lines=4)
    assert " ".join(hint) == INSPECTOR_UPGRADE_HINT
    for upgrade in UPGRADE_DEFS.values():
        assert content.w - 8 >= font_s.size(f"+ {upgrade['name']}")[0]
    assert content.w >= font_s.size("Hybrid · swarm adapts")[0]
    assert content.w >= font_s.size("Hybrid · Assims adapt")[0]
    assert content.w >= font_s.size("Weak: other lines +100%")[0]
    assert content.w >= font_s.size("Egrem T1 · spawned 4/4")[0]
    assert content.w >= font_s.size("Idle until next wave")[0]


def test_inspector_tabs_cover_width():
    from ui.layout import UILayout
    from unittest.mock import MagicMock

    game = MagicMock()
    game.width = 18
    game.height = 14
    L = UILayout(game)
    tabs = L.inspector_tab_rects()
    outer = L.inspector_rect()
    assert set(tabs) == {"tower", "enemy"}
    assert tabs["tower"].x >= outer.x
    assert tabs["enemy"].right <= outer.right
    assert outer.contains(tabs["tower"]) and outer.contains(tabs["enemy"])


def test_guide_next_stamps_fit_five_types():
    from ui.layout import UILayout
    from unittest.mock import MagicMock

    game = MagicMock()
    game.width = 18
    game.height = 14
    game.minimal_mode = True
    L = UILayout(game)
    guide = L.round_guide_rect(show_spl=False)
    assert guide.h >= L.GUIDE_H
    stamps = L.guide_stamp_rects(guide, guide.y + 48, 5, L.GUIDE_NEXT_STAMP)
    assert len(stamps) == 5
    assert stamps[0].h == 26
    assert stamps[-1].right <= guide.right - 4
    assert stamps[0].x >= guide.x
    insp = L.inspector_rect()
    assert insp.y >= guide.y + L.GUIDE_H


def test_viewport_fit_keeps_board_on_screen():
    from ui.layout import UILayout
    from unittest.mock import MagicMock

    wide = MagicMock()
    wide.width = 40
    wide.height = 28
    wide.loot_bag = [None] * 4
    wide.bench = [None] * 5
    L = UILayout(wide, viewport=(1600, 900))
    assert L.WIDTH == 1600 and L.HEIGHT == 900
    assert L.TILE <= 56
    assert L.grid_y + wide.height * L.TILE <= L.HEIGHT
    assert wide.width * L.TILE <= L.GRID_W

    tight = MagicMock()
    tight.width = 18
    tight.height = 14
    tight.loot_bag = [None] * 4
    tight.bench = [None] * 5
    L2 = UILayout(tight, viewport=(1600, 900))
    assert L2.TILE >= L.TILE

    huge = MagicMock()
    huge.width = 80
    huge.height = 60
    huge.loot_bag = [None] * 4
    huge.bench = [None] * 5
    L3 = UILayout(huge, viewport=(1280, 720))
    assert L3.TILE < 16
    assert L3.grid_y + huge.height * L3.TILE <= L3.HEIGHT
    assert huge.width * L3.TILE <= L3.GRID_W


def test_game_inspector_aliases():
    from core.game import Game

    g = Game(minimal_mode=True)
    assert g.tower_stats_open is True
    g.open_inspector("enemy", object())
    g.tower_stats_open = False
    assert g.tower_stats_open is False and g.inspector_mode == "enemy"
    g.close_inspector()
    g.open_inspector("enemy", object())
    assert g.selected_enemy is not None
    g.selected_enemy = None
    assert g.inspector_mode is None
