"""
Shared UI layout — single source of truth for draw + click hitboxes.

Top row (over grid width): Shop (5/8) | Map tiles (3/8)
Second row: Tower bench full width
Panels reserve a header row, then flow cards through flex/grid helpers.
"""
import pygame

from ui import damage_panel
from ui.flex import GAP, HEADER_H, PAD, grid, header_actions, header_and_body, inset, row, split_end


class UILayout:
    """Compute screen rects from game grid size. Recreate/refresh after expand."""

    TILE = 40
    SHOP_H = 156
    BENCH_H = 128
    PANEL_RIGHT_W = 280
    PANEL_LEFT_W = 256  # damage dock

    # Top-row column split (shop : map tiles)
    TOP_SHOP_RATIO = 5
    TOP_MAP_RATIO = 3

    SHOP_CARD_W = 74
    SHOP_CARD_H = 72
    SHOP_CARD_GAP = 80
    SHOP_PAD_X = 10
    SHOP_PAD_Y = 16

    TOWER_BENCH_SLOTS = 5
    BENCH_CARD_W = 74
    BENCH_CARD_H = 58
    BENCH_CARD_GAP = 80
    BENCH_ORIGIN_X = 12
    BENCH_ORIGIN_Y_OFFSET = 16

    MAP_BENCH_SLOTS = 4
    MAP_CARD_W = 72
    MAP_CARD_H = 34
    MAP_CARD_GAP = 78
    MAP_PAD_X = 8
    MAP_PAD_Y = 16

    UPGRADE_SLOTS = 0
    UPGRADE_CARD_W = 50
    UPGRADE_CARD_H = 80
    UPGRADE_CARD_GAP = 55

    REROLL_SIZE = 48
    BTN_W = 112
    BTN_H = 28
    MERGE_PAD = (13, 8)
    GUIDE_W = 180
    GUIDE_H = 206
    GUIDE_MAX_H = 560
    GUIDE_DOCK_MAX_H = 440
    INSPECTOR_DOCK_H = 380
    GUIDE_NEXT_STAMP = 26
    GUIDE_PIP_STAMP = 14
    INSPECTOR_MIN_CONTENT_H = 220

    def __init__(self, game, viewport=None):
        self.viewport = viewport
        self.refresh(game)

    def refresh(self, game, viewport=None):
        self.game = game
        if viewport is not None:
            self.viewport = viewport
        self._size_hud_bands()
        self.dock_w = self.PANEL_LEFT_W if getattr(game, "tower_stats_open", True) is not False else 0
        if self.viewport:
            from config import DISPLAY_CONFIG
            vw, vh = self.viewport
            self.WIDTH = int(vw)
            self.HEIGHT = int(vh)
            self.GRID_W = max(1, self.WIDTH - self.PANEL_RIGHT_W)
            avail_h = max(1, self.HEIGHT - self.SHOP_H - self.BENCH_H)
            margin = 16  # room for the board housing
            tile_w = max(1, self.GRID_W - self.dock_w - margin) // max(1, int(game.width))
            tile_h = max(1, avail_h - margin) // max(1, int(game.height))
            lo = int(DISPLAY_CONFIG.get("min_tile", 16))
            hi = int(DISPLAY_CONFIG.get("max_tile", 56))
            fitted = min(tile_w, tile_h)
            if fitted >= lo:
                self.TILE = max(lo, min(hi, fitted))
            else:
                self.TILE = max(1, fitted)
        else:
            self.TILE = type(self).TILE
            self.GRID_W = self.dock_w + game.width * self.TILE
            self.WIDTH = self.GRID_W + self.PANEL_RIGHT_W
            self.HEIGHT = self.SHOP_H + self.BENCH_H + game.height * self.TILE
        self.grid_y = self.SHOP_H + self.BENCH_H
        # The board sits centered in the space under the HUD, between the side docks.
        self.board_x = self.dock_w + max(0, (self.GRID_W - self.dock_w - int(game.width) * self.TILE) // 2)
        self.board_y = self.grid_y + max(0, (self.HEIGHT - self.grid_y - int(game.height) * self.TILE) // 2)

        total = self.TOP_SHOP_RATIO + self.TOP_MAP_RATIO
        self.shop_col_w = (self.GRID_W * self.TOP_SHOP_RATIO) // total
        self.map_col_w = self.GRID_W - self.shop_col_w
        self.map_col_x = self.shop_col_w

        self.loot_slots = len(getattr(game, "loot_bag", None) or [None] * self.MAP_BENCH_SLOTS)
        self.tower_slots = len(getattr(game, "bench", None) or [None] * self.TOWER_BENCH_SLOTS)

        self._shop_cards = []
        self._reroll = pygame.Rect(0, 0, self.REROLL_SIZE, self.REROLL_SIZE)
        self._bench_cards = []
        self._loot_cards = []
        self._loot_title = pygame.Rect(0, 0, 1, 1)
        self._rotate = (pygame.Rect(0, 0, 1, 1), pygame.Rect(0, 0, 1, 1))
        self._layout_shop()
        self._layout_loot()
        self._layout_bench()
        self.map_bench_x = self._loot_cards[0].x if self._loot_cards else self.map_col_x + PAD
        self.map_bench_y = self._loot_cards[0].y if self._loot_cards else HEADER_H + PAD
        self.MAP_BENCH_X = self.map_bench_x

        self.upgrade_bench_y = self.HEIGHT + 200
        self.upgrade_bench_x = self.GRID_W + 10

    def _size_hud_bands(self):
        if self.viewport:
            vh = int(self.viewport[1])
            hud_budget = max(280, min(312, vh * 38 // 100))
            self.SHOP_H = max(152, min(168, hud_budget * 54 // 100))
            self.BENCH_H = max(120, min(136, hud_budget - self.SHOP_H))
        else:
            self.SHOP_H = 156
            self.BENCH_H = 128

    def _layout_shop(self):
        _header, body = header_and_body(self.shop_region())
        cards_area, reroll_slot = split_end(body, self.REROLL_SIZE, gap=GAP)
        self._shop_cards = row(cards_area, 5, gap=GAP)
        self._reroll = pygame.Rect(
            reroll_slot.x,
            reroll_slot.y,
            reroll_slot.w,
            reroll_slot.h,
        )

    def _layout_loot(self):
        header, body = header_and_body(self.map_column_region())
        title, actions = header_actions(header, 2, 26, gap=6)
        self._loot_title = title
        self._rotate = (actions[0], actions[1])
        slots = max(4, self.loot_slots)
        # Four bag slots read better as one row; extra slots wrap into a grid.
        cols = 4 if slots <= 4 else 2
        rows_n = 1 if cols == 4 else max(2, (slots + cols - 1) // cols)
        self._loot_cards = grid(body, cols, rows_n, gap=GAP)[:slots]

    def _layout_bench(self):
        bench = pygame.Rect(0, self.SHOP_H, self.GRID_W, self.BENCH_H)
        _header, body = header_and_body(bench)
        slots = max(5, self.tower_slots)
        max_w = 128
        gap = GAP
        total_w = min(body.w, slots * max_w + (slots - 1) * gap)
        area = pygame.Rect(body.x, body.y, total_w, body.h)
        self._bench_cards = row(area, slots, gap=gap)

    # --- Top row regions ---
    def shop_region(self):
        return pygame.Rect(0, 0, self.shop_col_w, self.SHOP_H)

    def map_column_region(self):
        return pygame.Rect(self.map_col_x, 0, self.map_col_w, self.SHOP_H)

    def shop_header_rect(self):
        header, _body = header_and_body(self.shop_region())
        return header

    def loot_header_rect(self):
        header, _body = header_and_body(self.map_column_region())
        return header

    def loot_title_rect(self):
        return self._loot_title.copy()

    def bench_header_rect(self):
        header, _body = header_and_body(pygame.Rect(0, self.SHOP_H, self.GRID_W, self.BENCH_H))
        return header

    # --- Shop ---
    def shop_card_rect(self, i):
        if 0 <= i < len(self._shop_cards):
            return self._shop_cards[i].copy()
        return pygame.Rect(-100, -100, 1, 1)

    def reroll_rect(self):
        return self._reroll.copy()

    # --- Tower bench ---
    def bench_card_rect(self, i):
        if 0 <= i < len(self._bench_cards):
            return self._bench_cards[i].copy()
        return pygame.Rect(-100, -100, 1, 1)

    def bench_controls(self):
        """(title, sell, auto-merge) rects along the bench header."""
        title, (sell, auto) = header_actions(self.bench_header_rect(), 2, 150)
        return title, sell, auto

    def bench_card_center(self, i):
        r = self.bench_card_rect(i)
        return r.centerx, r.centery

    # --- Loot bag ---
    def loot_card_rect(self, i):
        if 0 <= i < len(self._loot_cards):
            return self._loot_cards[i].copy()
        return pygame.Rect(-100, -100, 1, 1)

    def map_tile_card_rect(self, i):
        return self.loot_card_rect(i)

    def map_bench_region(self):
        return self.map_column_region()

    def rotate_button_rects(self):
        return self._rotate[0].copy(), self._rotate[1].copy()

    def merge_action_rect(self, idx1, idx2, label, font):
        cx1, cy = self.bench_card_center(min(idx1, idx2))
        cx2, _ = self.bench_card_center(max(idx1, idx2))
        mid_x = (cx1 + cx2) // 2
        surf = font.render(str(label), True, (0, 0, 0))
        rect = surf.get_rect(center=(mid_x, cy))
        pad_x, pad_y = self.MERGE_PAD
        rect.inflate_ip(pad_x, pad_y)
        rect.height = max(rect.height, (cy + 34) - rect.top)
        return rect

    def upgrade_card_rect(self, i):
        return pygame.Rect(-100, -100, 1, 1)

    def upgrade_bench_region(self):
        return pygame.Rect(-100, -100, 1, 1)

    def board_area(self):
        """Free space the board is centered in."""
        return pygame.Rect(self.dock_w, self.grid_y, max(1, self.GRID_W - self.dock_w), max(1, self.HEIGHT - self.grid_y))

    def stats_dock_rect(self):
        """Damage dock, as tall as its rows up to the space under the bench."""
        if not self.dock_w:
            return pygame.Rect(-100, -100, 0, 0)
        rows = max(1, damage_panel.shown_rows(self.game))
        need = 2 * PAD + HEADER_H + GAP + damage_panel.HEADER_H + rows * damage_panel.ROW_H + 6
        return pygame.Rect(0, self.grid_y, self.dock_w, min(need, max(80, self.HEIGHT - self.grid_y)))

    def stats_limit_rects(self):
        """{top_only: rect} for the Top 10 / All toggle beside the dock heading."""
        header = header_and_body(self.stats_dock_rect())[0]
        every = pygame.Rect(header.right - 34, header.centery - 10, 34, 20)
        return {True: pygame.Rect(every.x - 58, every.y, 56, 20), False: every}

    def stats_content_rect(self):
        body = header_and_body(self.stats_dock_rect())[1]
        return pygame.Rect(body.x, body.y, body.w, max(0, body.h - 6))

    def core_rail_rect(self):
        return pygame.Rect(self.GRID_W, 0, self.PANEL_RIGHT_W, self._core_rows(self.show_spl())["actions"].bottom + PAD)

    def core_body_rect(self):
        _header, body = header_and_body(self.core_rail_rect())
        return body

    # --- Right panel controls ---
    CORE_BODY_TOP = PAD + HEADER_H + GAP

    def _core_rows(self, show_spl=False):
        """Stacked rows of the Core panel, top to bottom."""
        x, w, y = self.GRID_W + PAD, self.PANEL_RIGHT_W - 2 * PAD, self.CORE_BODY_TOP
        spec = [("stats", 54, 8)] + ([("xp", 26, 8)] if show_spl else [])
        spec += [("next", 36, 8), ("speed", 24, 6), ("toggles", 24, 6), ("actions", 24, 0)]
        rows = {}
        for name, h, gap in spec:
            rows[name] = pygame.Rect(x, y, w, h)
            y += h + gap
        return rows

    def core_stat_rects(self):
        return row(self._core_rows()["stats"], 3, gap=6)

    def core_xp_rect(self):
        return self._core_rows(True)["xp"]

    def stats_toggle_rect(self):
        return row(self._core_rows(self.show_spl())["actions"], 3, gap=5)[1]

    def hud_toggle_rects(self):
        cells = row(self._core_rows(self.show_spl())["toggles"], 4, gap=4)
        return {"bars": cells[0], "names": cells[1], "pops": cells[2]}

    def panel_control_rects(self, show_spl=False):
        """(menu, next wave, auto)."""
        rows = self._core_rows(show_spl)
        auto, _stats, menu = row(rows["actions"], 3, gap=5)
        return menu, rows["next"], auto

    def radius_toggle_rect(self, show_spl=False):
        return row(self._core_rows(show_spl)["toggles"], 4, gap=4)[3]

    def speed_button_rects(self, show_spl=False):
        return row(self._core_rows(show_spl)["speed"], 3, gap=5)

    def show_spl(self, game=None):
        g = game or self.game
        return (not getattr(g, "minimal_mode", True)) and hasattr(g, "shop_power_level")

    def _guide_top(self):
        return self.core_rail_rect().bottom + 8

    def _docked_guide_h(self):
        """Guide height above a docked inspector, leaving the inspector a usable share."""
        spare = self.HEIGHT - self._guide_top() - 24 - self.INSPECTOR_DOCK_H
        return max(self.GUIDE_H, min(self.GUIDE_DOCK_MAX_H, spare))

    def round_guide_rect(self, show_spl=None):
        """Room for the Round Guide. It shrinks while an inspector docks below."""
        top = self._guide_top()
        h = self._docked_guide_h() if self._inspector_open() else max(
            self.GUIDE_H, min(self.GUIDE_MAX_H, self.HEIGHT - top - 28))
        return pygame.Rect(self.GRID_W + 8, top, self.PANEL_RIGHT_W - 16, h)

    def guide_stamp_rects(self, guide, y, count, size, x0=None):
        if x0 is None:
            x0 = guide.x + 8
        gap = 4
        out = []
        for i in range(max(0, int(count))):
            r = pygame.Rect(x0 + i * (size + gap), y, size, size)
            if r.right > guide.right - 8:
                break
            out.append(r)
        return out

    def _inspector_docked_rect(self):
        bottom_margin = 24
        top = self._guide_top() + self._docked_guide_h() + 8
        return pygame.Rect(
            self.GRID_W + 8,
            top,
            self.PANEL_RIGHT_W - 16,
            max(80, self.HEIGHT - top - bottom_margin),
        )

    @staticmethod
    def _inspector_body(outer):
        _header, body = header_and_body(outer, header_h=26, pad=8, gap=6)
        return pygame.Rect(body.x, body.y, body.w, max(20, body.h - 32))

    def _inspector_open(self):
        mode = getattr(self.game, "inspector_mode", None)
        return isinstance(mode, str) and bool(mode)

    def inspector_covers_guide(self):
        """On short windows an open inspector takes over the Round Guide area."""
        if not self._inspector_open():
            return False
        return self._inspector_body(self._inspector_docked_rect()).h < self.INSPECTOR_MIN_CONTENT_H

    def inspector_rect(self):
        if not self.inspector_covers_guide():
            return self._inspector_docked_rect()
        top = self._guide_top()
        return pygame.Rect(self.GRID_W + 8, top, self.PANEL_RIGHT_W - 16, max(80, self.HEIGHT - top - 24))

    def inspector_tab_rects(self):
        outer = self.inspector_rect()
        header, _body = header_and_body(outer, header_h=26, pad=6, gap=4)
        cells = row(header, 2, gap=4)
        return {"tower": cells[0], "enemy": cells[1]}

    def inspector_content_rect(self):
        return self._inspector_body(self.inspector_rect())

    def inspector_close_rect(self):
        outer = self.inspector_rect()
        inner = inset(outer, 8)
        return pygame.Rect(inner.x + 16, inner.bottom - 26, inner.w - 32, 26)

    def inspector_sell_close_rects(self):
        content = self.inspector_content_rect()
        y = content.bottom - 26
        sell = pygame.Rect(content.x, y, 72, 24)
        close = pygame.Rect(content.right - 72, y, 72, 24)
        return sell, close

    def inspector_action_band(self, height=22):
        content = self.inspector_content_rect()
        sell, _close = self.inspector_sell_close_rects()
        h = max(22, int(height))
        y = max(content.y, sell.y - 6 - h)
        return pygame.Rect(content.x, y, content.w, h)

    def inspector_direction_rects(self):
        return row(self.inspector_action_band(22), 4, gap=6)

    def inspector_target_rects(self):
        return grid(self.inspector_action_band(48), 2, 2, gap=6)

    def inspector_tower_text_rect(self, tower):
        """Text area of the tower tab, ending above the aim or target buttons."""
        content = self.inspector_content_rect()
        sell, _close = self.inspector_sell_close_rects()
        bottom = sell.y
        if getattr(tower, "fire_type", None) in ("Track", "DirectionalBeam"):
            bottom = self.inspector_action_band(22).y
        elif hasattr(tower, "uses_target_mode") and tower.uses_target_mode():
            bottom = self.inspector_action_band(48).y
        return pygame.Rect(content.x, content.y, content.w, max(0, bottom - 4 - content.y))

    def draft_panel_rect(self):
        w = min(820, max(360, self.WIDTH - 80))
        h = min(490, max(200, self.HEIGHT - 60))
        return pygame.Rect((self.WIDTH - w) // 2, (self.HEIGHT - h) // 2, w, h)

    def draft_card_rect(self, i):
        p = self.draft_panel_rect()
        body = pygame.Rect(p.x + 24, p.y + 112, p.w - 48, max(1, p.h - 136))
        cards = row(body, 3, gap=14)
        if 0 <= i < len(cards):
            return cards[i]
        return pygame.Rect(0, 0, 1, 1)
