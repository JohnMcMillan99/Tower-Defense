"""
App screen stack: MainMenu → RunSelect → InRun, plus Esc PauseMenu overlay.

Game is constructed only on New Run. Menus work without a Game instance.
"""
from __future__ import annotations

import pygame

from config import play_rules, wave_is_live
from core.bindings import BindingsStore, default_bindings_path
from core.display import SIZE_CHOICES, DisplayStore, default_display_path, desktop_size, resolve_mode
from core.checkpoint import restore_run, snapshot_run
from core.collective import (
    apply_to_run,
    shop_offerings,
    try_buy as collective_buy,
    compile_offer_count,
    ensure_shop,
)
from core.save import MemorySaveStore, RunCheckpoint, default_profiles_path
from ui import menus
from ui.devtools import DevToolsPanel

SCREEN_MAIN = "main_menu"
SCREEN_RUN_SELECT = "run_select"
SCREEN_IN_RUN = "in_run"

MENU_W, MENU_H = 1280, 800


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

    def devtools_button_rect(self):
        return menus.footer_rects(self._menu_size())["devtools"]

    def settings_button_rect(self):
        return menus.footer_rects(self._menu_size())["settings"]

    def collective_button_rect(self):
        return self.run_select_rects()["collective"]

    def collective_panel_rect(self):
        return menus.collective_layout(self._menu_size())["panel"]

    def collective_card_rects(self):
        return menus.collective_layout(self._menu_size())["cards"]

    def collective_status_rect(self):
        return menus.collective_layout(self._menu_size())["status"]

    def collective_close_rect(self):
        return menus.collective_layout(self._menu_size())["close"]

    def _offer_layout(self):
        n = len(self.sort_offer.directives) if self.sort_offer is not None else 3
        return menus.offer_layout(self._menu_size(), n)

    def sort_offer_panel_rect(self):
        return self._offer_layout()["panel"]

    def sort_offer_card_rects(self):
        return self._offer_layout()["cards"]

    def sort_offer_action_rects(self):
        return self._offer_layout()["actions"]

    def slot_rects(self):
        return menus.slot_rects(self._menu_size())

    def run_select_rects(self):
        return menus.run_select_rects(self._menu_size())

    def _pause_size(self, size=None):
        if size is None and self.renderer:
            return (self.renderer.WIDTH, self.renderer.HEIGHT)
        return size or (MENU_W, MENU_H)

    def pause_panel_rect(self, size=None):
        return menus.pause_layout(self._pause_size(size))["panel"]

    def pause_rects(self, size=None):
        L = menus.pause_layout(self._pause_size(size))
        return {k: L[k] for k in ("resume", "forfeit", "settings")}

    def _settings_size(self):
        if self.screen_id == SCREEN_IN_RUN and self.renderer:
            return (self.renderer.WIDTH, self.renderer.HEIGHT)
        return self._menu_size()

    def settings_panel_rect(self, size=None):
        return menus.settings_layout(size or self._settings_size())["panel"]

    def settings_display_rects(self, size=None):
        L = menus.settings_layout(size or self._settings_size())
        return {"fullscreen": L["fullscreen"], "sizes": L["sizes"]}

    def settings_row_rects(self, size=None):
        L = menus.settings_layout(size or self._settings_size())
        return L["panel"], L["rows"]

    def settings_action_rects(self, size=None):
        return menus.settings_layout(size or self._settings_size())["actions"]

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

    def _menu_target(self):
        return self._menu_surface or pygame.display.get_surface()

    def _draw_sort_offer(self):
        surf = self._menu_target()
        if surf is not None and self.sort_offer is not None:
            menus.draw_offer(self, surf)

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
        surf = self._menu_target()
        if surf is not None:
            menus.draw_collective(self, surf)

    def _draw_main_menu(self):
        surf = self._menu_target()
        if surf is not None:
            menus.draw_main(self, surf)

    def _draw_run_select(self):
        surf = self._menu_target()
        if surf is not None:
            menus.draw_run_select(self, surf)

    def _draw_pause_overlay(self):
        if self.renderer is not None:
            menus.draw_pause(self, self.renderer.screen, (self.renderer.WIDTH, self.renderer.HEIGHT))

    def _draw_settings_overlay(self):
        if self.headless:
            return
        in_run = self.screen_id == SCREEN_IN_RUN and self.renderer
        surf = self.renderer.screen if in_run else self._menu_target()
        if surf is not None:
            menus.draw_settings(self, surf, self._settings_size())
