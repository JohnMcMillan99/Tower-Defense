"""
Shared UI layout — single source of truth for draw + click hitboxes.

Top row (over grid width): Shop (5/8) | Map tiles (3/8)
Second row: Tower bench full width
"""
import pygame


class UILayout:
    """Compute screen rects from game grid size. Recreate/refresh after expand."""

    TILE = 40
    SHOP_H = 100
    BENCH_H = 80
    PANEL_RIGHT_W = 180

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
    BENCH_ORIGIN_Y_OFFSET = 16  # below SHOP_H, leaves room for the BENCH title

    MAP_BENCH_SLOTS = 4  # shared loot bag (tiles + upgrades)
    MAP_CARD_W = 72
    MAP_CARD_H = 34
    MAP_CARD_GAP = 78
    MAP_PAD_X = 8
    MAP_PAD_Y = 16

    UPGRADE_SLOTS = 0  # upgrades live in loot bag now
    UPGRADE_CARD_W = 50
    UPGRADE_CARD_H = 80
    UPGRADE_CARD_GAP = 55

    REROLL_SIZE = 32
    BTN_W = 100
    BTN_H = 26
    MERGE_PAD = (13, 8)
    GUIDE_W = 164
    GUIDE_H = 176
    GUIDE_NEXT_STAMP = 26
    GUIDE_PIP_STAMP = 14

    def __init__(self, game, viewport=None):
        self.viewport = viewport
        self.refresh(game)

    def refresh(self, game, viewport=None):
        self.game = game
        if viewport is not None:
            self.viewport = viewport
        if self.viewport:
            from config import DISPLAY_CONFIG
            vw, vh = self.viewport
            self.WIDTH = int(vw)
            self.HEIGHT = int(vh)
            self.GRID_W = max(1, self.WIDTH - self.PANEL_RIGHT_W)
            avail_h = max(1, self.HEIGHT - self.SHOP_H - self.BENCH_H)
            tile_w = self.GRID_W // max(1, int(game.width))
            tile_h = avail_h // max(1, int(game.height))
            lo = int(DISPLAY_CONFIG.get("min_tile", 16))
            hi = int(DISPLAY_CONFIG.get("max_tile", 56))
            fitted = min(tile_w, tile_h)
            # Prefer the comfort floor, but keep shrinking so a grown map stays on screen.
            if fitted >= lo:
                self.TILE = max(lo, min(hi, fitted))
            else:
                self.TILE = max(1, fitted)
        else:
            self.TILE = type(self).TILE
            self.GRID_W = game.width * self.TILE
            self.WIDTH = self.GRID_W + self.PANEL_RIGHT_W
            self.HEIGHT = self.SHOP_H + self.BENCH_H + game.height * self.TILE
        self.grid_y = self.SHOP_H + self.BENCH_H

        total = self.TOP_SHOP_RATIO + self.TOP_MAP_RATIO
        self.shop_col_w = (self.GRID_W * self.TOP_SHOP_RATIO) // total
        self.map_col_w = self.GRID_W - self.shop_col_w
        self.map_col_x = self.shop_col_w

        # Loot bag (tiles + upgrades) in top-right HUD column
        self.map_bench_x = self.map_col_x + self.MAP_PAD_X
        self.map_bench_y = self.MAP_PAD_Y
        self.MAP_BENCH_X = self.map_bench_x
        self.loot_slots = len(getattr(game, "loot_bag", None) or [None] * self.MAP_BENCH_SLOTS)
        self.tower_slots = len(getattr(game, "bench", None) or [None] * self.TOWER_BENCH_SLOTS)

        # No separate upgrade strip — reclaim bottom-right for inspector
        self.upgrade_bench_y = self.HEIGHT + 200  # off-screen / unused
        self.upgrade_bench_x = self.GRID_W + 10

    # --- Top row regions ---
    def shop_region(self):
        return pygame.Rect(0, 0, self.shop_col_w, self.SHOP_H)

    def map_column_region(self):
        return pygame.Rect(self.map_col_x, 0, self.map_col_w, self.SHOP_H)

    # --- Shop ---
    def shop_card_rect(self, i):
        x = self.SHOP_PAD_X + i * self.SHOP_CARD_GAP
        y = self.SHOP_PAD_Y
        return pygame.Rect(x, y, self.SHOP_CARD_W, self.SHOP_CARD_H)

    def reroll_rect(self):
        # Sit after the 5th shop card, still inside the shop column
        x = self.SHOP_PAD_X + 5 * self.SHOP_CARD_GAP - 8
        max_x = self.shop_col_w - self.REROLL_SIZE - 8
        x = min(x, max_x)
        return pygame.Rect(x, self.SHOP_PAD_Y + 8, self.REROLL_SIZE, self.REROLL_SIZE)

    # --- Tower bench ---
    def bench_card_rect(self, i):
        x = self.BENCH_ORIGIN_X + i * self.BENCH_CARD_GAP
        y = self.SHOP_H + self.BENCH_ORIGIN_Y_OFFSET
        return pygame.Rect(x, y, self.BENCH_CARD_W, self.BENCH_CARD_H)

    def bench_card_center(self, i):
        r = self.bench_card_rect(i)
        return r.centerx, r.centery

    # --- Loot bag (top-right column; tiles + upgrades) ---
    def loot_card_rect(self, i):
        # 2x2 grid in the map column
        col = i % 2
        row = i // 2
        x = self.map_bench_x + col * self.MAP_CARD_GAP
        y = self.map_bench_y + row * (self.MAP_CARD_H + 6)
        return pygame.Rect(x, y, self.MAP_CARD_W, self.MAP_CARD_H)

    def map_tile_card_rect(self, i):
        """Compat alias — loot bag cards."""
        return self.loot_card_rect(i)

    def map_bench_region(self):
        """Hitbox covering loot cards + rotate controls in the map column."""
        return self.map_column_region()

    def rotate_button_rects(self):
        """Left / right rotate buttons under loot cards."""
        base_y = self.map_bench_y + 2 * (self.MAP_CARD_H + 6) + 2
        base_y = min(base_y, self.SHOP_H - 22)
        rot_x = self.map_bench_x
        left = pygame.Rect(rot_x, base_y, 26, 20)
        right = pygame.Rect(rot_x + 34, base_y, 26, 20)
        return left, right

    def merge_action_rect(self, idx1, idx2, label, font):
        """Shared Merge / egrem confirm hitbox (draw + click)."""
        cx1, cy = self.bench_card_center(min(idx1, idx2))
        cx2, _ = self.bench_card_center(max(idx1, idx2))
        mid_x = (cx1 + cx2) // 2
        surf = font.render(str(label), True, (0, 0, 0))
        rect = surf.get_rect(center=(mid_x, cy))
        pad_x, pad_y = self.MERGE_PAD
        rect.inflate_ip(pad_x, pad_y)
        # Cost is drawn under the label — keep it inside the hitbox
        rect.height = max(rect.height, (cy + 34) - rect.top)
        return rect

    # --- Upgrade bench (deprecated — empty region so clicks fall through) ---
    def upgrade_card_rect(self, i):
        return pygame.Rect(-100, -100, 1, 1)

    def upgrade_bench_region(self):
        return pygame.Rect(-100, -100, 1, 1)

    # --- Right panel controls ---
    def stats_toggle_rect(self):
        return pygame.Rect(self.GRID_W + 116, 16, 58, 20)

    def hud_toggle_rects(self):
        """HP / name chips under Stats (right edge of the rail)."""
        return {
            "bars": pygame.Rect(self.GRID_W + 116, 38, 58, 20),
            "names": pygame.Rect(self.GRID_W + 116, 60, 58, 20),
            "pops": pygame.Rect(self.GRID_W + 116, 82, 58, 20),
        }

    def panel_control_rects(self, show_spl=False):
        """Play / Next Wave / Auto — must match _draw_right_panel stacking."""
        px = self.GRID_W + 14
        py = 18
        py += 24  # Gold
        py += 24  # Lives
        py += 24  # Wave
        if show_spl:
            py += 24  # SPL
            py += 12 + 4 + 20  # XP bar + text
        py += 8
        play = pygame.Rect(px, py, self.BTN_W, self.BTN_H)
        py += 32
        next_wave = pygame.Rect(px, py, self.BTN_W, self.BTN_H)
        py += 32
        auto = pygame.Rect(px, py, self.BTN_W, self.BTN_H)
        return play, next_wave, auto

    def show_spl(self, game=None):
        g = game or self.game
        return (not getattr(g, "minimal_mode", True)) and hasattr(g, "shop_power_level")

    def round_guide_rect(self, show_spl=None):
        """Scout Round Guide strip below Play/Next/Auto."""
        if show_spl is None:
            show_spl = self.show_spl()
        _, _, auto = self.panel_control_rects(show_spl=show_spl)
        top = auto.bottom + 10
        return pygame.Rect(self.GRID_W + 8, top, self.GUIDE_W, self.GUIDE_H)

    def guide_stamp_rects(self, guide, y, count, size, x0=None):
        """Virus stamp row inside the Round Guide. Clips to the rail."""
        if x0 is None:
            x0 = guide.x + 6
        gap = 2
        out = []
        for i in range(max(0, int(count))):
            r = pygame.Rect(x0 + i * (size + gap), y, size, size)
            if r.right > guide.right - 4:
                break
            out.append(r)
        return out

    # --- Inspector (single panel for tower / enemy / stats) ---
    def inspector_rect(self):
        bottom_margin = 16  # upgrade strip removed
        guide = self.round_guide_rect()
        top = guide.bottom + 6
        return pygame.Rect(
            self.GRID_W + 8,
            top,
            164,
            max(80, self.HEIGHT - top - bottom_margin),
        )

    def inspector_tab_rects(self):
        """Tower / Enemy / Stats tab hitboxes along the top of the inspector."""
        outer = self.inspector_rect()
        tab_w = outer.w // 3
        names = ("tower", "enemy", "stats")
        tabs = {}
        for i, name in enumerate(names):
            x = outer.x + i * tab_w
            w = outer.right - x if i == len(names) - 1 else tab_w
            tabs[name] = pygame.Rect(x, outer.y, w, 22)
        return tabs

    def inspector_content_rect(self):
        outer = self.inspector_rect()
        return pygame.Rect(outer.x + 4, outer.y + 26, outer.w - 8, outer.h - 56)

    def inspector_close_rect(self):
        outer = self.inspector_rect()
        return pygame.Rect(outer.x + 24, outer.bottom - 28, outer.w - 48, 24)

    def inspector_sell_close_rects(self):
        """Sell / Close for tower tab (bottom of content area)."""
        content = self.inspector_content_rect()
        y = content.bottom - 28
        sell = pygame.Rect(content.x, y, 72, 24)
        close = pygame.Rect(content.right - 72, y, 72, 24)
        return sell, close

    def inspector_direction_rects(self):
        """N/E/S/W aim buttons for line towers in tower inspector."""
        content = self.inspector_content_rect()
        y = content.y + 118
        rects = []
        for d in range(4):
            rects.append(pygame.Rect(content.x + d * 38, y, 32, 20))
        return rects
