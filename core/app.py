"""
App screen stack: MainMenu → RunSelect → InRun, plus Esc PauseMenu overlay.

Game is constructed only on New Run. Menus work without a Game instance.
"""
from __future__ import annotations

import pygame

from config import play_rules, wave_is_live
from core.bindings import ACTION_META, BindingsStore, default_bindings_path
from core.display import SIZE_CHOICES, DisplayStore, default_display_path, desktop_size, resolve_mode
from core.checkpoint import restore_run, snapshot_run
from core.collective import (
    apply_to_run,
    shop_offerings,
    try_buy as collective_buy,
    CURRENCY,
    compile_offer_count,
    ensure_shop,
)
from core.save import MemorySaveStore, RunCheckpoint, default_profiles_path
from ui.chrome import BORDER, RADIUS, draw_box
from ui.devtools import DevToolsPanel
from ui.flex import GAP, PAD, center_box, fit_stack, grid, header_and_body, inset, row, stack
from ui.text import blit_in, blit_wrapped

SCREEN_MAIN = "main_menu"
SCREEN_RUN_SELECT = "run_select"
SCREEN_IN_RUN = "in_run"

MENU_W, MENU_H = 1280, 800
BG = (10, 10, 15)
PANEL = (28, 28, 40)
TEXT = (220, 220, 220)
ACCENT = (90, 120, 180)
DISABLED = (70, 70, 80)


class App:
    def __init__(self, web_mode=False, minimal_mode=False, headless=False):
        self.web_mode = web_mode
        self.minimal_mode = minimal_mode
        self.headless = headless
        self.screen_id = SCREEN_MAIN
        self.slot = 0
        self.game = None
        self.renderer = None
        self.handler = None
        self.pause_open = False
        self.running = True
        self.devtools = DevToolsPanel()
        self.collective_open = False
        self.collective_status = ""
        self.sort_offer_open = False
        self.sort_offer = None
        self.compile_rerolls_left = 0
        self.settings_open = False
        self.settings_listening = None
        self.settings_status = ""
        self.save_store = MemorySaveStore(path=None if headless else default_profiles_path())
        self.bindings = BindingsStore(path=None if headless else default_bindings_path())
        self.display = DisplayStore(path=None if headless else default_display_path())
        self._desktop_size = None
        self._menu_font = None
        self._menu_font_s = None
        self._menu_surface = None
        if not headless:
            self._ensure_menu_display()

    @property
    def screen(self):
        """Alias used by tests / call sites."""
        return self.screen_id

    def _read_desktop_size(self):
        if self._desktop_size:
            return self._desktop_size
        self._desktop_size = desktop_size((MENU_W, MENU_H))
        return self._desktop_size

    def _fit_menu_size(self):
        size, _flags = resolve_mode(
            fullscreen=self.display.fullscreen,
            size=self.display.size,
            desktop=self._read_desktop_size(),
            web_mode=self.web_mode,
        )
        return size or (MENU_W, MENU_H)

    def _ensure_menu_display(self):
        size, flags = resolve_mode(
            fullscreen=self.display.fullscreen,
            size=self.display.size,
            desktop=self._read_desktop_size(),
            web_mode=self.web_mode,
        )
        self._menu_surface = pygame.display.set_mode(size or (MENU_W, MENU_H), flags)
        pygame.display.set_caption("Tower Defense 3: Borg Assimilation")
        try:
            self._menu_font = pygame.font.SysFont("consolas", 28)
            self._menu_font_s = pygame.font.SysFont("consolas", 16)
        except Exception:
            self._menu_font = pygame.font.Font(None, 28)
            self._menu_font_s = pygame.font.Font(None, 16)

    def apply_display(self):
        """Recreate the window from the saved mode and refit the live layout."""
        self.display.apply_active()
        if self.headless:
            return
        size, flags = resolve_mode(
            fullscreen=self.display.fullscreen,
            size=self.display.size,
            desktop=self._read_desktop_size(),
            web_mode=self.web_mode,
        )
        surf = pygame.display.set_mode(size or (MENU_W, MENU_H), flags)
        pygame.display.set_caption("Tower Defense 3: Borg Assimilation")
        if self.screen_id == SCREEN_IN_RUN and self.renderer is not None:
            self.renderer.screen = surf
            self.renderer._display_flags = flags
            self.renderer.layout.refresh(self.game, viewport=surf.get_size())
            self.renderer._sync_layout()
            self._menu_surface = None
        else:
            self._menu_surface = surf

    def _fonts(self):
        if self._menu_font is None:
            self._menu_font = pygame.font.Font(None, 28)
            self._menu_font_s = pygame.font.Font(None, 16)
        return self._menu_font, self._menu_font_s

    # --- transitions ---
    def select_slot(self, slot: int):
        if slot < 0 or slot > 2:
            return
        self.slot = slot
        self.screen_id = SCREEN_RUN_SELECT
        self.pause_open = False

    def back_to_main(self):
        self.screen_id = SCREEN_MAIN
        self.pause_open = False
        self.collective_open = False
        self.sort_offer_open = False
        self.sort_offer = None
        self.close_settings()
        self.game = None
        self.renderer = None
        self.handler = None
        if not self.headless:
            self._ensure_menu_display()

    def new_run(self, run_setup=None):
        from core.game import Game
        from ui.renderer import Renderer
        from ui.events import EventHandler

        self.game = Game(web_mode=self.web_mode, minimal_mode=self.minimal_mode, run_setup=run_setup)
        apply_to_run(self.game, self.save_store.profile(self.slot).unlock_ids)
        self.game.run_over_reason = None
        self.game.on_wave_cleared = self.on_wave_cleared
        self.game.on_run_over = self.on_run_over
        self.save_store.clear_checkpoint(self.slot)
        self.pause_open = False
        self.collective_open = False
        self.sort_offer_open = False
        self.sort_offer = None
        self.close_settings()
        self.screen_id = SCREEN_IN_RUN
        self._sort_identity_toast()
        if self.headless:
            self.renderer = None
            self.handler = None
            return
        self.renderer = Renderer(self.game)
        self.handler = EventHandler(self.game, self.renderer, app=self)

    def _sort_identity_toast(self):
        """Compile identity toast. Continue does not call this."""
        from core.run_setup import DIRECTIVE_BLURBS

        game = self.game
        setup = getattr(game, "run_setup", None)
        if game is None or setup is None or setup.directive_hidden:
            return
        blurb = DIRECTIVE_BLURBS.get(setup.directive_name, "")
        label = getattr(setup, "directive_label", None) or setup.directive_name
        game.reward_toast_text = f"{label}  ·  {blurb}" if blurb else str(label)
        game.reward_toast_until = 360

    def open_sort_offer(self):
        from config import SORT_CONFIG
        from core.run_setup import SortOffer

        # Dev Tools force skips the pick so harnesses still one-click into a run.
        if SORT_CONFIG.get("force_directive") is not None:
            self.new_run()
            return
        seed = SORT_CONFIG.get("seed")
        ids = list(self.save_store.profile(self.slot).unlock_ids or [])
        self.sort_offer = SortOffer.roll(
            seed,
            offer_count=compile_offer_count(ids),
            include_power_sort="safe_seat" in ids,
        )
        self.compile_rerolls_left = 1 if "compile_reroll" in ids else 0
        self.sort_offer_open = True
        self.collective_open = False
        self.devtools.close()

    def confirm_sort_offer(self):
        if self.sort_offer is None:
            return
        setup = self.sort_offer.to_run_setup()
        self.new_run(run_setup=setup)

    def reroll_sort_offer(self):
        from core.run_setup import SortOffer
        if self.sort_offer is None:
            self.open_sort_offer()
            return
        if int(getattr(self, "compile_rerolls_left", 0) or 0) <= 0:
            return
        ids = list(self.save_store.profile(self.slot).unlock_ids or [])
        self.compile_rerolls_left -= 1
        self.sort_offer = SortOffer.roll(
            offer_count=compile_offer_count(ids),
            include_power_sort="safe_seat" in ids,
        )

    def continue_run(self):
        ckpt = self.save_store.checkpoints.get(self.slot)
        if ckpt is None:
            return
        from core.game import Game
        from ui.renderer import Renderer
        from ui.events import EventHandler

        self.game = Game(web_mode=self.web_mode, minimal_mode=self.minimal_mode)
        if ckpt.snapshot:
            restore_run(self.game, ckpt.snapshot)
        else:
            self.game.gold = ckpt.gold
            self.game.lives = ckpt.lives
            self.game.intel = ckpt.intel
            self.game.round_num = ckpt.wave_number
        self.game.run_over_reason = None
        self.game.on_wave_cleared = self.on_wave_cleared
        self.game.on_run_over = self.on_run_over
        self.pause_open = False
        self.collective_open = False
        self.sort_offer_open = False
        self.sort_offer = None
        self.close_settings()
        self.screen_id = SCREEN_IN_RUN
        if self.headless:
            self.renderer = None
            self.handler = None
            return
        self.renderer = Renderer(self.game)
        self.handler = EventHandler(self.game, self.renderer, app=self)

    def return_to_run_select(self):
        self.pause_open = False
        self.close_settings()
        self.game = None
        self.renderer = None
        self.handler = None
        self.sort_offer_open = False
        self.sort_offer = None
        self.screen_id = SCREEN_RUN_SELECT
        if not self.headless:
            self._ensure_menu_display()

    def open_pause(self):
        if self.screen_id != SCREEN_IN_RUN or self.game is None:
            return
        if getattr(self.game, "game_over", False):
            return
        self.pause_open = True
        self.game.paused = True

    def close_pause(self):
        self.pause_open = False
        self.close_settings()
        if self.game is not None:
            self.game.paused = False

    def open_settings(self):
        self.settings_open = True
        self.settings_listening = None
        self.settings_status = ""

    def close_settings(self):
        self.settings_open = False
        self.settings_listening = None
        self.settings_status = ""

    def toggle_pause(self):
        if self.pause_open:
            self.close_pause()
        else:
            self.open_pause()

    def forfeit_run(self):
        if self.game is None:
            return
        self.game.run_over_reason = "forfeit"
        self.game.game_over = True
        self.game.final_wave = self.game.round_num
        self.game.final_gold = self.game.gold
        self.pause_open = False
        self.close_settings()
        self.game.paused = True
        self.on_run_over("forfeit")

    def _quit_cleanup(self):
        """Mid-wave quit is a forfeit. Between waves, keep the last WaveClear snapshot."""
        if self.screen_id != SCREEN_IN_RUN or self.game is None or self.game.game_over:
            return
        if wave_is_live(self.game):
            self.forfeit_run()

    def on_wave_cleared(self, cleared_wave: int):
        if self.game is None:
            return
        setup = getattr(self.game, "run_setup", None)
        ckpt = RunCheckpoint(
            slot=self.slot,
            seed=int(getattr(self.game, "run_seed", 0) or 0),
            directive_name=getattr(setup, "directive_name", "") if setup else "",
            modifier_ids=list(getattr(setup, "modifier_ids", []) or []) if setup else [],
            wave_number=cleared_wave + 1,
            gold=self.game.gold,
            lives=self.game.lives,
            intel=int(getattr(self.game, "intel", 0) or 0),
            snapshot=snapshot_run(self.game),
        )
        self.save_store.save_checkpoint(self.slot, ckpt)

    def on_run_over(self, reason: str):
        victory = reason == "victory"
        self.save_store.record_run_over(self.slot, victory=victory)
        if self.game is not None:
            self.game.run_over_reason = reason

    def rules(self):
        return play_rules(self.game, pause_open=self.pause_open)

    # --- loop ---
    def handle_events(self, frame=0):
        if self.headless:
            return
        for event in pygame.event.get():
            self.process_event(event, frame)

    def _action_for_event(self, event):
        if event.type != pygame.KEYDOWN:
            return None
        return self.bindings.action_for_key(event.key)

    def process_event(self, event, frame=0):
        if event.type == pygame.QUIT:
            self._quit_cleanup()
            self.running = False
            if self.handler:
                self.handler.running = False
            return
        if self.settings_open:
            self._handle_settings_event(event)
            return
        action = self._action_for_event(event)
        if self.sort_offer_open and self.screen_id == SCREEN_RUN_SELECT:
            if action in ("cancel", "pause"):
                self.sort_offer_open = False
                return
            if action == "confirm":
                self.confirm_sort_offer()
                return
            if action == "reroll":
                self.reroll_sort_offer()
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._click_sort_offer(event.pos)
            return
        if self.collective_open and self.screen_id == SCREEN_RUN_SELECT:
            if action in ("cancel", "pause"):
                self.collective_open = False
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._click_collective(event.pos)
            return
        if self.devtools.open and self.screen_id != SCREEN_IN_RUN:
            if action in ("cancel", "pause"):
                self.devtools.close()
                return
            self.devtools.handle_event(event, self._menu_size())
            return
        if action == "pause":
            if self.screen_id == SCREEN_IN_RUN and self.game and not self.game.game_over:
                self.toggle_pause()
                return
            if self.screen_id == SCREEN_RUN_SELECT:
                self.back_to_main()
                return
        if self.screen_id == SCREEN_IN_RUN and self.pause_open:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._click_pause_menu(event.pos)
            return
        if self.screen_id != SCREEN_IN_RUN:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.screen_id == SCREEN_MAIN:
                    self._click_main_menu(event.pos)
                elif self.screen_id == SCREEN_RUN_SELECT:
                    self._click_run_select(event.pos)
            return
        # Run-over overlay: App owns the pop back to Run Select. EventHandler
        # must not tear the handler down mid-dispatch (that crashed on .running).
        if self.game and self.game.game_over:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.return_to_run_select()
            return
        if self.handler:
            self.handler.process_event(event, frame)
            if self.handler is not None:
                self.running = self.handler.running

    def update(self, frame=0):
        if self.screen_id != SCREEN_IN_RUN or self.game is None:
            return
        rules = self.rules()
        if rules.sim_tick and not self.game.game_over:
            self.game.current_frame = frame
            self.game.wave_manager.update_wave(frame)

    def draw(self, frame=0):
        if self.headless:
            return
        if self.screen_id == SCREEN_MAIN:
            self._draw_main_menu()
        elif self.screen_id == SCREEN_RUN_SELECT:
            self._draw_run_select()
        elif self.screen_id == SCREEN_IN_RUN and self.renderer:
            self.renderer.draw(frame)
            if self.pause_open:
                self._draw_pause_overlay()
        if self.devtools.open and self.screen_id != SCREEN_IN_RUN:
            self.devtools.draw(self._menu_surface or pygame.display.get_surface())
        elif self.sort_offer_open and self.screen_id == SCREEN_RUN_SELECT:
            self._draw_sort_offer()
        elif self.collective_open and self.screen_id == SCREEN_RUN_SELECT:
            self._draw_collective()
        if self.settings_open:
            self._draw_settings_overlay()

    # --- hitboxes ---
    def _menu_size(self):
        surf = self._menu_surface or pygame.display.get_surface()
        if surf is not None:
            return surf.get_size()
        return (MENU_W, MENU_H)

    def _menu_panel(self, size=None):
        w, h = size or self._menu_size()
        return inset(pygame.Rect(0, 0, w, h), 28)

    def _menu_frame(self, size=None):
        w, h = size or self._menu_size()
        outer = pygame.Rect(0, 0, w, h)
        header, body = header_and_body(outer, header_h=96, pad=36, gap=16)
        footer = pygame.Rect(body.x, body.bottom - 44, body.w, 40)
        content = pygame.Rect(body.x, body.y, body.w, max(40, footer.y - GAP - body.y))
        return header, content, footer

    def devtools_button_rect(self):
        _header, _content, footer = self._menu_frame()
        cells = row(footer, 2, gap=16)
        return cells[1]

    def settings_button_rect(self):
        _header, _content, footer = self._menu_frame()
        cells = row(footer, 2, gap=16)
        return cells[0]

    def collective_button_rect(self):
        _header, content, _footer = self._menu_frame()
        rows = stack(pygame.Rect(content.centerx - 180, content.y, 360, content.h), 4, 48, gap=12)
        return rows[3] if len(rows) > 3 else pygame.Rect(content.centerx - 160, content.bottom - 48, 320, 44)

    def collective_panel_rect(self):
        w, h = self._menu_size()
        return center_box(inset(pygame.Rect(0, 0, w, h), 36), 440, min(h - 80, 520))

    def collective_card_rects(self):
        panel = self.collective_panel_rect()
        _header, body = header_and_body(panel, header_h=72, pad=16, gap=10)
        body.h = max(40, body.h - 36)
        return stack(body, 3, 88, gap=12)

    def collective_status_rect(self):
        panel = self.collective_panel_rect()
        _header, body = header_and_body(panel, header_h=72, pad=16, gap=10)
        return pygame.Rect(body.x, body.bottom - 28, body.w, 24)

    def collective_close_rect(self):
        panel = self.collective_panel_rect()
        header, _body = header_and_body(panel, header_h=36, pad=12, gap=8)
        return pygame.Rect(header.right - 80, header.y, 80, 28)

    def sort_offer_panel_rect(self):
        return self._menu_panel()

    def sort_offer_card_rects(self):
        panel = self.sort_offer_panel_rect()
        _header, body = header_and_body(panel, header_h=88, pad=20, gap=12)
        body.h = max(80, body.h - 44 - GAP)
        n = 3
        if self.sort_offer is not None:
            n = max(1, len(self.sort_offer.directives))
        return row(body, n, gap=16)

    def sort_offer_action_rects(self):
        panel = self.sort_offer_panel_rect()
        _header, body = header_and_body(panel, header_h=88, pad=20, gap=12)
        band = pygame.Rect(body.x, body.bottom - 44, body.w, 44)
        cells = row(band, 3, gap=16)
        return {"compile": cells[0], "reroll": cells[1], "back": cells[2]}

    def slot_rects(self):
        _header, content, _footer = self._menu_frame()
        col = pygame.Rect(content.centerx - 180, content.y, 360, min(220, content.h))
        return stack(col, 3, 56, gap=14)

    def run_select_rects(self):
        _header, content, _footer = self._menu_frame()
        col = pygame.Rect(content.centerx - 180, content.y, 360, min(280, content.h))
        rows = stack(col, 4, 48, gap=12)
        return {"new": rows[0], "continue": rows[1], "back": rows[2], "collective": rows[3] if len(rows) > 3 else rows[-1]}

    def pause_panel_rect(self, size=None):
        w, h = size or (MENU_W, MENU_H)
        if self.renderer and size is None:
            w, h = self.renderer.WIDTH, self.renderer.HEIGHT
        return center_box(pygame.Rect(0, 0, w, h), 440, 280)

    def pause_rects(self, size=None):
        panel = self.pause_panel_rect(size)
        _header, body = header_and_body(panel, header_h=64, pad=16, gap=12)
        rows = fit_stack(body, 3, gap=12, min_h=36, max_h=44)
        return {"resume": rows[0], "forfeit": rows[1], "settings": rows[2]}

    def _settings_size(self):
        if self.screen_id == SCREEN_IN_RUN and self.renderer:
            return (self.renderer.WIDTH, self.renderer.HEIGHT)
        return self._menu_size()

    def settings_panel_rect(self, size=None):
        w, h = size or self._settings_size()
        panel_w = min(640, max(520, w - 48))
        return pygame.Rect(w // 2 - panel_w // 2, 24, panel_w, max(240, h - 48))

    def settings_display_rects(self, size=None):
        panel = self.settings_panel_rect(size)
        _header, body = header_and_body(panel, header_h=56, pad=16, gap=10)
        fullscreen = pygame.Rect(body.x, body.y, body.w, 32)
        chips = grid(pygame.Rect(body.x, fullscreen.bottom + 8, body.w, 68), 2, 2, gap=8)
        sizes = [(size_id, chips[i]) for i, (size_id, _label) in enumerate(SIZE_CHOICES) if i < len(chips)]
        return {"fullscreen": fullscreen, "sizes": sizes}

    def settings_row_rects(self, size=None):
        panel = self.settings_panel_rect(size)
        _header, body = header_and_body(panel, header_h=56, pad=16, gap=10)
        display = self.settings_display_rects(size)
        display_bottom = display["sizes"][-1][1].bottom if display["sizes"] else display["fullscreen"].bottom
        footer_h = 74
        rows_top = display_bottom + 10
        rows_area = pygame.Rect(body.x, rows_top, body.w, max(40, body.bottom - footer_h - GAP - rows_top))
        fitted = fit_stack(rows_area, len(ACTION_META), gap=6, min_h=22, max_h=30)
        rows = [(action, fitted[i]) for i, (action, _label) in enumerate(ACTION_META) if i < len(fitted)]
        return panel, rows

    def settings_action_rects(self, size=None):
        panel = self.settings_panel_rect(size)
        _header, body = header_and_body(panel, header_h=56, pad=16, gap=10)
        band = pygame.Rect(body.x, body.bottom - 40, body.w, 36)
        cells = row(band, 2, gap=16)
        return {"reset": cells[0], "back": cells[1]}

    def _handle_settings_event(self, event):
        if event.type == pygame.KEYDOWN:
            if self.settings_listening:
                from core.bindings import pygame_key_name

                stolen = self.bindings.rebind(self.settings_listening, pygame_key_name(event.key))
                label = self.settings_listening
                self.settings_listening = None
                if stolen:
                    self.settings_status = f"{label} bound — {stolen} unbound"
                else:
                    self.settings_status = f"{label} bound"
                return
            action = self.bindings.action_for_key(event.key)
            if action in ("cancel", "pause"):
                self.close_settings()
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._click_settings(event.pos)

    def _click_settings(self, pos):
        size = self._settings_size()
        actions = self.settings_action_rects(size)
        if actions["back"].collidepoint(pos):
            if self.settings_listening:
                self.settings_listening = None
                self.settings_status = ""
                return
            self.close_settings()
            return
        if actions["reset"].collidepoint(pos):
            self.bindings.reset()
            self.display.reset()
            self.settings_listening = None
            self.settings_status = "Defaults restored"
            self.apply_display()
            return
        display = self.settings_display_rects(size)
        if display["fullscreen"].collidepoint(pos):
            on = self.display.toggle_fullscreen()
            self.settings_listening = None
            self.settings_status = "Fullscreen on" if on else "Windowed"
            self.apply_display()
            return
        for size_id, rect in display["sizes"]:
            if rect.collidepoint(pos):
                self.display.set_size(size_id)
                label = dict(SIZE_CHOICES).get(size_id, size_id)
                self.settings_listening = None
                self.settings_status = f"Windowed {label}"
                self.apply_display()
                return
        _panel, rows = self.settings_row_rects(size)
        for action, rect in rows:
            if rect.collidepoint(pos):
                self.settings_listening = action
                self.settings_status = f"Press a key for {action}"
                return

    def _click_main_menu(self, pos):
        if self.settings_button_rect().collidepoint(pos):
            self.devtools.close()
            self.open_settings()
            return
        if self.devtools_button_rect().collidepoint(pos):
            self.devtools.open_panel()
            return
        for i, r in enumerate(self.slot_rects()):
            if r.collidepoint(pos):
                self.select_slot(i)
                return

    def _click_run_select(self, pos):
        if self.devtools_button_rect().collidepoint(pos):
            self.collective_open = False
            self.devtools.open_panel()
            return
        rs = self.run_select_rects()
        if rs["new"].collidepoint(pos):
            self.open_sort_offer()
        elif rs["continue"].collidepoint(pos):
            self.continue_run()
        elif rs["back"].collidepoint(pos):
            self.back_to_main()
        elif rs["collective"].collidepoint(pos):
            self.devtools.close()
            self.sort_offer_open = False
            self.collective_open = True
            self.collective_status = ""
            ensure_shop(self.save_store.profile(self.slot))
            self.save_store.persist()

    def _click_pause_menu(self, pos):
        size = None
        if self.renderer:
            size = (self.renderer.WIDTH, self.renderer.HEIGHT)
        rs = self.pause_rects(size)
        if rs["resume"].collidepoint(pos):
            self.close_pause()
        elif rs["forfeit"].collidepoint(pos):
            self.forfeit_run()
        elif rs["settings"].collidepoint(pos):
            self.open_settings()
            return

    def _click_sort_offer(self, pos):
        if self.sort_offer is None:
            self.sort_offer_open = False
            return
        actions = self.sort_offer_action_rects()
        if actions["back"].collidepoint(pos):
            self.sort_offer_open = False
            return
        if actions["reroll"].collidepoint(pos):
            self.reroll_sort_offer()
            return
        if actions["compile"].collidepoint(pos):
            self.confirm_sort_offer()
            return
        for i, rect in enumerate(self.sort_offer_card_rects()):
            if i < len(self.sort_offer.directives) and rect.collidepoint(pos):
                self.sort_offer.selected = i
                return

    def _draw_sort_offer(self):
        from core.run_setup import DIRECTIVE_BLURBS, MODIFIER_DEFS
        from core.sort_directives import get_directive

        surf = self._menu_surface or pygame.display.get_surface()
        if surf is None or self.sort_offer is None:
            return
        font, font_s = self._fonts()
        dim = pygame.Surface(surf.get_size())
        dim.set_alpha(210)
        dim.fill((0, 0, 0))
        surf.blit(dim, (0, 0))
        panel = self.sort_offer_panel_rect()
        draw_box(surf, panel, PANEL, border=ACCENT, width=BORDER, radius=RADIUS)
        header, _body = header_and_body(panel, header_h=88, pad=20, gap=12)
        blit_in(surf, font, "SORT DIRECTIVE", pygame.Rect(header.x, header.y, header.w, 32), TEXT, align="center", pad=8)
        mods = [MODIFIER_DEFS[m]["name"] for m in self.sort_offer.modifier_ids if m in MODIFIER_DEFS]
        mod_line = "Modifiers: " + (" · ".join(mods) if mods else "none")
        blit_in(surf, font_s, mod_line, pygame.Rect(header.x, header.y + 32, header.w, 24), ACCENT, align="center", pad=8)
        blit_in(surf, font_s, "Pick one  ·  Compile starts the run", pygame.Rect(header.x, header.y + 56, header.w, 24), DISABLED, align="center", pad=8)
        for i, (name, rect) in enumerate(zip(self.sort_offer.directives, self.sort_offer_card_rects())):
            selected = i == self.sort_offer.selected
            draw_box(
                surf,
                rect,
                (36, 40, 56) if selected else PANEL,
                border=ACCENT if selected else DISABLED,
                width=3 if selected else BORDER,
                radius=RADIUS,
            )
            inner = inset(rect, 14)
            label = get_directive(name).display_name
            blit_in(surf, font_s, label, pygame.Rect(inner.x, inner.y, inner.w, 28), TEXT, align="center", pad=4)
            blurb = DIRECTIVE_BLURBS.get(name, "")
            blit_wrapped(
                surf,
                font_s,
                blurb,
                pygame.Rect(inner.x, inner.y + 36, inner.w, max(24, inner.h - 64)),
                (160, 165, 180),
                pad=4,
                max_lines=5,
            )
            if selected:
                blit_in(surf, font_s, "SELECTED", pygame.Rect(inner.x, inner.bottom - 24, inner.w, 22), ACCENT, align="center", pad=4)
        actions = self.sort_offer_action_rects()
        self._button(surf, actions["compile"], "Compile", font_s, True)
        can_reroll = int(getattr(self, "compile_rerolls_left", 0) or 0) > 0
        self._button(surf, actions["reroll"], "Reroll", font_s, can_reroll)
        self._button(surf, actions["back"], "Back", font_s, True)

    @staticmethod
    def _blit_wrapped(surf, text, font, color, x, y, max_width, line_h=18):
        words = (text or "").split()
        line = ""
        for word in words:
            trial = (line + " " + word).strip()
            if font.size(trial)[0] <= max_width:
                line = trial
            else:
                if line:
                    surf.blit(font.render(line, True, color), (x, y))
                    y += line_h
                line = word
        if line:
            surf.blit(font.render(line, True, color), (x, y))

    def _click_collective(self, pos):
        if self.collective_close_rect().collidepoint(pos):
            self.collective_open = False
            return
        profile = self.save_store.profile(self.slot)
        ensure_shop(profile)
        for i, (card, rect) in enumerate(zip(shop_offerings(profile), self.collective_card_rects())):
            if card and rect.collidepoint(pos):
                self.collective_status = collective_buy(profile, card["id"], slot=i)
                self.save_store.persist()
                return

    def _draw_collective(self):
        surf = self._menu_surface or pygame.display.get_surface()
        if surf is None:
            return
        font, font_s = self._fonts()
        dim = pygame.Surface(surf.get_size())
        dim.set_alpha(210)
        dim.fill((0, 0, 0))
        surf.blit(dim, (0, 0))
        panel = self.collective_panel_rect()
        draw_box(surf, panel, PANEL, border=ACCENT, width=BORDER, radius=RADIUS)
        header, _body = header_and_body(panel, header_h=72, pad=16, gap=10)
        blit_in(surf, font, "COLLECTIVE", pygame.Rect(header.x, header.y, header.w, 32), TEXT, align="center", pad=8)
        profile = self.save_store.profile(self.slot)
        blit_in(
            surf,
            font_s,
            f"{CURRENCY} {profile.dilithium}  ·  next New Run",
            pygame.Rect(header.x, header.y + 32, header.w, 24),
            ACCENT,
            align="center",
            pad=8,
        )
        self._button(surf, self.collective_close_rect(), "Close", font_s, True)
        ensure_shop(profile)
        closed = list(getattr(profile, "shop_closed", None) or [False, False, False])
        for i, (card, rect) in enumerate(zip(shop_offerings(profile), self.collective_card_rects())):
            sold = bool(i < len(closed) and closed[i])
            have = sold
            can = bool(card) and (not sold) and profile.dilithium >= card["cost"]
            draw_box(
                surf,
                rect,
                (36, 42, 32) if sold else PANEL,
                border=(80, 180, 110) if sold else (ACCENT if can else DISABLED),
                width=BORDER,
                radius=RADIUS,
            )
            inner = inset(rect, 12)
            if not card:
                blit_in(surf, font_s, "Empty", inner, DISABLED, align="center", pad=4)
                continue
            blit_in(
                surf,
                font_s,
                card["name"],
                pygame.Rect(inner.x, inner.y, inner.w // 2, 22),
                TEXT,
                pad=4,
            )
            blit_in(
                surf,
                font_s,
                "SOLD" if sold else f"{card['cost']} {CURRENCY}",
                pygame.Rect(inner.centerx, inner.y, inner.w // 2, 22),
                (140, 220, 160) if sold else ACCENT,
                align="right",
                pad=4,
            )
            blit_in(
                surf,
                font_s,
                card["blurb"],
                pygame.Rect(inner.x, inner.y + 26, inner.w, 22),
                (160, 165, 180),
                pad=4,
            )
            blit_in(
                surf,
                font_s,
                "Refreshes after this run" if sold else card["effect"],
                pygame.Rect(inner.x, inner.y + 50, inner.w, 20),
                DISABLED,
                pad=4,
            )
        if self.collective_status:
            blit_in(surf, font_s, self.collective_status, self.collective_status_rect(), TEXT, align="center", pad=8)

    def _draw_main_menu(self):
        surf = self._menu_surface or pygame.display.get_surface()
        if surf is None:
            return
        font, font_s = self._fonts()
        surf.fill(BG)
        header, _content, _footer = self._menu_frame()
        blit_in(surf, font, "BORG ASSIMILATION", pygame.Rect(header.x, header.y, header.w, 40), TEXT, align="center", pad=8)
        blit_in(
            surf,
            font_s,
            "Select save slot  ·  Dev Tools to tune, then play",
            pygame.Rect(header.x, header.y + 44, header.w, 28),
            ACCENT,
            align="center",
            pad=8,
        )
        for i, r in enumerate(self.slot_rects()):
            draw_box(surf, r, PANEL, border=ACCENT, width=BORDER, radius=RADIUS)
            p = self.save_store.profile(i)
            blit_in(surf, font_s, f"Slot {i + 1}  —  runs {p.runs_played}", r, TEXT, align="center", pad=8)
        self._button(surf, self.devtools_button_rect(), "Dev Tools", font_s, True)
        self._button(surf, self.settings_button_rect(), "Settings", font_s, True)

    def _draw_run_select(self):
        surf = self._menu_surface or pygame.display.get_surface()
        if surf is None:
            return
        font, font_s = self._fonts()
        surf.fill(BG)
        header, _content, _footer = self._menu_frame()
        blit_in(surf, font, "RUN SELECT", pygame.Rect(header.x, header.y, header.w, 40), TEXT, align="center", pad=8)
        blit_in(
            surf,
            font_s,
            f"Slot {self.slot + 1}  ·  Sort offer on New Run",
            pygame.Rect(header.x, header.y + 44, header.w, 28),
            ACCENT,
            align="center",
            pad=8,
        )
        rs = self.run_select_rects()
        self._button(surf, rs["new"], "New Run", font_s, True)
        can_cont = self.save_store.has_checkpoint(self.slot)
        ckpt = self.save_store.checkpoints.get(self.slot)
        cont_label = f"Continue  ·  wave {ckpt.wave_number}" if can_cont and ckpt else "Continue (no checkpoint)"
        self._button(surf, rs["continue"], cont_label, font_s, can_cont)
        self._button(surf, rs["back"], "Back", font_s, True)
        p = self.save_store.profile(self.slot)
        self._button(
            surf,
            rs["collective"],
            f"Collective  ·  {p.dilithium} {CURRENCY}",
            font_s,
            True,
        )
        self._button(surf, self.devtools_button_rect(), "Dev Tools", font_s, True)

    def _draw_pause_overlay(self):
        if self.renderer is None:
            return
        screen = self.renderer.screen
        w, h = self.renderer.WIDTH, self.renderer.HEIGHT
        o = pygame.Surface((w, h))
        o.set_alpha(200)
        o.fill((0, 0, 0))
        screen.blit(o, (0, 0))
        font, font_s = self._fonts()
        panel = self.pause_panel_rect((w, h))
        draw_box(screen, panel, PANEL, border=ACCENT, width=BORDER, radius=RADIUS)
        header, _body = header_and_body(panel, header_h=64, pad=16, gap=12)
        blit_in(screen, font, "PAUSED", pygame.Rect(header.x, header.y, header.w, 28), TEXT, align="center", pad=8)
        blit_in(
            screen,
            font_s,
            "Game frozen — no shop, path, or combat",
            pygame.Rect(header.x, header.y + 28, header.w, 24),
            ACCENT,
            align="center",
            pad=8,
        )
        rs = self.pause_rects((w, h))
        self._button(screen, rs["resume"], "Resume", font_s, True)
        self._button(screen, rs["forfeit"], "Forfeit run", font_s, True)
        self._button(screen, rs["settings"], "Settings", font_s, True)

    def _draw_settings_overlay(self):
        if self.headless:
            return
        if self.screen_id == SCREEN_IN_RUN and self.renderer:
            surf = self.renderer.screen
            size = (self.renderer.WIDTH, self.renderer.HEIGHT)
        else:
            surf = self._menu_surface or pygame.display.get_surface()
            size = self._menu_size()
        if surf is None:
            return
        font, font_s = self._fonts()
        w, h = size
        dim = pygame.Surface((w, h))
        dim.set_alpha(210)
        dim.fill((0, 0, 0))
        surf.blit(dim, (0, 0))
        panel, rows = self.settings_row_rects(size)
        draw_box(surf, panel, PANEL, border=ACCENT, width=BORDER, radius=RADIUS)
        header, _body = header_and_body(panel, header_h=56, pad=16, gap=10)
        blit_in(surf, font, "SETTINGS", pygame.Rect(header.x, header.y, header.w, 28), TEXT, align="center", pad=8)
        blit_in(surf, font_s, "Display, then click a row to rebind", pygame.Rect(header.x, header.y + 28, header.w, 22), ACCENT, align="center", pad=8)
        display = self.settings_display_rects(size)
        full_on = bool(self.display.fullscreen)
        draw_box(
            surf,
            display["fullscreen"],
            (36, 40, 56) if full_on else PANEL,
            border=ACCENT if full_on else DISABLED,
            width=BORDER,
            radius=6,
        )
        blit_in(
            surf,
            font_s,
            "Fullscreen ON" if full_on else "Fullscreen OFF",
            display["fullscreen"],
            TEXT,
            align="center",
            pad=8,
        )
        size_labels = dict(SIZE_CHOICES)
        for size_id, rect in display["sizes"]:
            selected = (not full_on) and self.display.size == size_id
            draw_box(
                surf,
                rect,
                (36, 40, 56) if selected else PANEL,
                border=ACCENT if selected else DISABLED,
                width=BORDER,
                radius=6,
            )
            blit_in(surf, font_s, size_labels.get(size_id, size_id), rect, TEXT, align="center", pad=8)
        labels = dict(ACTION_META)
        for action, rect in rows:
            listening = action == self.settings_listening
            draw_box(
                surf,
                rect,
                (36, 40, 56) if listening else PANEL,
                border=ACCENT if listening else DISABLED,
                width=BORDER,
                radius=6,
            )
            bound = self.bindings.key_for(action) or "unbound"
            key_w = 120
            blit_in(
                surf,
                font_s,
                f"{labels.get(action, action)}",
                pygame.Rect(rect.x, rect.y, max(40, rect.w - key_w), rect.h),
                TEXT,
                pad=8,
            )
            blit_in(
                surf,
                font_s,
                bound.upper() if bound else "UNBOUND",
                pygame.Rect(rect.right - key_w, rect.y, key_w, rect.h),
                ACCENT if listening else TEXT,
                align="right",
                pad=8,
            )
        actions = self.settings_action_rects(size)
        self._button(surf, actions["reset"], "Reset defaults", font_s, True)
        self._button(surf, actions["back"], "Back", font_s, True)
        if self.settings_status:
            status = pygame.Rect(panel.x + 16, actions["back"].y - 24, panel.w - 32, 20)
            blit_in(surf, font_s, self.settings_status, status, TEXT, align="center", pad=8)

    @staticmethod
    def _button(surf, rect, label, font, enabled):
        draw_box(
            surf,
            rect,
            PANEL if enabled else (20, 20, 24),
            border=ACCENT if enabled else DISABLED,
            width=BORDER,
            radius=RADIUS,
        )
        blit_in(surf, font, label, rect, TEXT if enabled else DISABLED, align="center", pad=8)
