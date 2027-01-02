import math
import pygame
from config import log_debug, play_rules, HUD_CONFIG
from core.milestone_draft import draft_is_open
from core import tower_paths
from ui import path_view


class EventHandler:
    def __init__(self, game, renderer, app=None):
        self.game = game
        self.renderer = renderer
        self.app = app
        self.running = True
        self._sell_armed_at = 0
        store = getattr(app, "display", None)
        if store is not None:
            game.auto_merge = bool(getattr(store, "auto_merge", False))

    SELL_GUARD_MS = 300  # a double click cannot both arm and confirm a sale

    @property
    def layout(self):
        return self.renderer.layout

    def _rules(self):
        pause = bool(self.app.pause_open) if self.app else (getattr(self.game, "paused", False) is True)
        return play_rules(self.game, pause_open=pause)

    def handle_events(self, frame):
        """Handle all Pygame events (standalone / tests). App uses process_event."""
        for event in pygame.event.get():
            self.process_event(event, frame)

    def process_event(self, event, frame):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN:
            self._handle_keydown(event)
        elif event.type == pygame.MOUSEWHEEL:
            self._handle_mousewheel(event)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self._handle_mousebuttondown(event, frame)
        elif event.type == pygame.MOUSEBUTTONUP:
            self._handle_mousebuttonup(event)
        elif event.type == pygame.MOUSEMOTION:
            self._handle_mousemotion(event)

    def _bindings(self):
        if self.app is not None:
            return self.app.bindings
        from core.bindings import BindingsStore
        return BindingsStore(path=None)

    def _handle_keydown(self, event):
        """Handle key press events."""
        action = self._bindings().action_for_key(event.key)
        if action == "pause" and self.app:
            self.app.toggle_pause()
        elif tower_paths.is_open(self.game):
            if action and action.startswith("loot_"):
                try:
                    tower_paths.choose(self.game, int(action.split("_", 1)[1]) - 1)
                except ValueError:
                    return
        elif action == "confirm":
            self._confirm_action()
        elif action == "cancel":
            self._cancel_action()
        elif action == "next_wave":
            if self._rules().next_wave:
                self.game.wave_manager.start_next_wave(getattr(self.game, "current_frame", 0))
        elif action == "auto":
            self.game.auto_mode = not self.game.auto_mode
        elif action == "reroll":
            if self._rules().shop:
                self.game.economy.reroll_shop()
        elif action == "cycle_target":
            tower = self.game.inspector_tower
            if tower is not None and hasattr(tower, "cycle_target_mode") and tower.uses_target_mode():
                tower.cycle_target_mode()
        elif action == "rotate_ccw":
            self._rotate_selected_tile(-1)
        elif action == "rotate_cw":
            self._rotate_selected_tile(1)
        elif action and action.startswith("loot_"):
            if draft_is_open(self.game):
                try:
                    offer_idx = int(action.split("_", 1)[1]) - 1
                except (TypeError, ValueError):
                    return
                if 0 <= offer_idx < 3:
                    self.game.economy.pick_milestone_draft(offer_idx)
                return
            if not self._rules().place_tiles and not self._rules().shop:
                return
            try:
                slot_idx = int(action.split("_", 1)[1]) - 1
            except (TypeError, ValueError):
                return
            bag = getattr(self.game, "loot_bag", None) or []
            if 0 <= slot_idx < len(bag) and bag[slot_idx] is not None:
                self.game.economy.select_loot(slot_idx)

    def _rotate_selected_tile(self, delta):
        if self.game.selected_map_tile is not None and self._rules().place_tiles:
            self.game.selected_tile_rotation = (self.game.selected_tile_rotation + delta) % 4

    def _confirm_action(self):
        if not self._rules().merge:
            return
        if self.game.merge_preview:
            self.game.economy.confirm_merge()
        elif self.game.egrem_preview:
            self.game.economy._complete_egrem()

    def _cancel_action(self):
        if draft_is_open(self.game):
            return
        if self.game.economy.bench_sell_armed():
            self.game.bench_sell_armed = None
            return
        if (
            self.game.merge_preview
            or self.game.egrem_preview
            or self.game.incompatible_preview
            or self.game.merge_tower_1 is not None
        ):
            self.game.economy.cancel_merge()
            return
        if getattr(self.game, "selected_loot", None) is not None or self.game.selected_map_tile is not None:
            self.game.economy.clear_loot_selection()
            return
        if getattr(self.game, "inspector_mode", None):
            self.game.close_inspector()
        elif getattr(self.game, "stats_selected_tower", None) is not None:
            self.game.stats_selected_tower = None

    def _handle_mousewheel(self, event):
        """Handle mouse wheel zoom (or inspector stats scroll)."""
        mx, my = pygame.mouse.get_pos()
        L = self.layout
        if L.stats_dock_rect().collidepoint(mx, my):
            max_s = self.renderer.tower_stats_max_scroll()
            self.game.tower_stats_scroll = max(0, min(max_s, self.game.tower_stats_scroll - event.y * 18))
        elif self.game.inspector_mode == "tower" and L.inspector_rect().collidepoint(mx, my):
            max_s = self.renderer.tower_inspector_max_scroll()
            self.game.inspector_scroll = max(
                0, min(max_s, self.game.inspector_scroll - event.y * 18)
            )

    def _handle_mousebuttondown(self, event, frame):
        mx, my = event.pos
        L = self.layout
        if tower_paths.is_open(self.game) and not self.game.game_over:
            idx = path_view.card_at(L, self.game, (mx, my)) if event.button == 1 else None
            if idx is not None:
                tower_paths.choose(self.game, idx)
            return
        if event.button == 3:
            if draft_is_open(self.game):
                return
            if self.game.selected_map_tile is not None and self._rules().place_tiles:
                self.game.selected_tile_rotation = (self.game.selected_tile_rotation + 1) % 4
                return
            if getattr(self.game, "hold_card", False) and my < L.SHOP_H and mx < L.GRID_W:
                if not L.map_column_region().collidepoint(mx, my):
                    for i in range(5):
                        if L.shop_card_rect(i).collidepoint(mx, my):
                            self.game.economy.toggle_shop_lock(i)
                            return
            self._cancel_action()
            return
        if event.button == 1:
            self._handle_left_click(mx, my, frame)

    def _handle_left_click(self, mx, my, frame):
        log_debug("Left click detected", {"mouse_x": mx, "mouse_y": my}, location="events.py:_handle_left_click")
        L = self.layout
        if not L.bench_controls()[1].collidepoint(mx, my):
            self.game.bench_sell_armed = None

        if self.game.game_over:
            if self.app:
                self.app.return_to_run_select()
            return

        if draft_is_open(self.game):
            L = self.layout
            offers = list((self.game.milestone_draft or {}).get("offers") or [])
            for i in range(len(offers)):
                if L.draft_card_rect(i).collidepoint(mx, my):
                    self.game.economy.pick_milestone_draft(i)
                    return
            return

        # Inspector panel (tabs / content / close) before other right-column handlers
        if self.game.inspector_mode and L.inspector_rect().collidepoint(mx, my):
            self._handle_inspector_click(mx, my)
            return

        if L.upgrade_bench_region().collidepoint(mx, my):
            return

        if mx >= L.GRID_W:
            self._handle_right_panel_click(mx, my, frame)
            return

        # Top row: shop (left 5/8) | map tiles (right 3/8)
        if my < L.SHOP_H:
            if L.map_column_region().collidepoint(mx, my):
                self._handle_map_bench_click(mx, my)
            else:
                self._handle_shop_click(mx, my)
            return

        if L.SHOP_H <= my < L.SHOP_H + L.BENCH_H:
            self._handle_bench_click(mx, my, frame)
            return

        if my >= L.grid_y and mx < L.dock_w:
            for top_only, rect in L.stats_limit_rects().items():
                if rect.collidepoint(mx, my):
                    self.game.tower_stats_top_only = top_only
                    self.game.tower_stats_scroll = 0
                    return
            picked = self.renderer.damage_row_tower_at(mx, my)
            if picked is not None:
                same = picked is getattr(self.game, "stats_selected_tower", None)
                self.game.stats_selected_tower = None if same else picked
            return

        if my >= L.grid_y and mx < L.GRID_W:
            self._handle_grid_click(mx, my, frame)

    def _handle_inspector_click(self, mx, my):
        L = self.layout
        tabs = L.inspector_tab_rects()
        for name, tab in tabs.items():
            if tab.collidepoint(mx, my):
                if name == "tower":
                    self.game.open_inspector("tower", self.game.inspector_tower)
                elif name == "enemy":
                    self.game.open_inspector("enemy", self.game.inspector_enemy)
                return

        if L.inspector_close_rect().collidepoint(mx, my):
            self.game.close_inspector()
            return

        if self.game.inspector_mode == "tower" and self.game.inspector_tower is not None:
            t = self.game.inspector_tower
            if t.fire_type in ("Track", "DirectionalBeam"):
                for d, r in enumerate(L.inspector_direction_rects()):
                    if r.collidepoint(mx, my):
                        t.track_direction = d
                        return
            elif hasattr(t, "uses_target_mode") and t.uses_target_mode():
                from core.targeting import TARGET_MODES
                for mode, r in zip(TARGET_MODES, L.inspector_target_rects()):
                    if r.collidepoint(mx, my):
                        t.set_target_mode(mode)
                        return
            sell_r, _ = L.inspector_sell_close_rects()
            if sell_r.collidepoint(mx, my):
                self.game.economy.sell_tower_from_grid(t.x, t.y)
                self.game.close_inspector()
                return

    def _handle_right_panel_click(self, mx, my, frame):
        L = self.layout
        if L.stats_toggle_rect().collidepoint(mx, my):
            self.game.tower_stats_open = not self.game.tower_stats_open
            self.renderer.update_dimensions()
            return
        hud = L.hud_toggle_rects()
        if hud["bars"].collidepoint(mx, my):
            HUD_CONFIG["enemy_health_bars"] = not bool(HUD_CONFIG.get("enemy_health_bars", True))
            return
        if hud["names"].collidepoint(mx, my):
            HUD_CONFIG["enemy_names"] = not bool(HUD_CONFIG.get("enemy_names", True))
            return
        if hud.get("pops") and hud["pops"].collidepoint(mx, my):
            HUD_CONFIG["damage_numbers"] = not bool(HUD_CONFIG.get("damage_numbers", True))
            return

        show_spl = L.show_spl(self.game)
        play, next_wave, auto = L.panel_control_rects(show_spl=show_spl)
        if play.collidepoint(mx, my):
            if self.app:
                self.app.toggle_pause()
            return
        elif next_wave.collidepoint(mx, my):
            if self._rules().next_wave:
                self.game.wave_manager.start_next_wave(frame)
            return
        elif auto.collidepoint(mx, my):
            self.game.auto_mode = not self.game.auto_mode
            return
        if L.radius_toggle_rect(show_spl=show_spl).collidepoint(mx, my):
            self.game.show_tower_radius = not bool(getattr(self.game, "show_tower_radius", False))
            return
        for rect, choice in zip(L.speed_button_rects(show_spl=show_spl), (0.5, 1.0, 1.5)):
            if rect.collidepoint(mx, my):
                self.game.sim_speed = choice
                return

    def _handle_shop_click(self, mx, my):
        if not self._rules().shop:
            return
        L = self.layout
        for i in range(5):
            if L.shop_card_rect(i).collidepoint(mx, my):
                self.game.economy.move_to_bench(i)
                return
        if L.reroll_rect().collidepoint(mx, my):
            self.game.economy.reroll_shop()

    def _handle_bench_click(self, mx, my, frame):
        if not self._rules().merge and not self._rules().place_towers:
            return
        L = self.layout
        eco = self.game.economy
        _title, sell_r, auto_r = L.bench_controls()
        if sell_r.collidepoint(mx, my):
            now = pygame.time.get_ticks()
            if eco.bench_sell_armed() and now - self._sell_armed_at < self.SELL_GUARD_MS:
                return
            eco.press_bench_sell()
            self._sell_armed_at = now
            return
        if auto_r.collidepoint(mx, my):
            self.game.auto_merge = not getattr(self.game, "auto_merge", False)
            store = getattr(self.app, "display", None)
            if store is not None:
                store.set_auto_merge(self.game.auto_merge)
            return
        if self.game.merge_preview or self.game.egrem_preview:
            idx1, idx2 = self.game.merge_tower_1, self.game.merge_tower_2
            if idx1 is not None and idx2 is not None:
                if self.game.merge_preview:
                    merge_rect = L.merge_action_rect(idx1, idx2, "Merge", self.renderer.font_merge)
                    if merge_rect.collidepoint(mx, my):
                        self.game.economy.confirm_merge()
                        return
                elif self.game.egrem_preview:
                    egrem_rect = L.merge_action_rect(idx1, idx2, "egrem", self.renderer.font_merge)
                    if egrem_rect.collidepoint(mx, my):
                        self.game.economy._complete_egrem()
                        return

        clicked_on_bench_card = False
        for i in range(len(self.game.bench)):
            if L.bench_card_rect(i).collidepoint(mx, my):
                if self.game.bench[i] is not None:
                    clicked_on_bench_card = True
                    first, second = self.game.merge_tower_1, self.game.merge_tower_2
                    if i == first and second is not None and self.game.bench[second] is not None:
                        # Dropping the first pick keeps the second one selected.
                        eco.cancel_merge()
                        eco.select_for_merge(second, frame)
                    elif eco.select_for_merge(i, frame):
                        eco.try_auto_merge()
                break

        if not clicked_on_bench_card and (
            self.game.merge_preview or self.game.egrem_preview
            or self.game.incompatible_preview or self.game.merge_tower_1 is not None
        ):
            self.game.economy.cancel_merge()

    def _handle_map_bench_click(self, mx, my):
        L = self.layout
        bag = getattr(self.game, "loot_bag", None) or []
        for i in range(len(bag)):
            if L.loot_card_rect(i).collidepoint(mx, my):
                if bag[i] is not None:
                    self.game.economy.select_loot(i)
                return

        left_r, right_r = L.rotate_button_rects()
        if self.game.selected_map_tile is not None:
            if left_r.collidepoint(mx, my):
                self.game.selected_tile_rotation = (self.game.selected_tile_rotation - 1) % 4
            elif right_r.collidepoint(mx, my):
                self.game.selected_tile_rotation = (self.game.selected_tile_rotation + 1) % 4

    def _handle_upgrade_bench_click(self, mx, my):
        return

    def _handle_grid_click(self, mx, my, frame):
        L = self.layout
        gx, gy = self.renderer.screen_to_world(mx, my)
        gx, gy = math.floor(gx), math.floor(gy)

        if self.game.selected_map_tile is not None:
            tile_data = self.game.loot_bag[self.game.selected_map_tile]
            if (
                tile_data
                and isinstance(tile_data, dict)
                and self._rules().place_tiles
                and self.game.can_place_tile(tile_data, gx, gy, self.game.selected_tile_rotation)
            ):
                self.game.place_map_tile(tile_data, gx, gy, self.game.selected_tile_rotation)
                tile_cells = self.game._get_tile_path_cells(tile_data, gx, gy, self.game.selected_tile_rotation)
                if self.game.should_expand_map(tile_cells):
                    self.game.expand_grid(tile_cells)
                    self.renderer.update_dimensions()
                self.game.loot_bag[self.game.selected_map_tile] = None
                self.game.economy.clear_loot_selection()
                used = int(self.game.selected_tile_rotation) % 4
                self.game.last_tile_rotation = used
                if getattr(self.game, "tile_facing", False):
                    self.game.selected_tile_rotation = used
                else:
                    self.game.selected_tile_rotation = 0
            return

        if (self.game.selected_tower is not None and
            self.game.merge_preview is None and
            not self.game.egrem_preview and
            not self.game.incompatible_preview):
            self.game.economy.place_tower(gx, gy, self.game.selected_tower)
            return

        if self.game.merge_preview or self.game.egrem_preview or self.game.incompatible_preview or self.game.merge_tower_1 is not None:
            self.game.economy.cancel_merge()

        enemy_selected = False
        if 0 <= gx < self.game.width and 0 <= gy < self.game.height:
            for e in self.game.enemy_grid[gy][gx]:
                if e.alive:
                    self.game.open_inspector("enemy", e)
                    enemy_selected = True
                    break

        if not enemy_selected:
            for t in self.game.towers:
                if t.x == gx and t.y == gy:
                    if self.game.selected_upgrade is not None:
                        upgrade_id = self.game.loot_bag[self.game.selected_upgrade]
                        if self.game.economy.apply_upgrade_from_bench(t, upgrade_id, self.game.selected_upgrade):
                            self.game.economy.clear_loot_selection()
                            self.game.open_inspector("tower", t)
                    else:
                        self.game.open_inspector("tower", t)
                    return
            # Empty grid — leave inspector alone unless clicking away from panel intent
            if self.game.inspector_mode in ("tower", "enemy"):
                self.game.close_inspector()

    def _handle_mousebuttonup(self, event):
        if event.button == 2:
            self.renderer.dragging = False
        elif event.button == 3:
            return

    def _handle_mousemotion(self, event):
        return
