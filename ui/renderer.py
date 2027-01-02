import math
import os
import pygame
import json
from datetime import datetime
from models.tower import Tower
from data.upgrades import UPGRADE_DEFS
from ui import board_art, chrome, hull_art, hybrid_view, kit, menus, enemy_art, enemy_view, reward_card, shot_fx, sidebar
from ui.swarm_fx import SwarmFXManager
from ui.tower_art import HIGHLIGHT, border_color, draw_tower_art, hybrid_parents
from ui.layout import UILayout
from ui.chrome import BORDER, RADIUS, draw_box, draw_card
from ui.shop_card import bench_art_rect, draw_bench_card, draw_bench_hint, draw_shop_card
from ui.flex import TEXT_PAD, header_and_body
from ui.text import blit_in, blit_wrapped, ellipsize, wrap_lines
from ui.damage_panel import HEADER_H as DAMAGE_HEADER_H, ROW_H as DAMAGE_ROW_H, compact, damage_snapshot, shown_rows
from ui.tooltips import damage_row_tooltip_lines, INSPECTOR_UPGRADE_HINT, applied_upgrade_tooltip_lines, inspector_job, listed_range, loot_tooltip_lines, tower_tooltip_lines
from core.milestone_draft import draft_is_open
from core import tower_paths
from ui import path_view
from config import GAME_TITLE, log_debug, HUD_CONFIG


class Renderer:
    RETUNE_CUE_FRAMES = 60

    def __init__(self, game):
        log_debug("Renderer.__init__ start", location="renderer.py")
        self.game = game
        viewport, flags = self._resolve_display(game)
        self.layout = UILayout(game, viewport=viewport)
        self._display_flags = flags

        # Layout constants (mirrored from UILayout for existing call sites)
        self.TILE = self.layout.TILE
        self.SHOP_H = self.layout.SHOP_H
        self.BENCH_H = self.layout.BENCH_H
        self.GRID_W = self.layout.GRID_W
        self.PANEL_RIGHT_W = self.layout.PANEL_RIGHT_W
        self.WIDTH = self.layout.WIDTH
        self.HEIGHT = self.layout.HEIGHT
        self.grid_y = self.layout.grid_y
        self.map_bench_x = self.layout.map_bench_x
        self.map_bench_y = self.layout.map_bench_y

        # Camera system
        self.camera_x = 0
        self.camera_y = 0
        self.zoom_level = 1.0
        self.dragging = False
        self.last_mouse_x = 0
        self.last_mouse_y = 0

        # Colors
        self.BLACK = chrome.VOID
        self.GRID = (35, 35, 45)
        self.PATH = (180, 100, 60)
        self.ENEMY = (220, 60, 60)
        self.HP_BG = (50, 50, 50)
        self.HP_FILL = (60, 220, 80)
        self.SHOP_BG = chrome.HULL
        self.BENCH_BG = chrome.HULL
        self.PANEL_BG = chrome.HULL
        self.PANEL_BTN = chrome.PLATE
        self.PANEL_BTN_SEL = chrome.SIGNAL_FILL
        self.CARD_BG = chrome.PLATE
        self.CARD_SEL = chrome.SIGNAL
        self.CARD_EMP = (5, 8, 6)
        self.TEXT = (236, 240, 237)

        # Fonts (use bundled TTF in web - Font(None) can fail in wasm)
        log_debug("Font initialization start", {"web_mode": getattr(game, "web_mode", False)}, location="renderer.py")
        if getattr(game, "web_mode", False):
            log_debug("Web mode font loading", location="renderer.py")
            font_path = None
            for candidate in [
                os.path.join(os.path.dirname(__file__), "..", "freesansbold.ttf"),
                os.path.join(os.path.dirname(__file__), "..", "assets", "freesansbold.ttf"),
                "freesansbold.ttf",
                "assets/freesansbold.ttf",
            ]:
                if os.path.exists(candidate):
                    font_path = candidate
                    break
            try:
                if font_path:
                    log_debug("Loading fonts from file", {"font_path": font_path}, location="renderer.py")
                    self.font = pygame.font.Font(font_path, 16)
                    self.font_s = pygame.font.Font(font_path, 13)
                    self.font_s.set_bold(True)
                    self.font_title = pygame.font.Font(font_path, 12)
                    self.font_title.set_bold(True)
                    self.font_merge = pygame.font.Font(font_path, 20)
                    self.font_over = pygame.font.Font(font_path, 48)
                    log_debug("File fonts loaded successfully", location="renderer.py")
                else:
                    raise FileNotFoundError("freesansbold.ttf")
            except Exception as e:
                log_debug("File font loading failed, using default fonts", {"error": str(e)}, location="renderer.py")
                self.font = pygame.font.Font(None, 16)
                self.font_s = pygame.font.Font(None, 13)
                self.font_s.set_bold(True)
                self.font_title = pygame.font.Font(None, 12)
                self.font_title.set_bold(True)
                self.font_merge = pygame.font.Font(None, 20)
                self.font_over = pygame.font.Font(None, 48)
        else:
            log_debug("System font loading", location="renderer.py")
            try:
                self.font = pygame.font.SysFont("consolas", 16)
                self.font_s = pygame.font.SysFont("consolas", 13, bold=True)
                self.font_title = pygame.font.SysFont("consolas", 12, bold=True)
                self.font_merge = pygame.font.SysFont("consolas", 20)
                self.font_over = pygame.font.SysFont("consolas", 48, bold=True)
                log_debug("System fonts loaded successfully", location="renderer.py")
            except Exception as e:
                log_debug("System font loading failed", {"error": str(e)}, location="renderer.py")

        log_debug("Renderer initialization complete", location="renderer.py")

        self.swarm_fx = SwarmFXManager()
        self._fx_frame = None
        self._fps_clock = pygame.time.Clock()
        self._show_fps = getattr(game, 'show_fps', False)

        # Tower colors
        self.enemy_accents = {name: enemy_art.accent(name) for name in enemy_art.PALETTE}

        self.tower_colors = {
            "Neural Processor": (70, 130, 255),
            "Plasma Capacitor": (255, 90, 190),
            "Thermal Regulator": (255, 145, 30),
            "Signal Router": (200, 100, 255),
            "Quantum Field Gen": (255, 200, 50),
            "Interlink Scanner": (240, 45, 50),
            "Nanite Swarm": (40, 40, 45),
            "Thermal Plasma Core": (255, 125, 90),
            "Cortex Assimilator": (165, 110, 225),
            "Thermal Router": (230, 140, 200),
            "Quantum Burst Engine": (255, 170, 150),
            "Neural Field Generator": (100, 180, 200),
        }

        # Layout positions (owned by UILayout)
        self.grid_y = self.layout.grid_y
        self.map_bench_x = self.layout.map_bench_x
        self.map_bench_y = self.layout.map_bench_y

        log_debug("Initializing pygame display", {"width": self.WIDTH, "height": self.HEIGHT}, location="renderer.py")

        # Initialize screen
        log_debug("Creating pygame display", {"width": self.WIDTH, "height": self.HEIGHT}, location="renderer.py")
        try:
            self.screen = pygame.display.set_mode((self.WIDTH, self.HEIGHT), getattr(self, "_display_flags", 0))
            pygame.display.set_caption(GAME_TITLE)
            log_debug("Display created successfully", {"surface_size": self.screen.get_size()}, location="renderer.py")
        except Exception as e:
            log_debug("Display creation failed", {"error": str(e)}, location="renderer.py")
            self.screen = pygame.display.set_mode((self.WIDTH, self.HEIGHT))

        if self.screen is not None:
            self.layout.refresh(self.game, viewport=self.screen.get_size())
            self._sync_layout()

        # Initialize fonts
        log_debug("Initializing fonts", location="renderer.py")
        if getattr(game, "web_mode", False):
            log_debug("Web mode detected, loading fonts", location="renderer.py")
            # ... existing font loading code ...
        else:
            log_debug("Native mode, loading system fonts", location="renderer.py")
            try:
                self.font = pygame.font.SysFont("consolas", 16)
                self.font_s = pygame.font.SysFont("consolas", 13, bold=True)
                self.font_title = pygame.font.SysFont("consolas", 12, bold=True)
                self.font_merge = pygame.font.SysFont("consolas", 20)
                self.font_over = pygame.font.SysFont("consolas", 48, bold=True)
                log_debug("System fonts loaded successfully", location="renderer.py")
            except Exception as e:
                log_debug("System font loading failed", {"error": str(e)}, location="renderer.py")

        log_debug("Renderer initialization complete", location="renderer.py")

    def _draw_egrem_swirls(self, x, y, width, height):
        """Draw chaotic swirl effects for Egrem towers."""
        import math
        random = self._fx_random(x, y)

        # Create a surface for the swirl overlay
        swirl_surface = pygame.Surface((width, height), pygame.SRCALPHA)

        center_x, center_y = width // 2, height // 2
        num_swirls = 3

        for i in range(num_swirls):
            # Random swirl parameters
            radius = random.randint(10, 25)
            angle_offset = random.random() * 2 * math.pi
            swirl_color = (random.randint(60, 100), random.randint(200, 255), random.randint(60, 100), 100)

            # Draw swirl as connected arcs
            points = []
            for angle in range(0, 360, 15):
                rad_angle = math.radians(angle) + angle_offset
                px = center_x + int(radius * math.cos(rad_angle) * (0.5 + 0.5 * math.sin(rad_angle * 2)))
                py = center_y + int(radius * math.sin(rad_angle) * (0.5 + 0.5 * math.sin(rad_angle * 2)))
                points.append((px, py))

            if len(points) > 2:
                pygame.draw.lines(swirl_surface, swirl_color, False, points, 2)

        self.screen.blit(swirl_surface, (x, y))

    def _render_text(self, font, text, color, bgcolor=None):
        """Render text with web compatibility - convert surface for proper blitting."""
        try:
            surf = font.render(text, True, color, bgcolor) if bgcolor else font.render(text, True, color)
            if surf.get_width() > 0 and surf.get_height() > 0:
                return surf.convert_alpha() if getattr(self.game, "web_mode", False) else surf
        except Exception:
            pass
        return None

    @staticmethod
    def _resolve_display(game):
        """Pick a locked viewport from the saved display mode. Web stays windowed."""
        from core.display import resolve_mode

        return resolve_mode(web_mode=bool(getattr(game, "web_mode", False)))

    def _sync_layout(self):
        self.TILE = self.layout.TILE
        self.SHOP_H = self.layout.SHOP_H
        self.BENCH_H = self.layout.BENCH_H
        self.GRID_W = self.layout.GRID_W
        self.PANEL_RIGHT_W = self.layout.PANEL_RIGHT_W
        self.WIDTH = self.layout.WIDTH
        self.HEIGHT = self.layout.HEIGHT
        self.grid_y = self.layout.grid_y
        self.map_bench_x = self.layout.map_bench_x
        self.map_bench_y = self.layout.map_bench_y
        self.camera_x = 0
        self.camera_y = 0
        self.zoom_level = 1.0

    def world_to_screen(self, wx, wy):
        """Convert world coordinates to screen coordinates. View is locked."""
        sx = self.layout.board_x + wx * self.TILE
        sy = self.layout.board_y + wy * self.TILE
        return sx, sy

    def screen_to_world(self, sx, sy):
        """Convert screen coordinates to world coordinates. View is locked."""
        wx = (sx - self.layout.board_x) / float(self.TILE)
        wy = (sy - self.layout.board_y) / float(self.TILE)
        return wx, wy

    def update_dimensions(self):
        """Refit TILE to the same window when the grid expands. Do not pan/zoom."""
        viewport = None
        if self.screen is not None:
            viewport = self.screen.get_size()
        self.layout.refresh(self.game, viewport=viewport)
        self._sync_layout()

    def draw(self, frame):
        """Main drawing function."""
        if frame <= 3:
            log_debug(f"Draw method called for frame {frame}", location="renderer.py:draw")
        try:
            self.screen.fill(self.BLACK)
            self.screen.blit(hull_art.board_well((self.WIDTH, self.HEIGHT)), (0, 0))
            if frame <= 3:
                log_debug("Screen filled with black", location="renderer.py:draw")
        except Exception as e:
            log_debug("Screen fill failed", {"error": str(e)}, location="renderer.py:draw")

        self._advance_fx(frame)
        self._draw_shop()
        self._draw_bench(frame)
        self._draw_loot_bag()
        self._draw_rotate_button()
        self._draw_merge_preview(frame)
        self._draw_right_panel()
        self._draw_inspector()
        self._draw_grid()
        self._draw_aim_marks()
        self._draw_inspect_overlay()
        self._draw_range_preview()
        self._draw_tile_preview()
        self._draw_attack_beams(frame)
        self._draw_towers()
        self._draw_placement_ghost()
        self._draw_enemies()
        self._draw_plasma_orbs(frame)
        self._draw_sniper_marks(frame)
        self._flush_combat_pops()
        self._draw_latch_effects()
        self._draw_latch_status()
        self._draw_stats_highlight()
        path_view.draw_board_labels(self)
        self._draw_hybrid_ghost()
        hybrid_view.draw_merge(self)
        self._draw_stats_dock()
        path_view.draw_tracker(self)
        self._draw_wave_bonus(frame)
        self._draw_milestone_draft()
        path_view.draw_menu(self)
        self._draw_game_over()
        self._draw_version_info()
        self._draw_fps()
        self._draw_hover_tooltip()

    def _hover_tooltip_lines(self):
        mx, my = pygame.mouse.get_pos()
        L = self.layout
        if tower_paths.is_open(self.game):
            return []
        traits = path_view.tracker_tooltip(self, (mx, my))
        if traits:
            return traits
        for i in range(5):
            card = self.game.shop[i] if i < len(self.game.shop) else None
            if card and L.shop_card_rect(i).collidepoint(mx, my):
                return tower_tooltip_lines(card["type"], cost=card.get("cost"))
        _title, sell_r, auto_r = L.bench_controls()
        if sell_r.collidepoint(mx, my):
            eco = self.game.economy
            if eco.bench_sell_armed():
                return ["Sell bench tower", "Click again to sell.", "Right-click to cancel"]
            if eco.bench_sell_target() is None:
                return ["Sell bench tower", "Select one bench tower to sell it."]
            return ["Sell bench tower", "Click, then click again to confirm."]
        if auto_r.collidepoint(mx, my):
            return ["Auto-merge", "Merges two matching pure towers of the same tier without asking, and pays the merge cost.",
                    "Hybrids and egrems still ask. T4 merges stop for a path choice."]
        for i, tower in enumerate(self.game.bench):
            if tower and L.bench_card_rect(i).collidepoint(mx, my):
                lines = tower_tooltip_lines(tower.base_type, tower=tower)
                picked = self.game.economy.bench_sell_target()
                if picked is not None and i != picked and lines:
                    first = self.game.bench[picked]
                    if Tower.can_merge(first, tower):
                        instant = (getattr(self.game, "auto_merge", False) and first.base_type == tower.base_type
                                   and tower.get_merge_type() != "hybrid")
                        lines[-1] = f"Click to {'merge' if instant else 'preview merge'} (${tower.get_merge_tier() * 20})"
                return lines
        if draft_is_open(self.game):
            offers = list((self.game.milestone_draft or {}).get("offers") or [])
            for i, item in enumerate(offers):
                if L.draft_card_rect(i).collidepoint(mx, my):
                    lines = loot_tooltip_lines(item)
                    if lines:
                        lines[-1] = "Click to keep this reward"
                    return lines
            return None
        bag = getattr(self.game, "loot_bag", None) or []
        for i, item in enumerate(bag):
            if item is not None and L.loot_card_rect(i).collidepoint(mx, my):
                return loot_tooltip_lines(item)
        guide = getattr(self, "_guide_rect", None)
        if guide is not None and guide.collidepoint(mx, my) and getattr(self, "_guide_preview", None):
            return sidebar.guide_tooltip(self._guide_preview)
        return self._inspector_tooltip_lines(mx, my)

    def _inspector_tooltip_lines(self, mx, my):
        mode = getattr(self.game, "inspector_mode", None)
        if self.game.tower_stats_open and self._damage_body_rect().collidepoint(mx, my):
            snap = damage_snapshot(self.game)
            for rect, row in self._damage_row_rects(snap):
                if rect.collidepoint(mx, my):
                    return damage_row_tooltip_lines(row, snap["live"])
            return None
        tower = getattr(self.game, "inspector_tower", None)
        if mode == "tower" and tower is not None:
            area = self.layout.inspector_tower_text_rect(tower)
            if not area.collidepoint(mx, my):
                return None
            for rect, _text, _color, uid in self._tower_inspector_rows(tower):
                if uid and rect.collidepoint(mx, my):
                    return applied_upgrade_tooltip_lines(uid)
        return None

    def _draw_hover_tooltip(self):
        lines = self._hover_tooltip_lines()
        if not lines:
            return
        mx, my = pygame.mouse.get_pos()
        pad = 8
        line_h = self.font_s.get_height() + 3
        wrapped = []
        max_w = 260
        for i, line in enumerate(lines):
            wrapped.extend(wrap_lines(self.font_s, line, max_w, max_lines=3 if i else 2))
        width = pad * 2
        for line in wrapped:
            width = max(width, self.font_s.size(line)[0] + pad * 2)
        height = pad * 2 + line_h * len(wrapped)
        x = min(mx + 16, self.WIDTH - width - 6)
        y = min(my + 16, self.HEIGHT - height - 6)
        x = max(6, x)
        y = max(6, y)
        if mx >= self.layout.GRID_W:
            # Sit beside the inspector so the hovered row stays readable.
            x = max(6, self.layout.inspector_rect().x - width - 8)
            y = max(6, min(my - height // 2, self.HEIGHT - height - 6))
        elif self.layout.stats_dock_rect().collidepoint(mx, my):
            x = self.layout.dock_w + 6
            y = max(6, min(my - height // 2, self.HEIGHT - height - 6))
        box = pygame.Rect(x, y, width, height)
        draw_box(self.screen, box, chrome.HULL, border=chrome.SIGNAL, width=BORDER, radius=RADIUS)
        ty = box.y + pad
        for i, line in enumerate(wrapped):
            color = self.TEXT if i == 0 else (196, 206, 199)
            self.screen.blit(self.font_s.render(line, True, color), (box.x + pad, ty))
            ty += line_h

    def _draw_version_info(self):
        """Draw version/timestamp info in top right corner."""
        # Get current timestamp
        now = datetime.now()
        version_text = now.strftime("v%Y-%m-%d %H:%M")

        # Render text
        text_surface = kit.render(kit.font(12), version_text, (150, 164, 155))
        text_rect = text_surface.get_rect()

        # Position in top right corner
        text_rect.bottomright = (self.WIDTH - 10, self.HEIGHT - 5)

        # Draw text
        self.screen.fill(chrome.VOID, text_rect.inflate(8, 2))
        self.screen.blit(text_surface, text_rect)

    def _draw_fps(self):
        """Draw FPS counter when DEBUG or show_fps is enabled."""
        from config import DEBUG
        if not (DEBUG or self._show_fps):
            return
        fps = self._fps_clock.get_fps()
        self._fps_clock.tick()
        fps_text = f"FPS: {fps:.0f}"
        text_surface = self.font_s.render(fps_text, True, (0, 255, 0))
        self.screen.blit(text_surface, (5, self.HEIGHT - 18))

    def _advance_fx(self, frame):
        """Move effects by the sim frames elapsed since the last draw."""
        frame = int(frame or 0)
        if self._fx_frame is not None and frame > self._fx_frame:
            self.swarm_fx.update(float(frame - self._fx_frame))
        self._fx_frame = frame
        self.swarm_fx.frame = frame

    def _fx_random(self, x, y):
        """Jitter that changes once per sim frame."""
        import random
        return random.Random(f"{self._fx_frame}:{x}:{y}")

    def _draw_latch_effects(self):
        """Draw assimilator latch effects."""

        # Draw latch effects for latched assimilators
        for enemy in self.game.enemies:
            if hasattr(enemy, 'is_latched') and enemy.is_latched:
                # Get assimilator position (use current position or stored latch position)
                assim_pos = enemy.get_position()
                if assim_pos:
                    target_pos = getattr(enemy, 'latch_target', None)
                    if target_pos:
                        stack_count = getattr(enemy, 'stack_count', 1)
                        self.swarm_fx.draw_latch(
                            self.screen,
                            assim_pos,
                            target_pos,
                            stack_count,
                            self._tile_center
                        )

        # Draw all swarm effects
        self.swarm_fx.draw(self.screen)

    def _draw_latch_status(self):
        """Show soak progress, stack count, and suppression on the board."""
        from core.latch_view import assimilator_latch_state, tower_latch_state

        z = self.zoom_level
        tile = max(1, int(self.TILE * z))
        for tower in self.game.towers:
            state = tower_latch_state(self.game, tower)
            if not state["soaking"]:
                continue
            tx, ty = self.world_to_screen(tower.x, tower.y)
            cell = pygame.Rect(int(tx), int(ty), tile, tile)
            veil = pygame.Surface((cell.w, cell.h), pygame.SRCALPHA)
            veil.fill((12, 14, 22, 170))
            self.screen.blit(veil, cell.topleft)
            pygame.draw.rect(self.screen, (170, 180, 210), cell.inflate(-2, -2), max(2, int(3 * z)))
            pygame.draw.line(
                self.screen,
                (170, 180, 210),
                (cell.x + 4, cell.centery),
                (cell.right - 4, cell.centery),
                max(2, int(3 * z)),
            )
            pygame.draw.rect(self.screen, (210, 80, 255), cell.inflate(-2, -2), max(2, int(3 * z)))
            if getattr(self.game, "peel_mark", False):
                pulse = 2 + int(2 * abs(((self.game.current_frame // 8) % 6) - 3))
                pygame.draw.rect(self.screen, (255, 220, 90), cell.inflate(pulse, pulse), max(2, int(2 * z)))
            bar_h = max(5, int(6 * z))
            bar = pygame.Rect(cell.x + 3, cell.bottom - bar_h - 2, max(8, cell.w - 6), bar_h)
            pygame.draw.rect(self.screen, (20, 12, 28), bar)
            fill_w = max(0, int(bar.w * state["progress"]))
            if fill_w:
                pygame.draw.rect(self.screen, (230, 90, 255), (bar.x, bar.y, fill_w, bar.h))
            if state["stack"] > 1:
                badge = f"x{int(state['stack'])}"
                badge_w = max(14, self.font_s.size(badge)[0] + 4)
                badge_rect = pygame.Rect(cell.right - badge_w, cell.y, badge_w, 14)
                draw_box(self.screen, badge_rect, (28, 16, 36), border=(230, 90, 255), width=1, radius=3)
                blit_in(self.screen, self.font_s, badge, badge_rect, (240, 210, 255), align="center", pad=1)

        for enemy in self.game.enemies:
            state = assimilator_latch_state(enemy, self.game)
            if not state["latched"]:
                continue
            pos = enemy.get_position()
            if not pos:
                continue
            cx, cy = self._tile_center(*pos)
            bar_w = max(16, int(40 * z))
            bar_h = max(3, int(5 * z))
            bar = pygame.Rect(int(cx - bar_w / 2), int(cy + max(16, enemy_view.enemy_size(self.TILE, "Assimilator") // 2)), bar_w, bar_h)
            pygame.draw.rect(self.screen, (20, 12, 28), bar.inflate(2, 2))
            fill_w = max(0, int(bar.w * state["progress"]))
            if fill_w:
                pygame.draw.rect(self.screen, (230, 90, 255), (bar.x, bar.y, fill_w, bar.h))

    def _hud_panel(self, rect, bg, title=None, accent=None, title_rect=None):
        frame = pygame.Rect(rect).inflate(-chrome.PANEL_GAP, -chrome.PANEL_GAP)
        header, _body = header_and_body(rect)
        chrome.draw_panel(self.screen, frame, bg, band=header.bottom - frame.y + 1 if title else 0)
        if not title:
            return
        label = pygame.Rect(title_rect) if title_rect is not None else header
        color = accent or chrome.SIGNAL
        f = kit.font(13, True)
        width = sum(kit.render(f, ch, self.TEXT).get_width() + 1 for ch in title)
        self.screen.fill(chrome.VOID, (label.x + 3, label.centery - 9, width + 20, 18))
        self.screen.fill(color, (label.x + 6, label.centery - 6, 4, 12))
        t = menus.spaced(self.screen, title, (label.x + 18, label.centery), 13, self.TEXT, 1, "midleft")
        chrome.draw_conduit(self.screen, t.right + 12, label.centery, label.right - t.right - 18, color)

    def _hud_card(self, rect, fill, selected=False, empty=False, accent=None):
        draw_card(self.screen, rect, fill, selected=selected, empty=empty, accent=accent)

    def _hud_chip(self, rect, label, on=False):
        sidebar.toggle(self.screen, rect, label, on)

    def _hud_button(self, rect, fill, label, border=None):
        if fill == self.PANEL_BTN_SEL and border is None:
            draw_box(self.screen, rect, fill, border=chrome.SIGNAL, width=BORDER, radius=5)
        elif fill == self.PANEL_BTN and border is None:
            draw_box(self.screen, rect, fill, border=chrome.STEEL, width=1, radius=5)
        else:
            draw_box(self.screen, rect, fill, border=border or chrome.mix(fill, (255, 255, 255), 0.4), width=BORDER, radius=5)
        blit_in(self.screen, self.font_s, label, rect, self.TEXT, align="center", valign="middle", pad=4)

    def _draw_shop(self):
        """Draw the towers-only shop section (left 5/8 of top HUD)."""
        L = self.layout
        shop = L.shop_region()
        self._hud_panel(shop, self.SHOP_BG, "SHOP")

        locked = list(getattr(self.game, "shop_locked", None) or [])
        for i in range(5):
            r = L.shop_card_rect(i)
            card = self.game.shop[i]
            if card is None:
                self._hud_card(r, self.CARD_EMP, empty=True)
                continue
            draw_shop_card(
                self.screen,
                r,
                card["type"],
                card["cost"],
                self.tower_colors.get(card["type"]),
                affordable=self.game.gold >= card["cost"],
                locked=i < len(locked) and bool(locked[i]),
            )

        sidebar.draw_reroll(self, L.reroll_rect(), getattr(self.game, "reroll_cost", 3))

    @staticmethod
    def _card_stat(t):
        if t.fire_type == "Scan":
            from core.scanner import tower_profile
            return f"+{tower_profile(t)['pct']}%"
        if tower_paths.of(t) and t.dmg >= 1000:
            return f"D:{t.dmg / 1000:.1f}k".replace(".0k", "k") if t.dmg < 100000 else f"D:{t.dmg // 1000}k"
        return f"D:{t.dmg}"

    def _draw_bench_controls(self):
        _title, sell_r, auto_r = self.layout.bench_controls()
        eco = self.game.economy
        idx = eco.bench_sell_target()
        if idx is None:
            draw_box(self.screen, sell_r, self.CARD_EMP, border=chrome.STEEL_LO, width=1, radius=5)
            blit_in(self.screen, self.font_s, "Sell", sell_r, (112, 124, 116), align="center", pad=TEXT_PAD)
        else:
            value = eco.bench_sell_value(self.game.bench[idx])
            if eco.bench_sell_armed():
                self._hud_button(sell_r, (190, 50, 50), f"Confirm ${value}", border=(255, 170, 170))
            else:
                self._hud_button(sell_r, (120, 80, 80), f"Sell ${value}")
        on = bool(getattr(self.game, "auto_merge", False))
        self._hud_chip(auto_r, f"Auto-merge {'ON' if on else 'OFF'}", on=on)

    def _draw_bench(self, frame):
        """Draw the tower bench (full width under shop + map tiles)."""
        L = self.layout
        bench = pygame.Rect(0, self.SHOP_H, self.GRID_W, self.BENCH_H)
        self._hud_panel(bench, self.BENCH_BG, "BENCH", title_rect=L.bench_controls()[0])
        self._draw_bench_controls()

        eco = self.game.economy
        picked = eco.bench_sell_target()
        effects = not getattr(self.game, 'minimal_mode', True)
        for i, t in enumerate(self.game.bench):
            r = L.bench_card_rect(i)
            if t is None:
                self._hud_card(r, self.CARD_EMP, empty=True)
                continue
            kind = t.get_merge_type()
            tier = t.get_merge_tier()
            selected = i in (self.game.merge_tower_1, self.game.merge_tower_2)
            color = self.tower_colors.get(t.base_type)
            color2 = None
            glyph = t.base_type
            frame_color = None if kind == "base" else border_color(t)
            if kind == "egrem":
                color, name, stat, tag = frame_color, "Egrem", "", ""
            else:
                name = t.get_display_name() if hasattr(t, 'get_display_name') else t.base_type
                name = path_view.bench_name(t, name)
                stat = self._card_stat(t)
                tag = {"pure": "P", "hybrid": "H"}.get(kind, "")
                parents = hybrid_parents(t)
                if parents:
                    color, color2 = (self.tower_colors.get(p, (150, 150, 150)) for p in parents)
                    glyph = parents
            draw_bench_card(self.screen, r, glyph, name, f"T{tier}{tag}", stat, kind, color, color2,
                            frame_color, selected=selected, glow=tier if effects else 0)
            if kind == "egrem":
                art = bench_art_rect(r).inflate(-8, -6)
                self._draw_egrem_swirls(art.x, art.y, art.w, art.h)
            if picked is not None and i != picked and Tower.can_merge(self.game.bench[picked], t):
                cost = tier * 20
                draw_bench_hint(self.screen, r, f"Merge ${cost}", self.game.gold >= cost)

        # Flash overlay for egrem
        if self.game.egrem_flash_bench_idx is not None and frame < self.game.egrem_flash_until:
            flash_alpha = 80 + 60 * (1 - (self.game.egrem_flash_until - frame) / 120)
            i = self.game.egrem_flash_bench_idx
            r = L.bench_card_rect(i)
            s = pygame.Surface((r.w, r.h))
            s.set_alpha(min(140, int(flash_alpha)))
            s.fill((255, 80, 80))
            self.screen.blit(s, (r.x, r.y))

    def _draw_loot_bag(self):
        """Draw shared loot bag (path tiles + upgrades) in the top-right HUD column."""
        L = self.layout
        col = L.map_column_region()
        bag = getattr(self.game, "loot_bag", None) or []
        filled = sum(1 for s in bag if s is not None)
        misses = int(getattr(self.game, "loot_misses", 0) or 0)
        title = f"LOOT  {filled}/{len(bag)}"
        if filled >= len(bag) and bag:
            title = f"LOOT FULL {filled}/{len(bag)}"
        if misses:
            title += f" ·-{misses}"
        accent = (200, 90, 90) if (filled >= len(bag) and bag) else chrome.SIGNAL
        selected_tile = self.game.selected_map_tile is not None
        title_rect = L.loot_title_rect() if selected_tile else L.loot_header_rect()
        if selected_tile:
            title_rect = pygame.Rect(title_rect)
            title_rect.w = max(48, title_rect.w - 70)
        self._hud_panel(col, chrome.HULL, title, accent=accent, title_rect=title_rect)

        selected = getattr(self.game, "selected_loot", None)

        for i, item in enumerate(bag):
            r = L.loot_card_rect(i)
            if item is None:
                self._hud_card(r, self.CARD_SEL if i == selected else self.CARD_EMP, selected=i == selected, empty=True)
                continue
            reward_card.draw_loot_card(self, r, item, selected=i == selected)

        last = getattr(self.game, "last_loot_miss", None)
        if last and misses:
            kind = last.get("kind", "loot")
            src = last.get("source", "")
            wave = last.get("wave")
            miss_line = f"Lost {kind}"
            if src in ("mini_boss", "boss"):
                miss_line = f"W{wave} lost {kind}" if wave else f"Lost {kind}"
            last_card = L.loot_card_rect(len(bag) - 1) if bag else col
            fy = min(last_card.bottom + 4, col.bottom - 14)
            blit_in(
                self.screen,
                self.font_s,
                miss_line,
                pygame.Rect(col.x, fy, col.w, 14),
                (220, 140, 120),
                pad=4,
            )

    def _draw_map_tile_bench(self):
        self._draw_loot_bag()

    def _draw_upgrade_bench(self):
        return

    def _draw_rotate_button(self):
        """Draw the rotate button for selected map tiles."""
        if self.game.selected_map_tile is None:
            return
        left, right = self.layout.rotate_button_rects()

        self._hud_button(left, self.PANEL_BTN, "<")
        self._hud_button(right, self.PANEL_BTN, ">")

        header = self.layout.loot_header_rect()
        label = pygame.Rect(header.x, header.y, max(8, left.x - header.x - 6), header.h)
        blit_in(
            self.screen,
            self.font_s,
            f"{self.game.selected_tile_rotation * 90}\u00b0 A/D",
            label,
            self.TEXT,
            align="right",
            pad=TEXT_PAD,
        )

    def _draw_merge_preview(self, frame=0):
        """Draw merge/egrem/incompatible preview lines and labels."""
        preview_sources = [
            self.game.economy.get_merge_preview_info(),
            self.game.economy.get_egrem_preview_info(),
            self.game.economy.get_incompatible_preview_info(frame),
        ]
        for preview_info in preview_sources:
            if preview_info is None:
                continue

            idx1, idx2 = preview_info["idx1"], preview_info["idx2"]
            cx1, cy = self.layout.bench_card_center(min(idx1, idx2))
            cx2, _ = self.layout.bench_card_center(max(idx1, idx2))
            cx1, cy, cx2 = int(cx1), int(cy), int(cx2)

            # Zig-zag points
            amp = 20
            dx = cx2 - cx1
            pts = [
                (cx1, cy),
                (cx1 + dx // 4, cy + amp),
                (cx1 + dx // 2, cy - amp),
                (cx1 + (3 * dx) // 4, cy + amp),
                (cx2, cy),
            ]

            # Draw lines
            for i in range(len(pts) - 1):
                pygame.draw.line(self.screen, preview_info["line_color_outer"], pts[i], pts[i + 1], preview_info["line_width_outer"])
                if preview_info.get("is_egrem") and "line_color_inner_1" in preview_info:
                    c = preview_info["line_color_inner_1"] if i % 2 == 0 else preview_info["line_color_inner_2"]
                else:
                    c = preview_info.get("line_color_inner", preview_info["line_color_outer"])
                pygame.draw.line(self.screen, c, pts[i], pts[i + 1], preview_info["line_width_inner"])

            # Draw label
            mid_x, mid_y = (cx1 + cx2) // 2, cy
            label_rect = self.layout.merge_action_rect(idx1, idx2, preview_info["label"], self.font_merge)
            draw_box(
                self.screen,
                label_rect,
                preview_info["label_bg_color"],
                border=preview_info["label_border_color"],
                width=BORDER,
                radius=6,
            )
            label_surf = self.font_merge.render(preview_info["label"], True, (0, 0, 0))

            # Draw label outline
            for ox, oy in [(-1,-1),(-1,1),(1,-1),(1,1),(0,-1),(0,1),(-1,0),(1,0)]:
                self.screen.blit(self.font_merge.render(preview_info["label"], True, (255, 255, 255)),
                               (label_rect.centerx - label_surf.get_width()//2 + ox, label_rect.centery - label_surf.get_height()//2 + oy))
            self.screen.blit(label_surf, (label_rect.centerx - label_surf.get_width()//2, label_rect.centery - label_surf.get_height()//2))

            # Draw cost (merge/egrem only; incompatible has no cost)
            if "cost" in preview_info:
                cost = preview_info["cost"]
                can_pay = self.game.gold >= cost
                cost_col = preview_info.get("cost_color", self.TEXT) if can_pay else (220, 90, 90)
                cost_surf = self.font_s.render(f"${cost}", True, cost_col)
                back = cost_surf.get_rect(topleft=(mid_x - cost_surf.get_width()//2, mid_y + 18)).inflate(10, 0)
                pygame.draw.rect(self.screen, (20, 20, 28), back, border_radius=4)
                self.screen.blit(cost_surf, (mid_x - cost_surf.get_width()//2, mid_y + 18))

    def stats_toggle_rect(self):
        return self.layout.stats_toggle_rect()

    DAMAGE_HEADER_H = DAMAGE_HEADER_H
    DAMAGE_ROW_H = DAMAGE_ROW_H

    def _damage_body_rect(self):
        inner = self.layout.stats_content_rect()
        return pygame.Rect(inner.x, inner.y + self.DAMAGE_HEADER_H, inner.w, max(0, inner.h - self.DAMAGE_HEADER_H))

    def _tower_stats_content_height(self):
        return shown_rows(self.game) * self.DAMAGE_ROW_H

    def tower_stats_max_scroll(self):
        if not self.game.tower_stats_open:
            return 0
        return max(0, self._tower_stats_content_height() - self._damage_body_rect().h)

    def stats_highlight(self):
        """Tower picked in the damage panel, while it is still on the board."""
        t = getattr(self.game, "stats_selected_tower", None)
        if t is None or not self.game.tower_stats_open:
            return None
        return t if any(other is t for other in self.game.towers) else None

    def damage_row_tower_at(self, mx, my):
        if not self.game.tower_stats_open or not self._damage_body_rect().collidepoint(mx, my):
            return None
        for rect, row in self._damage_row_rects(damage_snapshot(self.game)):
            if rect.collidepoint(mx, my):
                return row["tower"]
        return None

    def _damage_row_rects(self, snap):
        body = self._damage_body_rect()
        total = len(snap["rows"]) * self.DAMAGE_ROW_H
        scroll = max(0, min(max(0, total - body.h), int(self.game.tower_stats_scroll or 0)))
        return [
            (pygame.Rect(body.x, body.y - scroll + i * self.DAMAGE_ROW_H, body.w - 8, self.DAMAGE_ROW_H), row)
            for i, row in enumerate(snap["rows"])
        ]

    def _draw_right_panel(self):
        """Draw the right panel with game stats and controls."""
        sidebar.draw_core(self)
        self._guide_rect = None
        if not self.layout.inspector_covers_guide():
            self._draw_round_guide()

    def _draw_round_guide(self):
        """Scout strip: Sort identity, upcoming waves, then adaptation."""
        self._guide_rect = sidebar.draw_guide(self)

    def _blit_wrapped(self, text, font, color, x, y, max_width, line_h=13, max_lines=2):
        for line in wrap_lines(font, text, max_width, max_lines=max_lines):
            self.screen.blit(font.render(line, True, color), (x, y))
            y += line_h
        return y

    def _draw_inspector(self):
        """Single inspector panel: tower | enemy tabs."""
        mode = self.game.inspector_mode
        if mode is None:
            return

        L = self.layout
        outer = L.inspector_rect()
        tabs = L.inspector_tab_rects()
        content = L.inspector_content_rect()
        close_r = L.inspector_close_rect()

        self._hud_panel(outer, chrome.HULL)

        for name, tab in tabs.items():
            active = mode == name
            label = {"tower": "Tower", "enemy": "Enemy"}[name]
            self._hud_button(tab, self.PANEL_BTN_SEL if active else self.PANEL_BTN, label)

        if mode == "tower":
            self._draw_inspector_tower(content)
        elif mode == "enemy":
            self._draw_inspector_enemy(content)

        self._hud_button(close_r, self.PANEL_BTN, "Close")

    def _inspector_line(self, content, y, text, color):
        blit_wrapped(
            self.screen,
            self.font_s,
            text,
            pygame.Rect(content.x, y, content.w, 32),
            color,
            pad=0,
            max_lines=2,
        )
        used = 16 if self.font_s.size(str(text))[0] <= content.w else 32
        return y + used

    def _tower_inspector_entries(self, t):
        """(text, color, upgrade id or None) for the tower tab, top to bottom."""
        dname = t.get_display_name() if hasattr(t, "get_display_name") else t.base_type
        entries = [
            (dname, self.TEXT, None),
            (f"{inspector_job(t)} · D:{t.dmg} R:{listed_range(tower=t)} FR:{t.fire_rate}", (150, 230, 175), None),
        ]
        scan = t.fire_type == "Scan"
        if scan:
            from core.scanner import inspector_lines as scan_lines
            entries[1] = (f"{inspector_job(t)} · R:{listed_range(tower=t)} · no damage", (150, 230, 175), None)
            entries.extend((line, (255, 140, 140), None) for line in scan_lines(t))
        if t.fire_type in ("Beam", "TargetBeam"):
            from core.neural import inspector_lines as ramp_lines
            entries.extend((line, (140, 180, 255), None) for line in ramp_lines(t))
        snipe = t.fire_type == "Overwatch"
        if snipe:
            from core.sniper import inspector_lines as snipe_lines
            entries[1] = (f"{inspector_job(t)} · D:{t.dmg} R:{listed_range(tower=t)}", (150, 230, 175), None)
            entries.extend((line, (255, 215, 110), None) for line in snipe_lines(t))
        from core.hybrids import inspector_lines as hybrid_lines
        entries[2:2] = [(line, hybrid_view.color(exposed), None) for line, exposed in hybrid_lines(t)]
        entries[2:2] = path_view.inspector_entries(t)
        cap_col = (186, 196, 189) if len(t.upgrades) < t.UPGRADE_CAPACITY else (255, 150, 150)
        entries.append((f"Upgrades {len(t.upgrades)}/{t.UPGRADE_CAPACITY}", cap_col, None))
        for uid in t.upgrades:
            name = UPGRADE_DEFS.get(uid, {}).get("name", uid)
            entries.append((f"+ {name}", (110, 235, 150), uid))
        heat_line = f"Heat {t.heat:.1f}/{t.max_heat}"
        if float(getattr(t, "heat", 0) or 0) >= float(getattr(t, "max_heat", 10) or 10):
            heat_line += " · overheat"
        if not (scan or snipe):
            entries.append((heat_line, self.TEXT, None))
        mtype = t.get_merge_type() if hasattr(t, "get_merge_type") else "base"
        if mtype == "pure":
            latch_txt, latch_col = "Pure · latch immune", (200, 220, 200)
        elif mtype == "egrem":
            latch_txt, latch_col = "Egrem · latch immune", (180, 220, 160)
        elif mtype == "hybrid":
            from core.strategy_analyzer import others_share
            # Keep both short enough for the rail (tests/test_uilayout.py measures them).
            latch_txt = "Hybrid · swarm adapts" if others_share() > 0 else "Hybrid · Assims adapt"
            latch_col = (220, 150, 120)
        else:
            latch_txt, latch_col = "Latch vulnerable", (186, 196, 189)
        entries.append((latch_txt, latch_col, None))
        if mtype == "egrem":
            from core.swarm_spawn import inspector_lines
            entries.extend((line, (180, 220, 160), None) for line in inspector_lines(t))
        from core.latch_view import tower_latch_lines, tower_latch_state
        for line in tower_latch_lines(tower_latch_state(self.game, t)):
            entries.append((line, (230, 140, 255) if "soak" in line.lower() else (206, 216, 209), None))
        if not t.upgrades:
            entries.append((INSPECTOR_UPGRADE_HINT, kit.MUTED, None))
        return entries

    def _tower_inspector_layout(self, t):
        """Wrapped rows relative to the text area, plus their total height."""
        area = self.layout.inspector_tower_text_rect(t)
        line_h = max(16, self.font_s.get_height())
        area.h = max(0, area.h - 4) // line_h * line_h  # whole rows only, clear of the buttons
        rows, y = [], 0
        for text, color, uid in self._tower_inspector_entries(t):
            for line in wrap_lines(self.font_s, text, max(1, area.w - 8), max_lines=4):
                rows.append((pygame.Rect(area.x, y, area.w - 8, line_h), line, color, uid))
                y += line_h
        return area, rows, y

    def tower_inspector_max_scroll(self):
        t = getattr(self.game, "inspector_tower", None)
        if getattr(self.game, "inspector_mode", None) != "tower" or t is None:
            return 0
        area, _rows, total = self._tower_inspector_layout(t)
        return max(0, total - area.h)

    def _tower_inspector_rows(self, t):
        area, rows, total = self._tower_inspector_layout(t)
        scroll = max(0, min(max(0, total - area.h), int(getattr(self.game, "inspector_scroll", 0) or 0)))
        line_h = max(16, self.font_s.get_height())
        scroll = min(max(0, total - area.h), -(-scroll // line_h) * line_h)
        return [(rect.move(0, area.y - scroll), text, color, uid) for rect, text, color, uid in rows]

    def _draw_scrollbar(self, area, total, scroll):
        if total <= area.h or area.h <= 0:
            return
        track = pygame.Rect(area.right - 4, area.y, 4, area.h)
        pygame.draw.rect(self.screen, chrome.STEEL_LO, track)
        thumb_h = max(16, area.h * area.h // total)
        offset = (area.h - thumb_h) * scroll // max(1, total - area.h)
        pygame.draw.rect(self.screen, chrome.STEEL_HI, (track.x, track.y + offset, 4, thumb_h))

    def _draw_inspector_tower(self, content):
        t = self.game.inspector_tower
        if t is None:
            blit_in(self.screen, self.font_s, "Select a tower", pygame.Rect(content.x, content.y, content.w, 16), kit.MUTED, pad=0)
            return

        area, _rows, total = self._tower_inspector_layout(t)
        scroll = max(0, min(max(0, total - area.h), int(self.game.inspector_scroll or 0)))
        self.game.inspector_scroll = scroll
        prev_clip = self.screen.get_clip()
        self.screen.set_clip(area)
        for rect, text, color, _uid in self._tower_inspector_rows(t):
            if rect.bottom > area.y and rect.y < area.bottom:
                self.screen.blit(self.font_s.render(text, True, color), rect.topleft)
        self.screen.set_clip(prev_clip)
        self._draw_scrollbar(area, total, scroll)

        if t.fire_type in ("Track", "DirectionalBeam"):
            labels = ["W", "E", "N", "S"]
            for d, r in enumerate(self.layout.inspector_direction_rects()):
                col = self.PANEL_BTN_SEL if t.track_direction == d else self.PANEL_BTN
                self._hud_button(r, col, labels[d])
        elif hasattr(t, "uses_target_mode") and t.uses_target_mode():
            from core.targeting import TARGET_LABELS, TARGET_MODES
            current = getattr(t, "target_mode", "first")
            for mode, r in zip(TARGET_MODES, self.layout.inspector_target_rects()):
                col = self.PANEL_BTN_SEL if current == mode else self.PANEL_BTN
                self._hud_button(r, col, TARGET_LABELS[mode])

        sell_r, _ = self.layout.inspector_sell_close_rects()
        self._hud_button(sell_r, (120, 80, 80), "Sell")

    def _draw_inspector_enemy(self, content):
        e = self.game.inspector_enemy
        if e is None or not getattr(e, "alive", False):
            blit_in(self.screen, self.font_s, "Select an enemy", pygame.Rect(content.x, content.y, content.w, 16), kit.MUTED, pad=0)
            return
        y = content.y
        blit_in(self.screen, self.font, e.display_name, pygame.Rect(content.x, y, content.w, 20), self.TEXT, pad=0)
        y += 22
        blit_in(self.screen, self.font_s, f"HP: {e.health}/{e.max_health}", pygame.Rect(content.x, y, content.w, 16), self.TEXT, pad=0)
        y += 16
        # Latch and shield come first: the rail is short on small windows.
        from core.latch_view import assimilator_latch_state, assimilator_shield_lines, enemy_latch_lines
        for line in assimilator_shield_lines(e):
            y = self._inspector_line(content, y, line, self.lineage_color(e.tuned_tag))
        from core.scanner import enemy_lines
        for line in enemy_lines(e):
            y = self._inspector_line(content, y, line, (255, 110, 110))
        for line in enemy_latch_lines(assimilator_latch_state(e, self.game)):
            y = self._inspector_line(content, y, line, (230, 140, 255))
        bottom = self.layout.inspector_close_rect().y
        for line in (
            f"Speed: {e.move_speed}",
            f"Difficulty: {e.difficulty}",
            f"Wave: {e.wave_num}",
            f"Pos idx: {e.position_index}",
        ):
            if y + 16 > bottom:
                break
            blit_in(self.screen, self.font_s, line, pygame.Rect(content.x, y, content.w, 16), self.TEXT, pad=0)
            y += 16

    def _draw_stats_dock(self):
        """Towers ranked by damage, each with an icon and a share bar, docked left of the board."""
        if not self.layout.dock_w:
            return
        dock, limits = self.layout.stats_dock_rect(), self.layout.stats_limit_rects()
        header = header_and_body(dock)[0]
        header.w = limits[True].x - header.x
        self._hud_panel(dock, self.PANEL_BG, "TOWER DAMAGE", title_rect=header)
        for top_only, rect in limits.items():
            on = top_only == self.game.tower_stats_top_only
            kit.box(self.screen, rect, sidebar.ON_FILL if on else sidebar.OFF_FILL, sidebar.ON_EDGE if on else kit.EDGE, 1, 4)
            kit.text(self.screen, "Top 10" if top_only else "All", rect.center, 12, kit.TEXT if on else kit.MUTED, on, "center")
        content = self.layout.stats_content_rect()
        self.game.tower_stats_scroll = max(0, min(self.tower_stats_max_scroll(), self.game.tower_stats_scroll))
        snap = damage_snapshot(self.game)
        muted = kit.MUTED
        title = "This wave" if snap["live"] else "Last wave"
        self.screen.blit(self.font_s.render(title, True, self.TEXT), (content.x, content.y))
        total = self.font_s.render(f"{compact(snap['total'])} dmg", True, self.TEXT)
        self.screen.blit(total, (content.right - 8 - total.get_width(), content.y))
        shown = len(snap["rows"])
        count = f"Top {shown} of {snap['count']} towers" if snap["count"] > shown else f"{snap['count']} tower{'s' if snap['count'] != 1 else ''}"
        self.screen.blit(self.font_s.render(count, True, muted), (content.x, content.y + 17))

        body = self._damage_body_rect()
        if not snap["rows"]:
            self.screen.blit(self.font_s.render("No towers on map.", True, muted), body.topleft)
            return

        mouse = pygame.mouse.get_pos()
        picked = self.stats_highlight()
        prev_clip = self.screen.get_clip()
        self.screen.set_clip(body)
        for rect, row in self._damage_row_rects(snap):
            if rect.bottom <= body.y or rect.y >= body.bottom:
                continue
            t = row["tower"]
            color = self.tower_colors.get(t.base_type, (150, 150, 150))
            bar_color = (80, 255, 80) if t.base_type == "Nanite Swarm" else color
            if t is picked:
                draw_box(self.screen, rect, (20, 70, 90), border=HIGHLIGHT, width=1, radius=4)
            elif body.collidepoint(mouse) and rect.collidepoint(mouse):
                draw_box(self.screen, rect, (34, 48, 39), width=0, radius=4)
            icon = pygame.Rect(rect.x + 2, rect.y + 3, 22, 22)
            # The row already prints the tier beside the icon.
            draw_tower_art(self.screen, t, icon, self.tower_colors, glyph_pad=3, badge=False)

            x = icon.right + 6
            tier = self.font_s.render(f"T{t.merge_generation}", True, bar_color)
            self.screen.blit(tier, (x, rect.y + 1))
            dmg = self.font_s.render(compact(row["damage"]), True, self.TEXT)
            self.screen.blit(dmg, (x + max(26, tier.get_width() + 6), rect.y + 1))
            share = self.font_s.render(f"{row['share'] * 100:.0f}%", True, self.TEXT)
            self.screen.blit(share, (rect.right - 4 - share.get_width(), rect.y + 1))
            dps = self.font_s.render(f"{compact(row['dps'])}/s", True, (150, 230, 175))
            self.screen.blit(dps, (rect.right - 44 - dps.get_width(), rect.y + 1))
            track = pygame.Rect(x, rect.y + 19, rect.right - 4 - x, 6)
            pygame.draw.rect(self.screen, (34, 48, 39), track)
            fill = int(round(track.w * row["share"]))
            if row["damage"] > 0:
                bar = pygame.Rect(track.x, track.y, max(3, fill), track.h)
                parents = hybrid_parents(t)
                if parents:
                    top, bottom = (self.tower_colors.get(p, bar_color) for p in parents)
                    pygame.draw.rect(self.screen, top, (bar.x, bar.y, bar.w, 3))
                    pygame.draw.rect(self.screen, bottom, (bar.x, bar.y + 3, bar.w, 3))
                else:
                    pygame.draw.rect(self.screen, bar_color, bar)
        self.screen.set_clip(prev_clip)
        self._draw_scrollbar(body, len(snap["rows"]) * self.DAMAGE_ROW_H, self.game.tower_stats_scroll)

    def _draw_grid(self):
        """Draw the cached board, then the endpoint labels."""
        game, t = self.game, int(self.TILE)
        path = [tuple(p) for p in game.path]
        key = (t, tuple(path), tuple("".join(str(c) for c in line) for line in game.grid))
        cached = getattr(self, "_board_cache", None)
        if cached is None or cached[0] != key:
            cached = self._board_cache = (key, board_art.render_board(game.grid, path, t))
        x0, y0 = self.world_to_screen(0, 0)
        board_art.draw_mount(self.screen, cached[1].get_rect(topleft=(x0, y0)))
        self.screen.blit(cached[1], (x0, y0))
        self._endpoint_rects = []
        for label, color, rect in board_art.endpoint_labels(path, [(tw.x, tw.y) for tw in game.towers], t, game.width, game.height):
            rect = rect.move(x0, y0)
            board_art.draw_label(self.screen, label, color, rect)
            self._endpoint_rects.append(rect)

        # Attach cue: path end while a tile is selected for placement
        if self.game.selected_map_tile is not None and self.game.path:
            ex, ey = self.game.path[-1]
            sx, sy = self.world_to_screen(ex, ey)
            end_rect = pygame.Rect(sx + 1, sy + 1, self.TILE * self.zoom_level - 2, self.TILE * self.zoom_level - 2)
            pygame.draw.rect(self.screen, (80, 200, 120), end_rect, max(2, int(3 * self.zoom_level)))

    def _tile_rect(self, gx, gy):
        sx, sy = self.world_to_screen(gx, gy)
        tile = max(1, int(self.TILE * self.zoom_level))
        return pygame.Rect(int(sx) + 1, int(sy) + 1, tile - 2, tile - 2)

    def _overlay_colors(self, tower, strong=False):
        base = self.tower_colors.get(getattr(tower, "base_type", ""), (120, 170, 230))
        fill_a = 90 if strong else 55
        border_a = 210 if strong else 150
        if getattr(tower, "fire_type", None) == "Scan":
            fill_a = 30 if strong else 18  # keep red marks readable over a wide red area
        return (*base, fill_a), (*base, border_a)

    def _draw_hit_tiles(self, tiles, fill, border, width=2, tint_path=False):
        """Light fill with one outer outline. Wide areas leave path cells clear."""
        cells = self._cell_rects([(gx, gy) for gx, gy in tiles
                                  if 0 <= gx < self.game.width and 0 <= gy < self.game.height])
        if not cells:
            return
        skip = () if tint_path else {tuple(p) for p in self.game.path}
        alpha = fill[3] if tint_path else int(fill[3] * 0.5)
        shot_fx.draw_outline(self.screen, cells, (*fill[:3], alpha), border, width, skip=skip)

    def _cell_rects(self, tiles):
        """Edge-to-edge rects so neighbouring tiles join without seams."""
        out = {}
        for gx, gy in tiles:
            x0, y0 = self.world_to_screen(gx, gy)
            x1, y1 = self.world_to_screen(gx + 1, gy + 1)
            out[(gx, gy)] = pygame.Rect(int(x0), int(y0), int(x1) - int(x0), int(y1) - int(y0))
        return out

    def _draw_tower_hit_shape(self, tower, origin=None, strong=False):
        if tower is None or tower.hit_shape_kind() == "none":
            return
        tiles = tower.hit_tiles(self.game.width, self.game.height, origin=origin, path=self.game.path)
        fill, border = self._overlay_colors(tower, strong=strong)
        if tower.fire_type == "Scan":
            shot_fx.draw_outline(self.screen, self._cell_rects(tiles), fill, border, 2 if strong else 1)
            return
        self._draw_hit_tiles(tiles, fill, border, width=2 if strong else 1, tint_path=tower.hit_shape_kind() != "diamond")
        if tower.hit_shape_kind() == "tile" and len(tiles) > 1:
            pygame.draw.rect(self.screen, (245, 220, 255), self._tile_rect(*tiles[0]), max(2, int(3 * self.zoom_level)))

    def _radius_highlights_on(self):
        return bool(getattr(self.game, "show_tower_radius", False))

    def _draw_tower_radius(self, tower, strong=False):
        if tower is None:
            return
        if tower.fire_type == "Overwatch":
            self._draw_global_range(tower, strong=strong)
            return
        self._draw_tower_hit_shape(tower, strong=strong)

    def _draw_aim_marks(self):
        """Show every placed tower's live hit shape while the radius toggle is on."""
        if not self._radius_highlights_on():
            return
        selected = self.game.inspector_tower if self.game.inspector_mode == "tower" else None
        for tower in self.game.towers:
            if tower is selected:
                continue
            self._draw_tower_radius(tower, strong=False)

    def _draw_inspect_overlay(self):
        tower = self.game.inspector_tower if self.game.inspector_mode == "tower" else None
        if tower is None:
            return
        self._draw_tower_radius(tower, strong=True)

    def _placement_preview(self):
        """(tower, gx, gy) while a bench tower is held over the board."""
        idx = self.game.selected_tower
        if idx is None or self.game.merge_preview is not None:
            return None
        if getattr(self.game, "egrem_preview", False) or getattr(self.game, "incompatible_preview", False):
            return None
        mx, my = pygame.mouse.get_pos()
        if not self.layout.board_area().collidepoint(mx, my):
            return None
        gx, gy = self.screen_to_world(mx, my)
        gx, gy = math.floor(gx), math.floor(gy)
        if not (0 <= gx < self.game.width and 0 <= gy < self.game.height):
            return None
        t = self.game.bench[idx] if idx < len(self.game.bench) else None
        return (t, gx, gy) if t else None

    def _draw_range_preview(self):
        """Draw the live hit shape while placing a tower."""
        preview = self._placement_preview()
        if preview is None:
            return
        t, gx, gy = preview
        if t.fire_type == "Overwatch":
            self._draw_global_range(t, strong=True)
        else:
            self._draw_tower_hit_shape(t, origin=(gx, gy), strong=True)
        from core.hybrids import is_scaled
        if is_scaled(t):
            hybrid_view.mark_exposed_cells(self)

    def _draw_hybrid_ghost(self):
        preview = self._placement_preview()
        if preview is not None and self.game.economy.can_place_tower_at(*preview[1:]):
            return hybrid_view.draw_ghost(self, *preview)
        return None

    GHOST_ALPHA = 128

    def _draw_placement_ghost(self):
        """Dimmed tower in the hovered cell, tinted red where it cannot go."""
        preview = self._placement_preview()
        if preview is None:
            return
        t, gx, gy = preview
        r = self._tower_rect(gx, gy, t)
        extra = self.TOWER_BADGE_OVERHANG
        layer = pygame.Surface((max(1, r.w) + extra, max(1, r.h) + extra), pygame.SRCALPHA)
        local = pygame.Rect(0, 0, max(1, r.w), max(1, r.h))
        self._draw_tower_body(layer, t, local)
        if not self.game.economy.can_place_tower_at(gx, gy):
            tint = pygame.Surface(local.size, pygame.SRCALPHA)
            tint.fill((230, 40, 40, 170))
            layer.blit(tint, (0, 0))
            pygame.draw.rect(layer, (255, 70, 70), local, 3)
            if t.fire_type == "Scan":  # a red tint alone disappears on the red tower
                box = local.inflate(-8, -8)
                pygame.draw.line(layer, (255, 255, 255), box.topleft, box.bottomright, 3)
                pygame.draw.line(layer, (255, 255, 255), box.topright, box.bottomleft, 3)
        # Clear the same-colored hit overlay behind the ghost so it stays readable.
        pygame.draw.rect(self.screen, self.BLACK, r)
        layer.set_alpha(self.GHOST_ALPHA)
        self.screen.blit(layer, r.topleft)

    def _draw_global_range(self, tower, strong=False):
        """Overwatch can hit anywhere on the map. Outline that live reach."""
        fill, border = self._overlay_colors(tower, strong=strong)
        left, top = self.world_to_screen(0, 0)
        right, bottom = self.world_to_screen(self.game.width, self.game.height)
        rect = pygame.Rect(int(left) + 1, int(top) + 1, int(right - left) - 2, int(bottom - top) - 2)
        layer = pygame.Surface((max(1, rect.w), max(1, rect.h)), pygame.SRCALPHA)
        layer.fill((*fill[:3], 28 if strong else 16))
        self.screen.blit(layer, rect.topleft)
        pygame.draw.rect(self.screen, border[:3], rect, max(2, int((3 if strong else 2) * self.zoom_level)))

    def _draw_tile_preview(self):
        """Draw tile placement preview."""
        if self.game.selected_map_tile is not None and self.game.loot_bag[self.game.selected_map_tile]:
            mx, my = pygame.mouse.get_pos()
            if self.layout.board_area().collidepoint(mx, my):
                gx, gy = self.screen_to_world(mx, my)
                gx, gy = math.floor(gx), math.floor(gy)
                tile_data = self.game.loot_bag[self.game.selected_map_tile]

                rotated_grid = self.game._rotate_grid(tile_data["path_grid"], self.game.selected_tile_rotation)
                placement_valid = self.game.can_place_tile(tile_data, gx, gy, self.game.selected_tile_rotation)

                fill_color = (60, 200, 80, 130) if placement_valid else (220, 60, 60, 130)
                border_color = (80, 255, 100) if placement_valid else (255, 80, 80)

                preview_x, preview_y = self.world_to_screen(gx, gy)
                cell_size = self.TILE * self.zoom_level

                for py in range(len(rotated_grid)):
                    for px in range(len(rotated_grid[py])):
                        if rotated_grid[py][px]:
                            rect = pygame.Rect(preview_x + px*cell_size, preview_y + py*cell_size, cell_size, cell_size)
                            s = pygame.Surface((cell_size, cell_size), pygame.SRCALPHA)
                            s.fill(fill_color)
                            self.screen.blit(s, rect)
                            pygame.draw.rect(self.screen, border_color, rect, max(1, int(2 * self.zoom_level)))

                label_text = "OK" if placement_valid else "X"
                label_col = (80, 255, 100) if placement_valid else (255, 80, 80)
                lbl = self.font_s.render(label_text, True, label_col)
                self.screen.blit(lbl, (mx + 14, my - 14))

    def _shot_age(self, tower, frame):
        return int(frame) - int(getattr(tower, "last_shot_frame", 0) or 0)

    def _half_tile(self):
        return (self.TILE * self.zoom_level) / 2.0

    def _tower_center(self, tower):
        tx, ty = self.world_to_screen(tower.x, tower.y)
        half = self._half_tile()
        return tx + half, ty + half

    def _tile_center(self, gx, gy):
        exx, eyy = self.world_to_screen(gx, gy)
        half = self._half_tile()
        return exx + half, eyy + half

    def _draw_attack_beams(self, frame):
        """Draw distinct shot FX for each live job."""
        for t in self.game.towers:
            style = getattr(t, "last_shot_style", None)
            locked = (
                t.fire_type in ("Beam", "TargetBeam")
                and bool(getattr(t, "beam_targets", None))
                and t.last_shot_target
            )
            age = self._shot_age(t, frame)
            if t.fire_type == "Overwatch":
                if style == "snipe" and 0 <= age < shot_fx.SNIPE_FRAMES:
                    color = self.tower_colors.get(t.base_type, shot_fx.SNIPE_GOLD)
                    for pos in self._snipe_spots(t):
                        shot_fx.draw_snipe_line(self.screen, self._tower_center(t), pos, age, color)
                continue
            if locked:
                self._draw_lock_beam(t, max(0, age))
                continue
            if style == "scan_pulse":
                if 0 <= age < shot_fx.SCAN_FRAMES:
                    self._draw_scan_pulse(t, age)
                continue
            if not style or age >= 18:
                continue
            if style == "flame_beam" or t.fire_type == "DirectionalBeam":
                if t.last_shot_target:
                    tx, ty = self._tower_center(t)
                    exx, eyy = self._tile_center(*t.last_shot_target)
                    self._draw_flame_beam(tx, ty, exx, eyy, age, frame)
                    dx, dy = t.aim_delta()
                    step = self.TILE * self.zoom_level
                    for off in tower_paths.beam_offsets(t)[1:]:
                        ox, oy = -dy * off * step, dx * off * step
                        self._draw_flame_beam(tx + ox + dx * step, ty + oy + dy * step, exx + ox, eyy + oy, age, frame)
            elif style == "tile_pulse" or t.fire_type == "Track":
                self._draw_tile_pulse(t, age)
                chain_age = int(frame) - int(getattr(t, "last_chain_frame", -100))
                if 0 <= chain_age < 10:
                    self._draw_chain(t, chain_age)
            elif style == "lock_beam" and t.last_shot_target:
                self._draw_lock_beam(t, age)

    def _draw_lock_beam(self, tower, age):
        tx, ty = self._tower_center(tower)
        exx, eyy = self._tile_center(*tower.last_shot_target)
        shot_fx.draw_beam(self.screen, (tx, ty), (exx, eyy), float(getattr(tower, "last_shot_ramp", 0) or 0),
                          self.tower_colors.get(tower.base_type, (70, 130, 255)), self.zoom_level)

    def _draw_plasma_orbs(self, frame):
        """Drawn over enemies so the split and the impacts stay visible."""
        for t in self.game.towers:
            if getattr(t, "last_shot_style", None) != "burst":
                continue
            volley = shot_fx.plasma_volley(t, int(frame))
            if volley is None:
                continue
            age, tiles = volley
            shot_fx.draw_plasma(self.screen, self._tower_center(t), [self._tile_center(*p) for p in tiles], age,
                                self.tower_colors.get(t.base_type, (255, 90, 190)), self.TILE * self.zoom_level)

    def _live_track_tile(self, tower):
        """Aimed adjacent tile the Track shot hits. Ignore a stale or off-board mark."""
        tiles = tower.hit_tiles(self.game.width, self.game.height)
        live = tiles[0] if tiles else None
        pos = tower.last_shot_target
        if pos and live and tuple(pos) == tuple(live):
            return live
        return live or pos

    def _draw_tile_pulse(self, tower, age):
        pos = self._live_track_tile(tower)
        if not pos:
            return
        if not (0 <= pos[0] < self.game.width and 0 <= pos[1] < self.game.height):
            return
        rect = self._tile_rect(*pos)
        # Stay inside the live hit tile so the pulse cannot cover the next path tile.
        inset = max(0, 2 - int(age * self.zoom_level) // 6)
        pulse = rect.inflate(-inset, -inset) if inset else rect
        color = self.tower_colors.get(tower.base_type, (200, 100, 255))
        pygame.draw.rect(self.screen, color, pulse, max(2, int(3 * self.zoom_level)))

    def _draw_scan_pulse(self, tower, age):
        """Sweep across the Scanner's live range. Targets show only through their debuff."""
        tiles = tower.hit_tiles(self.game.width, self.game.height)
        shot_fx.draw_scan_sweep(self.screen, self._cell_rects(tiles), self._tower_center(tower), (int(tower.range) + 1) * self.TILE * self.zoom_level, age,
                                self.tower_colors.get(tower.base_type, shot_fx.SCAN_RED))

    def _draw_chain(self, tower, age):
        """Zigzag current running along the path from the Router's aimed tile."""
        tiles = tower.chain_tiles(self.game.path)
        color = self.tower_colors.get(tower.base_type, (200, 100, 255))
        z = self.zoom_level
        pts = [self._tile_center(*c) for c in tiles]
        bolt = pts[:1]
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            off = (5 if (i + age // 2) % 2 else -5) * z
            nx, ny = (0, off) if a[1] == b[1] else (off, 0)
            bolt += [((a[0] + b[0]) / 2 + nx, (a[1] + b[1]) / 2 + ny), b]
        entry = self._tile_center(*tower.last_shot_target)
        for seg in ([self._tower_center(tower), entry], bolt):
            if len(seg) > 1:
                pygame.draw.lines(self.screen, color, False, seg, max(3, int(5 * z)))
                pygame.draw.lines(self.screen, (245, 225, 255), False, seg, max(1, int(2 * z)))
        for pos in tower.last_shot_targets or []:
            cx, cy = self._tile_center(*pos)
            pygame.draw.circle(self.screen, (235, 190, 255), (int(cx), int(cy)), max(6, int(14 * z)), 2)

    def _snipe_spots(self, tower):
        """Screen points of the last volley, following survivors."""
        spots = []
        for enemy, pos in getattr(tower, "sniper_hits", None) or ():
            if getattr(enemy, "alive", False):
                pos = enemy.get_position() or pos
            if pos:
                spots.append(self._tile_center(*pos))
        return spots

    def _draw_sniper_marks(self, frame):
        """Reticles over enemies: the held target, and the impact of a fresh shot."""
        from core.sniper import held_targets
        tile = self.TILE * self.zoom_level
        for t in self.game.towers:
            if t.fire_type != "Overwatch":
                continue
            color = self.tower_colors.get(t.base_type, shot_fx.SNIPE_GOLD)
            age = self._shot_age(t, frame)
            if getattr(t, "last_shot_style", None) == "snipe" and 0 <= age < shot_fx.SNIPE_FRAMES * 0.8:
                for pos in self._snipe_spots(t):
                    shot_fx.draw_snipe_impact(self.screen, pos, age, color, tile)
                continue
            for enemy in held_targets(t, self.game.enemies):
                pos = enemy.get_position()
                if pos:
                    shot_fx.draw_reticle(self.screen, self._tile_center(*pos), tile * 0.45, color)

    def _draw_flame_beam(self, x0, y0, x1, y1, age, frame):
        """Layered orange/yellow/red beam from tower to max-range tip."""
        # Draw on a temp surface so we can fade the whole beam
        min_x = int(min(x0, x1)) - 12
        min_y = int(min(y0, y1)) - 12
        max_x = int(max(x0, x1)) + 12
        max_y = int(max(y0, y1)) + 12
        w = max(1, max_x - min_x)
        h = max(1, max_y - min_y)
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        lx0, ly0 = x0 - min_x, y0 - min_y
        lx1, ly1 = x1 - min_x, y1 - min_y
        alpha = max(0, 220 - age * 12)
        pygame.draw.line(surf, (180, 40, 10, alpha), (lx0, ly0), (lx1, ly1), max(8, int(10 * self.zoom_level)))
        pygame.draw.line(surf, (255, 120, 20, alpha), (lx0, ly0), (lx1, ly1), max(5, int(6 * self.zoom_level)))
        pygame.draw.line(surf, (255, 230, 80, min(255, alpha + 20)), (lx0, ly0), (lx1, ly1), max(2, int(3 * self.zoom_level)))
        steps = max(3, int(6 * self.zoom_level))
        for i in range(1, steps):
            t = i / steps
            sx = lx0 + (lx1 - lx0) * t
            sy = ly0 + (ly1 - ly0) * t
            jitter = ((frame * 3 + i * 17) % 7) - 3
            r = max(2, int(3 * self.zoom_level))
            pygame.draw.circle(
                surf,
                (255, max(40, 200 - i * 10), 40, max(40, alpha - 40)),
                (int(sx + jitter), int(sy - abs(jitter))),
                r,
            )
        self.screen.blit(surf, (min_x, min_y))

    @staticmethod
    def _tower_border_color(t):
        return border_color(t)

    def _tower_rect(self, gx, gy, t=None):
        tx, ty = self.world_to_screen(gx, gy)
        # Merged towers grow a little so the thicker frame leaves room inside.
        merged = t is not None and int(getattr(t, "merge_generation", 0) or 0) > 0
        inset_px = 4 if merged else 6
        return pygame.Rect(tx + inset_px * self.zoom_level, ty + inset_px * self.zoom_level,
                           (self.TILE * self.zoom_level) - 2 * inset_px, (self.TILE * self.zoom_level) - 2 * inset_px)

    TOWER_BADGE_OVERHANG = 4

    def _draw_tower_body(self, surf, t, r):
        draw_tower_art(surf, t, r, self.tower_colors, glyph_pad=6, overhang=self.TOWER_BADGE_OVERHANG)

    def _draw_stats_highlight(self):
        """Bright outline around the tower picked in the damage panel."""
        t = self.stats_highlight()
        if t is None:
            return
        tile = int(self.TILE * self.zoom_level)
        tx, ty = self.world_to_screen(t.x, t.y)
        cell = pygame.Rect(int(tx), int(ty), tile, tile)
        pulse = abs((int(self._fx_frame or 0) % 40) - 20) / 20.0
        grow = 8 + int(6 * pulse)
        pygame.draw.rect(self.screen, (0, 0, 0), cell.inflate(grow + 4, grow + 4), 7, border_radius=6)
        pygame.draw.rect(self.screen, HIGHLIGHT, cell.inflate(grow, grow), 4, border_radius=5)

    def _draw_towers(self):
        """Draw towers on the grid."""
        for t in self.game.towers:
            r = self._tower_rect(t.x, t.y, t)
            self._draw_tower_body(self.screen, t, r)
            if t.fire_type == "Overwatch":
                from core.sniper import charge
                shot_fx.draw_charge_bar(self.screen, r, charge(t), self.tower_colors.get(t.base_type, shot_fx.SNIPE_GOLD))

            if self.game.selected_upgrade is not None:
                upgrade_id = self.game.loot_bag[self.game.selected_upgrade]
                can = bool(upgrade_id) and self.game.economy.can_apply_upgrade(t, upgrade_id)
                border = (100, 255, 100) if can else (255, 100, 100)
                pygame.draw.rect(self.screen, border, r, max(2, int(4 * self.zoom_level)))

            if t.fire_type == "Radius":
                self._draw_tower_hit_shape(t, strong=False)

    def lineage_color(self, tag):
        """Tower color for a lineage tag. Grey when the shield has no lineage."""
        from core.strategy_analyzer import lineage_tag_map
        for tower_type, lineage in lineage_tag_map().items():
            if lineage == tag:
                return self.tower_colors.get(tower_type, (200, 205, 215))
        return (150, 155, 165)

    def _draw_shield_ring(self, enemy, center, size):
        """Ring in the tuned lineage's color; a retune sends out a fading pulse and names the new line."""
        z = self.zoom_level
        cx, cy = int(center[0]), int(center[1])
        color = self.lineage_color(enemy.tuned_tag)
        radius = max(8, int(size * 0.62))
        width = max(2, int(3 * z)) if enemy.tuned_tag else 1
        pygame.draw.circle(self.screen, (10, 10, 14), (cx, cy), radius + 1, width + 2)
        pygame.draw.circle(self.screen, color, (cx, cy), radius, width)
        if enemy.retuned_frame is None:
            return
        age = int(self.game.current_frame) - int(enemy.retuned_frame)
        if not 0 <= age < self.RETUNE_CUE_FRAMES:
            return
        t = age / self.RETUNE_CUE_FRAMES
        pulse = radius + int(size * 0.9 * t)
        layer = pygame.Surface((pulse * 2 + 8, pulse * 2 + 8), pygame.SRCALPHA)
        pygame.draw.circle(layer, (*color, int(230 * (1.0 - t))), (pulse + 4, pulse + 4), pulse, max(2, int(4 * z)))
        self.screen.blit(layer, (cx - pulse - 4, cy - pulse - 4))
        label = f"RETUNED: {enemy.tuned_tag}"
        w = self.font_s.size(label)[0] + 10
        box = pygame.Rect(cx - w // 2, cy + radius + int(4 * z), w, 16)
        draw_box(self.screen, box, (14, 16, 22), border=color, width=1, radius=3)
        blit_in(self.screen, self.font_s, label, box, color, align="center", valign="middle", pad=2)

    def _draw_enemies(self):
        """Draw enemy sprites with optional name plates and health bars."""
        enemy_view.draw_enemies(self)

    def live_debuff_marks(self, enemy):
        """Return live slow/stun marks. Empty when those debuffs are gone."""
        marks = []
        debuffs = getattr(enemy, "debuffs", None) or {}
        slow = debuffs.get("slow") or {}
        stun = debuffs.get("stun") or {}
        if int(slow.get("frames_left", 0) or 0) > 0:
            marks.append("slow")
        if int(stun.get("frames_left", 0) or 0) > 0:
            marks.append("stun")
        if int((debuffs.get("mark") or {}).get("frames_left", 0) or 0) > 0:
            marks.append("mark")
        return marks

    def _draw_debuff_marks(self, enemy, center, size):
        marks = self.live_debuff_marks(enemy)
        if not marks:
            return
        cx, cy = int(center[0]), int(center[1])
        radius = max(8, size // 2 + 3)
        if "mark" in marks:
            shot_fx.draw_debuff(self.screen, (cx, cy), size, enemy.debuffs["mark"], "jam" in enemy.debuffs)
        if "slow" in marks:
            # Slow comes from the Scanner, so it shares that red.
            top = cy + radius - 2
            arrow = [(cx - 6, top), (cx + 6, top), (cx, top + 8)]
            pygame.draw.polygon(self.screen, (255, 90, 90), arrow)
            pygame.draw.polygon(self.screen, (10, 10, 14), arrow, 1)
        if "stun" in marks:
            pygame.draw.circle(self.screen, (255, 220, 70), (cx, cy), radius + (4 if "slow" in marks else 0), 2)
            for dx, dy in ((0, -radius - 6), (5, -radius - 2), (-5, -radius - 2)):
                pygame.draw.circle(self.screen, (255, 240, 140), (cx + dx, cy + dy), 2)

    def _flush_combat_pops(self):
        """Turn this-frame combat hits into floating numbers (merged per tile)."""
        pops = getattr(self.game, "combat_pops", None)
        if not pops:
            return
        batch = list(pops)
        pops.clear()
        if not HUD_CONFIG.get("damage_numbers", True):
            return
        merged = {}
        big = [pop for pop in batch if pop.get("big")]
        for pop in batch:
            if pop.get("big"):
                continue
            key = (pop.get("x"), pop.get("y"))
            slot = merged.setdefault(key, {"dmg": 0, "kill": False, "weak": 0})
            slot["dmg"] += int(pop.get("dmg", 0) or 0)
            slot["kill"] = slot["kill"] or bool(pop.get("kill"))
            slot["weak"] += int(pop.get("dmg", 0) or 0) if pop.get("weak") else 0
        z = self.zoom_level
        for (gx, gy), slot in merged.items():
            if slot["dmg"] <= 0:
                continue
            sx, sy = self.world_to_screen(gx, gy)
            pos = (sx + 8 * z, sy - 6 * z)
            self.swarm_fx.add_damage_number(pos, slot["dmg"], kill=slot["kill"], weak=slot["weak"] * 2 > slot["dmg"],
                                            merge_radius=self.TILE * 1.5)
        for pop in big:  # kept apart from other hits on the same tile
            sx, sy = self.world_to_screen(pop["x"], pop["y"])
            self.swarm_fx.add_damage_number((sx + 12 * z, sy - 8 * z), pop["dmg"], kill=bool(pop.get("kill")),
                                            weak=bool(pop.get("weak")), big=True)

    def _draw_wave_bonus(self, frame):
        """Draw wave-clear and loot toasts (stacked, not mutually exclusive)."""
        lines = []
        if frame < getattr(self.game, "wave_bonus_show_until", 0) and getattr(self.game, "wave_bonus_text", ""):
            lines.append(self.game.wave_bonus_text)
        from core.strategy_analyzer import adaptation_toast
        if (
            adaptation_toast()
            and frame < getattr(self.game, "adaptation_toast_until", 0)
            and getattr(self.game, "adaptation_tell", "")
        ):
            lines.append(self.game.adaptation_tell)
        if getattr(self.game, "reward_toast_until", 0) > frame and getattr(self.game, "reward_toast_text", ""):
            lines.append(self.game.reward_toast_text)
        if not lines:
            return
        y = self.grid_y + 16
        area = self.layout.board_area()
        max_w = max(80, area.w - 48)
        for i, text in enumerate(lines):
            color = (100, 255, 140) if i == 0 else (236, 240, 237)
            shown = text
            txt = self.font.render(shown, True, color)
            if txt.get_width() > max_w:
                shown = ellipsize(self.font, text, max_w)
                txt = self.font.render(shown, True, color)
            tw, th = txt.get_size()
            box = pygame.Rect(area.centerx - tw // 2 - 16, y - 6, tw + 32, th + 12)
            chrome.draw_button(self.screen, box, chrome.HULL, chrome.mix(color, chrome.HULL, 0.5), color)
            self.screen.blit(txt, (box.x + 16, y))
            y += th + 14

    def _draw_milestone_draft(self):
        """Modal 1-of-3 milestone reward. No skip and no reroll."""
        if not draft_is_open(self.game) or self.game.game_over:
            return
        reward_card.draw_draft(self)

    def _draw_game_over(self):
        """Draw run-over overlay (defeat / victory / forfeit)."""
        if not self.game.game_over:
            return

        menus.draw_game_over(self)

    def _draw_camera_info(self):
        """Draw camera info in top-right."""
        if not self.game.game_over:
            camera_info = f"Zoom: {self.zoom_level:.1f}x | Camera: ({self.camera_x:.0f}, {self.camera_y:.0f})"
            info_surf = self.font_s.render(camera_info, True, self.TEXT)
            self.screen.blit(info_surf, (self.WIDTH - info_surf.get_width() - 10, 10))