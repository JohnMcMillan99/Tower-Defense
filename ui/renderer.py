import os
import pygame
import json
from datetime import datetime
from models.tower import Tower
from data.upgrades import UPGRADE_DEFS
from ui import shot_fx
from ui.swarm_fx import SwarmFXManager
from ui.tower_art import HIGHLIGHT, border_color, draw_tower_art, hybrid_parents
from ui.layout import UILayout
from ui.glyphs import blit_glyph, ordered_composition_names
from ui.chrome import BORDER, BORDER_COLOR, RADIUS, draw_box, draw_card
from ui.flex import CARD_PAD, TEXT_PAD, header_and_body, inset
from ui.text import blit_in, blit_wrapped, ellipsize, wrap_lines
from ui.damage_panel import TOP_N as DAMAGE_TOP_N, compact, damage_snapshot
from ui.tooltips import damage_row_tooltip_lines, INSPECTOR_UPGRADE_HINT, applied_upgrade_tooltip_lines, inspector_job, listed_range, loot_tooltip_lines, tower_tooltip_lines
from core.milestone_draft import draft_is_open, offer_label
from config import log_debug, HUD_CONFIG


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
        self.BLACK = (10, 10, 15)
        self.GRID = (35, 35, 45)
        self.PATH = (180, 100, 60)
        self.ENEMY = (220, 60, 60)
        self.HP_BG = (50, 50, 50)
        self.HP_FILL = (60, 220, 80)
        self.SHOP_BG = (20, 20, 30)
        self.BENCH_BG = (25, 25, 35)
        self.PANEL_BG = (22, 22, 32)
        self.PANEL_BTN = (60, 80, 120)
        self.PANEL_BTN_SEL = (90, 120, 180)
        self.CARD_BG = (40, 40, 55)
        self.CARD_SEL = (100, 150, 255)
        self.CARD_EMP = (30, 30, 40)
        self.CARD_PURE = (245, 245, 250)  # off-white for pure merged towers
        self.CARD_HYBRID = (120, 80, 50)  # brown for hybrid merged towers
        self.TEXT = (220, 220, 220)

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
        self.enemy_accents = {
            "Drone": (0, 210, 90),
            "Scout": (90, 255, 170),
            "Harvester": (190, 220, 50),
            "Adaptor": (40, 190, 210),
            "Assimilator": (210, 80, 255),
        }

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
            pygame.display.set_caption("Borg TD Prototype")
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

    def _draw_tier_effects(self, rect, tier):
        """Draw tier-based visual effects on a card/tower."""
        if tier <= 0:
            return  # No effects for tier 0

        center_x, center_y = rect.center
        width, height = rect.size

        # Tier 1: Subtle glow
        if tier >= 1:
            glow_radius = 10 + tier * 5
            glow_surface = pygame.Surface((width + glow_radius*2, height + glow_radius*2), pygame.SRCALPHA)
            pygame.draw.circle(glow_surface, (255, 255, 255, 50), (width//2 + glow_radius, height//2 + glow_radius), glow_radius)
            self.screen.blit(glow_surface, (rect.x - glow_radius, rect.y - glow_radius))

        # Tier 2: Gradient fill overlay
        if tier >= 2:
            gradient_surface = pygame.Surface((width, height), pygame.SRCALPHA)
            for y in range(height):
                alpha = int(100 * (1 - y / height))  # Fade from top to bottom
                color = (255, 255, 255, alpha)
                pygame.draw.line(gradient_surface, color, (0, y), (width, y))
            self.screen.blit(gradient_surface, rect.topleft)

        # Tier 3: Thick border
        if tier >= 3:
            border_width = 2 + (tier - 3)  # 2px for tier 3, thicker for higher
            pygame.draw.rect(self.screen, (255, 215, 0), rect, border_width)  # Gold border

        # Tier 4: Aura particles
        if tier >= 4:
            random = self._fx_random(rect.x, rect.y)
            for _ in range(5 + tier):  # More particles for higher tiers
                px = center_x + random.randint(-width//2, width//2)
                py = center_y + random.randint(-height//2, height//2)
                pygame.draw.circle(self.screen, (255, 255, 255), (px, py), 1)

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
        sx = wx * self.TILE
        sy = self.grid_y + wy * self.TILE
        return sx, sy

    def screen_to_world(self, sx, sy):
        """Convert screen coordinates to world coordinates. View is locked."""
        wx = sx / float(self.TILE)
        wy = (sy - self.grid_y) / float(self.TILE)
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
        self._draw_wave_bonus(frame)
        self._draw_milestone_draft()
        self._draw_game_over()
        self._draw_version_info()
        self._draw_fps()
        self._draw_hover_tooltip()

    def _hover_tooltip_lines(self):
        mx, my = pygame.mouse.get_pos()
        L = self.layout
        for i in range(5):
            card = self.game.shop[i] if i < len(self.game.shop) else None
            if card and L.shop_card_rect(i).collidepoint(mx, my):
                return tower_tooltip_lines(card["type"], cost=card.get("cost"))
        for i, tower in enumerate(self.game.bench):
            if tower and L.bench_card_rect(i).collidepoint(mx, my):
                return tower_tooltip_lines(tower.base_type, tower=tower)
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
        return self._inspector_tooltip_lines(mx, my)

    def _inspector_tooltip_lines(self, mx, my):
        mode = getattr(self.game, "inspector_mode", None)
        if mode == "stats":
            body = self._damage_body_rect()
            if body.collidepoint(mx, my):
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
        if getattr(self.game, "inspector_mode", None) and mx >= self.layout.GRID_W:
            # Sit beside the inspector so the hovered row stays readable.
            x = max(6, self.layout.inspector_rect().x - width - 8)
            y = max(6, min(my - height // 2, self.HEIGHT - height - 6))
        box = pygame.Rect(x, y, width, height)
        draw_box(self.screen, box, (18, 20, 28), border=(180, 190, 210), width=BORDER, radius=RADIUS)
        ty = box.y + pad
        for i, line in enumerate(wrapped):
            color = self.TEXT if i == 0 else (190, 196, 210)
            self.screen.blit(self.font_s.render(line, True, color), (box.x + pad, ty))
            ty += line_h

    def _draw_version_info(self):
        """Draw version/timestamp info in top right corner."""
        # Get current timestamp
        now = datetime.now()
        version_text = now.strftime("v%Y-%m-%d %H:%M")

        # Render text
        text_surface = self.font_s.render(version_text, True, self.TEXT)
        text_rect = text_surface.get_rect()

        # Position in top right corner
        text_rect.bottomright = (self.WIDTH - 8, self.HEIGHT - 6)

        # Draw text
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
                            self.world_to_screen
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
            bar = pygame.Rect(int(cx - bar_w / 2), int(cy + 16 * z), bar_w, bar_h)
            pygame.draw.rect(self.screen, (20, 12, 28), bar.inflate(2, 2))
            fill_w = max(0, int(bar.w * state["progress"]))
            if fill_w:
                pygame.draw.rect(self.screen, (230, 90, 255), (bar.x, bar.y, fill_w, bar.h))

    def _hud_panel(self, rect, bg, title=None, accent=None, title_rect=None):
        draw_box(self.screen, rect, bg, border=BORDER_COLOR, width=BORDER, radius=RADIUS)
        title_font = getattr(self, "font_title", self.font_s)
        header, _body = header_and_body(rect)
        label = pygame.Rect(title_rect) if title_rect is not None else header
        title_w = 8
        if title:
            blit_in(
                self.screen,
                title_font,
                title,
                label,
                self.TEXT,
                align="left",
                valign="middle",
                pad=TEXT_PAD,
            )
            title_w = min(label.w, title_font.size(title)[0] + TEXT_PAD * 2)
        if accent:
            bar_x = label.x + title_w
            bar_w = max(8, label.right - bar_x)
            bar_y = label.centery - 1
            pygame.draw.rect(
                self.screen, accent, (bar_x, bar_y, bar_w, 3), border_radius=2
            )

    def _hud_card(self, rect, fill, selected=False, empty=False, accent=None):
        draw_card(self.screen, rect, fill, selected=selected, empty=empty, accent=accent)

    def _hud_chip(self, rect, label, on=False):
        draw_box(
            self.screen,
            rect,
            self.PANEL_BTN_SEL if on else self.PANEL_BTN,
            border=self.TEXT,
            width=BORDER,
            radius=6,
        )
        blit_in(self.screen, self.font_s, label, rect, self.TEXT, align="center", valign="middle", pad=TEXT_PAD)

    def _hud_button(self, rect, fill, label, border=None):
        draw_box(self.screen, rect, fill, border=border or self.TEXT, width=BORDER, radius=6)
        blit_in(self.screen, self.font_s, label, rect, self.TEXT, align="center", valign="middle", pad=TEXT_PAD)

    def _card_slots(self, rect):
        inner = inset(rect, CARD_PAD + 2)
        stats_h = min(16, max(12, inner.h // 4))
        glyph_h = min(28, max(14, inner.h // 3))
        if inner.h < 56:
            glyph_h = 14
        glyph = pygame.Rect(inner.x, inner.y, inner.w, glyph_h)
        cost = pygame.Rect(inner.x, inner.bottom - stats_h, inner.w, stats_h)
        name = pygame.Rect(inner.x, glyph.bottom + 2, inner.w, max(1, cost.y - glyph.bottom - 2))
        return inner, glyph, name, cost

    def _draw_shop(self):
        """Draw the towers-only shop section (left 5/8 of top HUD)."""
        L = self.layout
        shop = L.shop_region()
        self._hud_panel(shop, self.SHOP_BG, "SHOP", accent=(70, 120, 190))
        pygame.draw.line(self.screen, self.GRID, (shop.right, 0), (shop.right, self.SHOP_H), 1)

        for i in range(5):
            r = L.shop_card_rect(i)
            card = self.game.shop[i]
            accent = self.tower_colors.get(card["type"]) if card else None
            self._hud_card(r, self.CARD_EMP if card is None else self.CARD_BG, empty=card is None, accent=accent)
            if card:
                _inner, glyph, name, cost = self._card_slots(r)
                blit_glyph(self.screen, card["type"], glyph, pad=2)
                locked = list(getattr(self.game, "shop_locked", None) or [])
                if i < len(locked) and locked[i]:
                    blit_in(self.screen, self.font_s, "LOCK", pygame.Rect(r.x, r.y, r.w, 14), (230, 200, 90), align="right", pad=4)
                blit_wrapped(
                    self.screen,
                    getattr(self, "font_title", self.font_s),
                    card["type"],
                    name,
                    self.TEXT,
                    pad=2,
                    line_h=14,
                    max_lines=2,
                )
                blit_in(
                    self.screen,
                    self.font_s,
                    f"${card['cost']}",
                    cost,
                    (180, 210, 140),
                    align="left",
                    valign="middle",
                    pad=CARD_PAD,
                )

        rr = L.reroll_rect()
        self._hud_card(rr, self.CARD_BG)
        inner = inset(rr, CARD_PAD)
        blit_in(self.screen, self.font_s, "R", pygame.Rect(inner.x, inner.y, inner.w, inner.h // 2), self.TEXT, align="center", pad=4)
        cost = getattr(self.game, "reroll_cost", 3)
        blit_in(
            self.screen,
            self.font_s,
            f"${cost}",
            pygame.Rect(inner.x, inner.centery, inner.w, inner.h // 2),
            (180, 210, 140),
            align="center",
            pad=4,
        )

    @staticmethod
    def _card_stat(t):
        if t.fire_type == "Scan":
            from core.scanner import scanner_profile
            return f"+{scanner_profile(t.merge_generation, t.upgrades)['pct']}%"
        return f"D:{t.dmg}"

    def _draw_bench(self, frame):
        """Draw the tower bench (full width under shop + map tiles)."""
        L = self.layout
        bench = pygame.Rect(0, self.SHOP_H, self.GRID_W, self.BENCH_H)
        self._hud_panel(bench, self.BENCH_BG, "BENCH", accent=(90, 140, 90))
        pygame.draw.line(self.screen, self.GRID, (0, self.SHOP_H + self.BENCH_H), (self.GRID_W, self.SHOP_H + self.BENCH_H), 1)

        for i in range(len(self.game.bench)):
            r = L.bench_card_rect(i)
            x, y = r.x, r.y
            col = self.CARD_EMP if self.game.bench[i] is None else self.CARD_BG
            if self.game.bench[i]:
                merge_type = self.game.bench[i].get_merge_type()
                if merge_type == "pure":
                    col = self.CARD_PURE
                elif merge_type == "hybrid":
                    col = self.CARD_HYBRID
                # egrem and base keep CARD_BG
            selected = i in (self.game.merge_tower_1, self.game.merge_tower_2) and self.game.bench[i] is not None
            if selected:
                col = self.CARD_SEL
            accent = None
            if self.game.bench[i] and self.game.bench[i].base_type != "Nanite Swarm":
                accent = self.tower_colors.get(self.game.bench[i].base_type)
            self._hud_card(r, col, selected=selected, empty=self.game.bench[i] is None, accent=accent)
            if self.game.bench[i]:
                t = self.game.bench[i]
                # Apply tier visual effects (full mode only)
                if not getattr(self.game, 'minimal_mode', True):
                    self._draw_tier_effects(r, t.get_merge_tier())

                if t.base_type == "Nanite Swarm":
                    draw_box(self.screen, r, (28, 28, 35), border=(80, 255, 80), width=BORDER, radius=6)
                    self._draw_egrem_swirls(x, y, r.w, r.h)
                    inner = inset(r, CARD_PAD + 2)
                    blit_in(self.screen, self.font_s, "Egrem", pygame.Rect(inner.x, inner.y, inner.w, 16), (80, 255, 100), pad=CARD_PAD)
                    blit_in(
                        self.screen,
                        self.font_s,
                        f"T{t.get_merge_tier()}",
                        pygame.Rect(inner.x, inner.bottom - 16, inner.w, 16),
                        self.TEXT,
                        pad=CARD_PAD,
                    )
                else:
                    display_name = t.get_display_name() if hasattr(t, 'get_display_name') else t.base_type
                    _inner, glyph, name, stats = self._card_slots(r)
                    blit_glyph(self.screen, t.base_type, glyph, pad=2)
                    blit_wrapped(
                        self.screen,
                        getattr(self, "font_title", self.font_s),
                        display_name,
                        name,
                        self.TEXT,
                        pad=2,
                        line_h=12,
                        max_lines=2,
                    )
                    mtype = t.get_merge_type()
                    tag = "P" if mtype == "pure" and t.merge_generation >= 1 else ("H" if mtype == "hybrid" else "")
                    blit_in(
                        self.screen,
                        self.font_s,
                        f"{self._card_stat(t)} T{t.get_merge_tier()}{tag}",
                        stats,
                        self.TEXT,
                        pad=CARD_PAD,
                    )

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
        accent = (200, 90, 90) if (filled >= len(bag) and bag) else (140, 90, 190)
        selected_tile = self.game.selected_map_tile is not None
        title_rect = L.loot_title_rect() if selected_tile else L.loot_header_rect()
        if selected_tile:
            title_rect = pygame.Rect(title_rect)
            title_rect.w = max(48, title_rect.w - 70)
        self._hud_panel(col, (16, 16, 24), title, accent=accent, title_rect=title_rect)

        selected = getattr(self.game, "selected_loot", None)

        for i, item in enumerate(bag):
            r = L.loot_card_rect(i)
            card_col = self.CARD_EMP if item is None else self.CARD_BG
            if i == selected:
                card_col = self.CARD_SEL
            tag_acc = (70, 130, 170) if isinstance(item, dict) else ((140, 90, 190) if item is not None else None)
            self._hud_card(r, card_col, selected=i == selected, empty=item is None, accent=tag_acc)
            if item is None:
                continue
            inner = inset(r, CARD_PAD + 2)
            tag_h = min(16, max(12, inner.h // 4))
            name_rect = pygame.Rect(inner.x, inner.y + tag_h + 4, inner.w, max(14, inner.bottom - inner.y - tag_h - 4))
            if isinstance(item, dict) and "name" in item:
                pygame.draw.rect(self.screen, (40, 70, 90), (inner.x, inner.y, inner.w, tag_h), border_radius=3)
                blit_in(self.screen, self.font_s, "TILE", pygame.Rect(inner.x, inner.y, inner.w, tag_h), (180, 220, 255), pad=CARD_PAD)
                blit_wrapped(
                    self.screen,
                    getattr(self, "font_title", self.font_s),
                    item["name"],
                    name_rect,
                    self.TEXT,
                    pad=4,
                    max_lines=2,
                )
            else:
                u = UPGRADE_DEFS.get(item, {})
                name = u.get("name", str(item))
                pygame.draw.rect(self.screen, (70, 50, 90), (inner.x, inner.y, inner.w, tag_h), border_radius=3)
                blit_in(self.screen, self.font_s, "UPG", pygame.Rect(inner.x, inner.y, inner.w, tag_h), (220, 180, 255), pad=CARD_PAD)
                blit_wrapped(
                    self.screen,
                    getattr(self, "font_title", self.font_s),
                    name,
                    name_rect,
                    self.TEXT,
                    pad=4,
                    max_lines=2,
                )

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
                self.screen.blit(cost_surf, (mid_x - cost_surf.get_width()//2, mid_y + 18))

    def stats_toggle_rect(self):
        return self.layout.stats_toggle_rect()

    def tower_stats_close_rect(self):
        return self.layout.inspector_close_rect()

    DAMAGE_HEADER_H = 38
    DAMAGE_ROW_H = 28

    def _damage_body_rect(self):
        inner = self.layout.inspector_content_rect()
        return pygame.Rect(inner.x, inner.y + self.DAMAGE_HEADER_H, inner.w, max(0, inner.h - self.DAMAGE_HEADER_H))

    def _tower_stats_content_height(self):
        return min(len(self.game.towers), DAMAGE_TOP_N) * self.DAMAGE_ROW_H

    def tower_stats_max_scroll(self):
        if self.game.inspector_mode != "stats":
            return 0
        return max(0, self._tower_stats_content_height() - self._damage_body_rect().h)

    def stats_highlight(self):
        """Tower picked in the damage panel, while it is still on the board."""
        t = getattr(self.game, "stats_selected_tower", None)
        if t is None or self.game.inspector_mode != "stats":
            return None
        return t if any(other is t for other in self.game.towers) else None

    def damage_row_tower_at(self, mx, my):
        if self.game.inspector_mode != "stats" or not self._damage_body_rect().collidepoint(mx, my):
            return None
        for rect, row in self._damage_row_rects(damage_snapshot(self.game)):
            if rect.collidepoint(mx, my):
                return row["tower"]
        return None

    def _damage_row_rects(self, snap):
        body = self._damage_body_rect()
        total = len(snap["rows"]) * self.DAMAGE_ROW_H
        scroll = max(0, min(max(0, total - body.h), int(self.game.inspector_scroll or 0)))
        return [
            (pygame.Rect(body.x, body.y - scroll + i * self.DAMAGE_ROW_H, body.w - 8, self.DAMAGE_ROW_H), row)
            for i, row in enumerate(snap["rows"])
        ]

    def _draw_right_panel(self):
        """Draw the right panel with game stats and controls."""
        L = self.layout
        rail = L.core_rail_rect()
        self._hud_panel(rail, self.PANEL_BG, "CORE", accent=(80, 110, 150))
        body = L.core_body_rect()

        st = L.stats_toggle_rect()
        self._hud_chip(st, "Stats", on=self.game.inspector_mode == "stats")
        hud = L.hud_toggle_rects()
        self._hud_chip(hud["bars"], "HP", on=bool(HUD_CONFIG.get("enemy_health_bars", True)))
        self._hud_chip(hud["names"], "Name", on=bool(HUD_CONFIG.get("enemy_names", True)))
        self._hud_chip(hud["pops"], "DMG", on=bool(HUD_CONFIG.get("damage_numbers", True)))

        py = body.y + 54
        show_spl = L.show_spl(self.game)
        line_h = L.core_stat_line_h(show_spl)
        for text in (f"Gold:  {self.game.gold}", f"Lives: {self.game.lives}", f"Wave:  {self.game.round_num}"):
            blit_in(self.screen, self.font, text, pygame.Rect(body.x, py, body.w, line_h), self.TEXT, pad=TEXT_PAD)
            py += line_h

        if show_spl:
            line = pygame.Rect(body.x, py, body.w, 20)
            blit_in(self.screen, self.font, f"SPL:   {self.game.shop_power_level}", line, self.TEXT, pad=TEXT_PAD)
            blit_in(self.screen, self.font_s, f"XP: {self.game.xp}/{self.game.xp_to_next}", line, self.TEXT, align="right", pad=TEXT_PAD)
            py += 20
            xp_ratio = self.game.xp / self.game.xp_to_next if self.game.xp_to_next > 0 else 0
            bar_width, bar_h = body.w, 10
            pygame.draw.rect(self.screen, self.HP_BG, (body.x, py + 2, bar_width, bar_h))
            pygame.draw.rect(self.screen, (100, 255, 100), (body.x, py + 2, int(bar_width * min(1.0, xp_ratio)), bar_h))
            pygame.draw.rect(self.screen, self.TEXT, (body.x, py + 2, bar_width, bar_h), 1)

        play_rect, next_rect, auto_rect = L.panel_control_rects(show_spl=L.show_spl(self.game))
        self._hud_button(play_rect, self.PANEL_BTN, "Esc menu")
        self._hud_button(next_rect, self.PANEL_BTN, "Next Wave")
        col_auto = self.PANEL_BTN_SEL if self.game.auto_mode else self.PANEL_BTN
        self._hud_button(auto_rect, col_auto, "Auto " + ("ON" if self.game.auto_mode else "OFF"))

        show_spl = L.show_spl(self.game)
        radius_on = bool(getattr(self.game, "show_tower_radius", False))
        self._hud_chip(L.radius_toggle_rect(show_spl=show_spl), "Show tower radius", on=radius_on)
        speed = float(getattr(self.game, "sim_speed", 1.0) or 1.0)
        for label, rect, choice in zip(("0.5x", "1x", "1.5x"), L.speed_button_rects(show_spl=show_spl), (0.5, 1.0, 1.5)):
            self._hud_chip(rect, label, on=abs(speed - choice) < 0.01)

        if not L.inspector_covers_guide():
            self._draw_round_guide()

    def _draw_round_guide(self):
        """Scout strip: Sort identity first, then upcoming waves."""
        L = self.layout
        rect = L.round_guide_rect(show_spl=L.show_spl(self.game))
        draw_box(self.screen, rect, (22, 24, 32), border=BORDER_COLOR, width=BORDER, radius=RADIUS)

        preview = None
        if hasattr(self.game, "wave_manager") and self.game.wave_manager:
            preview = self.game.wave_manager.preview_upcoming()
        if not preview:
            return

        inner = inset(rect, TEXT_PAD)
        x, y = inner.x, inner.y
        max_w = inner.w
        hint = preview.get("directive_hint") or "???"
        name_col = (160, 165, 180) if hint == "???" else (140, 200, 160)
        blit_wrapped(self.screen, self.font_s, str(hint), pygame.Rect(x, y, max_w, 28), name_col, pad=0, max_lines=2)
        y += 28
        blurb = preview.get("directive_blurb") or ""
        if blurb:
            blit_wrapped(self.screen, self.font_s, blurb, pygame.Rect(x, y, max_w, 42), (160, 165, 180), pad=0, max_lines=3)
            y += 42

        mods = preview.get("modifier_labels") or []
        if mods and y <= rect.bottom - 12:
            mod_txt = "+" + " · ".join(m.split()[0] for m in mods)
            blit_in(self.screen, self.font_s, mod_txt, pygame.Rect(x, y, max_w, 14), (180, 160, 220), pad=0)
            y += 13

        tell_col = (220, 150, 120)
        tell = preview.get("adaptation_tell") or ""
        if tell:
            y = self._draw_guide_tell(x, y, max_w, tell, tell_col, rect)
        if "adaptation_tell_next" in preview:
            nxt = preview.get("adaptation_tell_next") or ""
            # The strip has no room for two full tells, so Next keeps the Assimilator half.
            brief = nxt.split(" · Others:")[0]
            next_line = "Next: no adapt" if not nxt else "Next: same" if nxt == tell else f"Next: {brief}"
            y = self._draw_guide_tell(x, y, max_w, next_line, tell_col, rect)

        for i, entry in enumerate(preview.get("waves", [])[:3]):
            stamp = L.GUIDE_NEXT_STAMP if i == 0 else L.GUIDE_PIP_STAMP
            row_h = stamp + 16 if i == 0 else stamp + 2
            if y + row_h > rect.bottom - 26:
                break
            wnum = entry.get("wave", "?")
            count = entry.get("count", 0)
            prefix = "E" if entry.get("kind") == "event" else "W"
            line = f"{prefix}{wnum} {count}"
            if entry.get("loot"):
                line += " *"
            names = ordered_composition_names(entry.get("composition") or {})
            show = bool(entry.get("show_types") and names)
            if i == 0:
                blit_in(self.screen, self.font_s, line, pygame.Rect(x, y, max_w, 14), self.TEXT, pad=0)
                y += 13
                if show:
                    for tname, sr in zip(names, L.guide_stamp_rects(rect, y, len(names), stamp)):
                        blit_glyph(self.screen, tname, sr, pad=0, valign="center")
                else:
                    fog = self.font_s.render("???", True, (140, 145, 160))
                    self.screen.blit(fog, (x, y + 4))
                y += stamp + 2
            else:
                blit_in(self.screen, self.font_s, line, pygame.Rect(x, y, 40, 14), self.TEXT, pad=0)
                if show:
                    for tname, sr in zip(names, L.guide_stamp_rects(rect, y, len(names), stamp, x0=x + 40)):
                        blit_glyph(self.screen, tname, sr, pad=0, valign="center")
                else:
                    self.screen.blit(self.font_s.render("???", True, (140, 145, 160)), (x + 40, y))
                y += row_h

        if y > rect.bottom - 26:
            return
        loot = preview.get("loot") or {}
        loot_waves = loot.get("waves", 0)
        loot_kind = loot.get("kind", "mini_boss")
        loot_name = "Boss" if loot_kind == "boss" else "Mini"
        loot_txt = f"{loot_name} now" if loot_waves == 0 else f"{loot_name} in {loot_waves}"
        if preview.get("bag_pressure"):
            loot_txt += " · bag full"
        elif preview.get("loot_misses"):
            loot_txt += f" · miss {preview['loot_misses']}"
        tier_label = preview.get("tier_label", "Contact")
        intel = preview.get("intel", 0)
        intel_max = max(1, preview.get("intel_max", 100))
        conf_pct = int(round(100 * preview.get("confidence", 0)))
        scout = f"{tier_label} {intel}/{intel_max} {conf_pct}%  {loot_txt}"
        if preview.get("egrem_noise"):
            scout += " · noise"
        blit_wrapped(self.screen, self.font_s, scout, pygame.Rect(x, y, max_w, 32), (160, 170, 190), pad=0, max_lines=2)
        y += 32
        bar_w, bar_h = rect.w - 12, 5
        pygame.draw.rect(self.screen, self.HP_BG, (x, y, bar_w, bar_h))
        fill = int(bar_w * min(1.0, intel / intel_max))
        pygame.draw.rect(self.screen, (80, 180, 220), (x, y, fill, bar_h))
        pygame.draw.rect(self.screen, self.TEXT, (x, y, bar_w, bar_h), 1)

    def _draw_guide_tell(self, x, y, max_w, text, color, rect):
        """Wrap the adaptation tell in Round Guide. Returns the y after the last line."""
        # A line shorter than the glyphs makes blit_wrapped drop the last line.
        line_h = max(13, self.font_s.get_height())
        max_lines = 7
        lines = wrap_lines(self.font_s, text, max_w, max_lines=max_lines)
        if not lines:
            return y
        block_h = line_h * len(lines)
        if y + block_h > rect.bottom - 26:
            return y
        blit_wrapped(
            self.screen,
            self.font_s,
            text,
            pygame.Rect(x, y, max_w, block_h),
            color,
            pad=0,
            line_h=line_h,
            max_lines=max_lines,
        )
        return y + block_h

    def _blit_wrapped(self, text, font, color, x, y, max_width, line_h=13, max_lines=2):
        for line in wrap_lines(font, text, max_width, max_lines=max_lines):
            self.screen.blit(font.render(line, True, color), (x, y))
            y += line_h
        return y

    def _draw_inspector(self):
        """Single inspector panel: tower | enemy | stats tabs."""
        mode = self.game.inspector_mode
        if mode is None:
            return

        L = self.layout
        outer = L.inspector_rect()
        tabs = L.inspector_tab_rects()
        content = L.inspector_content_rect()
        close_r = L.inspector_close_rect()

        self._hud_panel(outer, (28, 28, 40), accent=(80, 110, 150))

        for name, tab in tabs.items():
            active = mode == name
            label = {"tower": "Tower", "enemy": "Enemy", "stats": "Stats"}[name]
            draw_box(self.screen, tab, self.PANEL_BTN_SEL if active else self.PANEL_BTN, border=self.TEXT, width=BORDER, radius=6)
            blit_in(self.screen, self.font_s, label, tab, self.TEXT, align="center", valign="middle", pad=4)

        if mode == "tower":
            self._draw_inspector_tower(content)
        elif mode == "enemy":
            self._draw_inspector_enemy(content)
        else:
            self._draw_inspector_stats(content)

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
            (f"{inspector_job(t)} · D:{t.dmg} R:{listed_range(tower=t)} FR:{t.fire_rate}", (170, 200, 230), None),
        ]
        scan = t.fire_type == "Scan"
        if scan:
            from core.scanner import inspector_lines as scan_lines
            entries[1] = (f"{inspector_job(t)} · R:{listed_range(tower=t)} · no damage", (170, 200, 230), None)
            entries.extend((line, (255, 140, 140), None) for line in scan_lines(t))
        snipe = t.fire_type == "Overwatch"
        if snipe:
            from core.sniper import inspector_lines as snipe_lines
            entries[1] = (f"{inspector_job(t)} · D:{t.dmg} R:{listed_range(tower=t)}", (170, 200, 230), None)
            entries.extend((line, (255, 215, 110), None) for line in snipe_lines(t))
        cap_col = (180, 180, 200) if len(t.upgrades) < t.UPGRADE_CAPACITY else (255, 150, 150)
        entries.append((f"Upgrades {len(t.upgrades)}/{t.UPGRADE_CAPACITY}", cap_col, None))
        for uid in t.upgrades:
            name = UPGRADE_DEFS.get(uid, {}).get("name", uid)
            entries.append((f"+ {name}", (220, 180, 255), uid))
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
            latch_txt, latch_col = "Latch vulnerable", (180, 180, 190)
        entries.append((latch_txt, latch_col, None))
        if mtype == "egrem":
            from core.swarm_spawn import inspector_lines
            entries.extend((line, (180, 220, 160), None) for line in inspector_lines(t))
        from core.latch_view import tower_latch_lines, tower_latch_state
        for line in tower_latch_lines(tower_latch_state(self.game, t)):
            entries.append((line, (230, 140, 255) if "soak" in line.lower() else (200, 210, 230), None))
        if not t.upgrades:
            entries.append((INSPECTOR_UPGRADE_HINT, (160, 160, 180), None))
        return entries

    def _tower_inspector_layout(self, t):
        """Wrapped rows relative to the text area, plus their total height."""
        area = self.layout.inspector_tower_text_rect(t)
        line_h = max(16, self.font_s.get_height())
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
        return [(rect.move(0, area.y - scroll), text, color, uid) for rect, text, color, uid in rows]

    def _draw_scrollbar(self, area, total, scroll):
        if total <= area.h or area.h <= 0:
            return
        track = pygame.Rect(area.right - 4, area.y, 4, area.h)
        pygame.draw.rect(self.screen, (50, 52, 68), track, border_radius=2)
        thumb_h = max(16, area.h * area.h // total)
        offset = (area.h - thumb_h) * scroll // max(1, total - area.h)
        pygame.draw.rect(self.screen, (130, 140, 170), (track.x, track.y + offset, 4, thumb_h), border_radius=2)

    def _draw_inspector_tower(self, content):
        t = self.game.inspector_tower
        if t is None:
            blit_in(self.screen, self.font_s, "Select a tower", pygame.Rect(content.x, content.y, content.w, 16), (160, 160, 180), pad=0)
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
                draw_box(self.screen, r, col, border=self.TEXT, width=BORDER, radius=6)
                blit_in(self.screen, self.font_s, TARGET_LABELS[mode], r, self.TEXT, align="center", valign="middle", pad=4)

        sell_r, _ = self.layout.inspector_sell_close_rects()
        self._hud_button(sell_r, (120, 80, 80), "Sell")

    def _draw_inspector_enemy(self, content):
        e = self.game.inspector_enemy
        if e is None or not getattr(e, "alive", False):
            blit_in(self.screen, self.font_s, "Select an enemy", pygame.Rect(content.x, content.y, content.w, 16), (160, 160, 180), pad=0)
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

    def _draw_inspector_stats(self, content):
        """Top towers by damage, each with an icon and a share bar."""
        self.game.inspector_scroll = max(0, min(self.tower_stats_max_scroll(), self.game.inspector_scroll))
        snap = damage_snapshot(self.game)
        muted = (160, 160, 180)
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
                pygame.draw.rect(self.screen, (20, 70, 90), rect, border_radius=4)
                pygame.draw.rect(self.screen, HIGHLIGHT, rect, 1, border_radius=4)
            elif body.collidepoint(mouse) and rect.collidepoint(mouse):
                pygame.draw.rect(self.screen, (44, 46, 64), rect, border_radius=4)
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
            dps = self.font_s.render(f"{compact(row['dps'])}/s", True, (170, 200, 230))
            self.screen.blit(dps, (rect.right - 44 - dps.get_width(), rect.y + 1))
            track = pygame.Rect(x, rect.y + 19, rect.right - 4 - x, 6)
            pygame.draw.rect(self.screen, (50, 52, 68), track, border_radius=3)
            fill = int(round(track.w * row["share"]))
            if row["damage"] > 0:
                bar = pygame.Rect(track.x, track.y, max(3, fill), track.h)
                parents = hybrid_parents(t)
                if parents:
                    top, bottom = (self.tower_colors.get(p, bar_color) for p in parents)
                    pygame.draw.rect(self.screen, top, (bar.x, bar.y, bar.w, 3))
                    pygame.draw.rect(self.screen, bottom, (bar.x, bar.y + 3, bar.w, 3))
                else:
                    pygame.draw.rect(self.screen, bar_color, bar, border_radius=3)
        self.screen.set_clip(prev_clip)
        self._draw_scrollbar(body, len(snap["rows"]) * self.DAMAGE_ROW_H, self.game.inspector_scroll)

    def _draw_grid(self):
        """Draw the game grid."""
        for x in range(self.game.width + 1):
            sx1, sy1 = self.world_to_screen(x, 0)
            sx2, sy2 = self.world_to_screen(x, self.game.height)
            pygame.draw.line(self.screen, self.GRID, (sx1, sy1), (sx2, sy2), max(1, int(self.zoom_level)))
        for y in range(self.game.height + 1):
            sx1, sy1 = self.world_to_screen(0, y)
            sx2, sy2 = self.world_to_screen(self.game.width, y)
            pygame.draw.line(self.screen, self.GRID, (sx1, sy1), (sx2, sy2), max(1, int(self.zoom_level)))

        # Render grid cells
        for y in range(self.game.height):
            for x in range(self.game.width):
                cell_content = self.game.grid[y][x]
                if cell_content == 'P':
                    sx, sy = self.world_to_screen(x, y)
                    cell_rect = pygame.Rect(sx + 1, sy + 1, self.TILE * self.zoom_level - 2, self.TILE * self.zoom_level - 2)
                    pygame.draw.rect(self.screen, (120, 80, 40), cell_rect)

                    cell_pos = (x, y)
                    path_index = None
                    for i, path_pos in enumerate(self.game.path):
                        if path_pos == cell_pos:
                            path_index = i
                            break

                    if path_index is not None:
                        prev_pos = self.game.path[path_index - 1] if path_index > 0 else None
                        next_pos = self.game.path[path_index + 1] if path_index < len(self.game.path) - 1 else None

                        center_x = sx + (self.TILE * self.zoom_level) // 2
                        center_y = sy + (self.TILE * self.zoom_level) // 2
                        path_width = max(2, int(8 * self.zoom_level))

                        if prev_pos:
                            dx = prev_pos[0] - cell_pos[0]
                            dy = prev_pos[1] - cell_pos[1]
                            if dx > 0:
                                start_x, start_y = center_x + (self.TILE * self.zoom_level) // 2, center_y
                            elif dx < 0:
                                start_x, start_y = center_x - (self.TILE * self.zoom_level) // 2, center_y
                            elif dy > 0:
                                start_x, start_y = center_x, center_y + (self.TILE * self.zoom_level) // 2
                            elif dy < 0:
                                start_x, start_y = center_x, center_y - (self.TILE * self.zoom_level) // 2
                            else:
                                start_x, start_y = center_x, center_y
                            pygame.draw.line(self.screen, (160, 82, 45), (center_x, center_y), (start_x, start_y), path_width)

                        if next_pos:
                            dx = next_pos[0] - cell_pos[0]
                            dy = next_pos[1] - cell_pos[1]
                            if dx > 0:
                                end_x, end_y = center_x + (self.TILE * self.zoom_level) // 2, center_y
                            elif dx < 0:
                                end_x, end_y = center_x - (self.TILE * self.zoom_level) // 2, center_y
                            elif dy > 0:
                                end_x, end_y = center_x, center_y + (self.TILE * self.zoom_level) // 2
                            elif dy < 0:
                                end_x, end_y = center_x, center_y - (self.TILE * self.zoom_level) // 2
                            else:
                                end_x, end_y = center_x, center_y
                            pygame.draw.line(self.screen, (160, 82, 45), (center_x, center_y), (end_x, end_y), path_width)

                elif cell_content == 'X':
                    sx, sy = self.world_to_screen(x, y)
                    cell_rect = pygame.Rect(sx + 1, sy + 1, self.TILE * self.zoom_level - 2, self.TILE * self.zoom_level - 2)
                    pygame.draw.rect(self.screen, (128, 128, 128), cell_rect)

        # Connecting lines
        for i in range(len(self.game.path) - 1):
            x1, y1 = self.game.path[i]
            x2, y2 = self.game.path[i+1]
            sx1, sy1 = self.world_to_screen(x1, y1)
            sx2, sy2 = self.world_to_screen(x2, y2)
            pygame.draw.line(self.screen, (120, 60, 30),
                           self._tile_center(x1, y1),
                           self._tile_center(x2, y2),
                           max(2, int(6 * self.zoom_level)))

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

    def _draw_hit_tiles(self, tiles, fill, border, width=2):
        for gx, gy in tiles:
            if not (0 <= gx < self.game.width and 0 <= gy < self.game.height):
                continue
            rect = self._tile_rect(gx, gy)
            layer = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
            layer.fill(fill)
            self.screen.blit(layer, rect.topleft)
            pygame.draw.rect(self.screen, border[:3], rect, max(1, int(width * self.zoom_level)))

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
        self._draw_hit_tiles(tiles, fill, border, width=2 if strong else 1)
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
        if my < self.grid_y or mx >= self.GRID_W:
            return None
        gx, gy = self.screen_to_world(mx, my)
        gx, gy = int(gx), int(gy)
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
            if my >= self.grid_y and mx < self.GRID_W:
                gx, gy = self.screen_to_world(mx, my)
                gx, gy = int(gx), int(gy)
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
        ramp = max(1, int(getattr(tower, "last_shot_ramp", 1) or 1))
        if getattr(tower, "beam_targets", None):
            ramp = max(ramp, next(iter(tower.beam_targets.values()))[1])
        fade = 255 if getattr(tower, "beam_targets", None) else max(40, 255 - age * 14)
        width = max(2, int((2 + min(ramp, 10)) * self.zoom_level))
        col = (*self.tower_colors.get(tower.base_type, (70, 130, 255)), fade)
        pygame.draw.line(self.screen, col[:3], (tx, ty), (exx, eyy), width)
        pygame.draw.circle(self.screen, col[:3], (int(exx), int(eyy)), max(4, width + 2), 2)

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
        """Draw enemies as virus glyphs with optional nameplates / health bars."""
        show_bars = bool(HUD_CONFIG.get("enemy_health_bars", True))
        show_names = bool(HUD_CONFIG.get("enemy_names", True))
        for e in self.game.enemies:
            pos = e.get_position()
            if not pos:
                continue
            ex, ey = pos
            c = self._tile_center(ex, ey)
            accent = self.enemy_accents.get(getattr(e, "enemy_type", None), (0, 180, 0))
            egrem = bool(getattr(e, "is_egrem_spawned", False))
            if egrem:
                accent = (80, 255, 80)
            size = max(14, int(26 * self.zoom_level))
            stamp = pygame.Rect(int(c[0] - size / 2), int(c[1] - size / 2), size, size)
            blit_glyph(self.screen, getattr(e, "enemy_type", "Drone"), stamp, pad=0, valign="center")
            if egrem:
                pygame.draw.circle(self.screen, accent, (int(c[0]), int(c[1])), max(7, size // 2), max(1, int(2 * self.zoom_level)))

            if getattr(e, "attuned", False):
                self._draw_shield_ring(e, c, size)

            z = self.zoom_level
            radius = size // 2
            bar_w = max(12, int(36 * z))
            bar_h = max(3, int(5 * z))
            bar_x = int(c[0] - bar_w / 2)
            bar_y = int(c[1] - radius - 10 * z)
            if show_names:
                label = str(getattr(e, "display_name", None) or getattr(e, "enemy_type", "?"))
                name_w = max(int(56 * z), self.font_s.size(label)[0] + 8)
                name_rect = pygame.Rect(int(c[0] - name_w / 2), bar_y - 14, name_w, 14)
                blit_in(self.screen, self.font_s, label, name_rect, accent, align="center", pad=0)
            if show_bars:
                max_hp = max(1, getattr(e, "max_health", 1))
                ratio = max(0.0, min(1.0, e.health / max_hp))
                pygame.draw.rect(self.screen, (12, 12, 16), (bar_x - 1, bar_y - 1, bar_w + 2, bar_h + 2))
                pygame.draw.rect(self.screen, self.HP_BG, (bar_x, bar_y, bar_w, bar_h))
                fill = (220, 70, 70) if ratio < 0.3 else (220, 180, 60) if ratio < 0.6 else self.HP_FILL
                pygame.draw.rect(self.screen, fill, (bar_x, bar_y, int(bar_w * ratio), bar_h))
            self._draw_debuff_marks(e, c, size)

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
            pos = (sx + 12 * z, sy - 8 * z)
            self.swarm_fx.add_damage_number(pos, slot["dmg"], kill=slot["kill"], weak=slot["weak"] * 2 > slot["dmg"])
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
        max_w = max(80, self.GRID_W - 48)
        for i, text in enumerate(lines):
            color = (100, 255, 140) if i == 0 else (200, 180, 255)
            shown = text
            txt = self.font.render(shown, True, color)
            if txt.get_width() > max_w:
                shown = ellipsize(self.font, text, max_w)
                txt = self.font.render(shown, True, color)
            tw, th = txt.get_size()
            box = pygame.Rect(self.GRID_W // 2 - tw // 2 - 16, y - 6, tw + 32, th + 12)
            draw_box(self.screen, box, (8, 10, 16), border=(60, 80, 70), width=BORDER, radius=8)
            self.screen.blit(txt, (box.x + 16, y))
            y += th + 14

    def _draw_milestone_draft(self):
        """Modal 1-of-3 milestone reward. No skip and no reroll."""
        if not draft_is_open(self.game) or self.game.game_over:
            return
        L = self.layout
        dim = pygame.Surface((L.WIDTH, L.HEIGHT), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        self.screen.blit(dim, (0, 0))
        panel = L.draft_panel_rect()
        draft = self.game.milestone_draft or {}
        kind = "Boss" if draft.get("kind") == "boss" else "Mini-boss"
        wave = draft.get("wave", "")
        self._hud_panel(panel, (16, 16, 24), f"{kind} draft  ·  Wave {wave}  ·  pick 1", accent=(140, 90, 190))
        offers = list(draft.get("offers") or [])
        for i, item in enumerate(offers):
            r = L.draft_card_rect(i)
            tag_acc = (70, 130, 170) if isinstance(item, dict) else (140, 90, 190)
            self._hud_card(r, self.CARD_BG, selected=False, empty=False, accent=tag_acc)
            inner = inset(r, CARD_PAD + 2)
            tag_h = min(18, max(12, inner.h // 5))
            tag = "TILE" if isinstance(item, dict) else "UPG"
            tag_col = (40, 70, 90) if isinstance(item, dict) else (70, 50, 90)
            pygame.draw.rect(self.screen, tag_col, (inner.x, inner.y, inner.w, tag_h), border_radius=3)
            blit_in(self.screen, self.font_s, f"{i + 1}  {tag}", pygame.Rect(inner.x, inner.y, inner.w, tag_h), (220, 220, 240), pad=CARD_PAD)
            label = offer_label(item)
            if getattr(self.game, "draft_traits", False) and isinstance(item, str):
                from data.upgrades import UPGRADE_DEFS
                traits = (UPGRADE_DEFS.get(item) or {}).get("traits") or []
                if traits:
                    label = f"{label} · {', '.join(traits)}"
            name_rect = pygame.Rect(inner.x, inner.y + tag_h + 6, inner.w, max(18, inner.bottom - inner.y - tag_h - 8))
            blit_wrapped(
                self.screen,
                getattr(self, "font_title", self.font_s),
                label,
                name_rect,
                self.TEXT,
                pad=4,
                max_lines=3,
            )

    def _draw_game_over(self):
        """Draw run-over overlay (defeat / victory / forfeit)."""
        if not self.game.game_over:
            return

        reason = getattr(self.game, "run_over_reason", None) or "defeat"
        titles = {
            "defeat": ("RUN FAILED", (255, 80, 80)),
            "victory": ("SORT COMPLETE", (100, 255, 140)),
            "forfeit": ("RUN FORFEIT", (255, 180, 80)),
        }
        title, color = titles.get(reason, titles["defeat"])

        o = pygame.Surface((self.WIDTH, self.HEIGHT))
        o.set_alpha(180)
        o.fill((0, 0, 0))
        self.screen.blit(o, (0, 0))
        txt = self.font_over.render(title, True, color)
        self.screen.blit(txt, txt.get_rect(center=(self.WIDTH//2, self.HEIGHT//2 - 60)))
        s = self.font.render(f"Wave {self.game.final_wave}   Gold {self.game.final_gold}", True, self.TEXT)
        self.screen.blit(s, s.get_rect(center=(self.WIDTH//2, self.HEIGHT//2)))
        r = self.font.render("Click anywhere to return to run select", True, self.TEXT)
        self.screen.blit(r, r.get_rect(center=(self.WIDTH//2, self.HEIGHT//2 + 60)))

    def _draw_camera_info(self):
        """Draw camera info in top-right."""
        if not self.game.game_over:
            camera_info = f"Zoom: {self.zoom_level:.1f}x | Camera: ({self.camera_x:.0f}, {self.camera_y:.0f})"
            info_surf = self.font_s.render(camera_info, True, self.TEXT)
            self.screen.blit(info_surf, (self.WIDTH - info_surf.get_width() - 10, 10))