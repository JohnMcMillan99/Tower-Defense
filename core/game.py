import random
from enum import Enum
from models.enemy import Enemy
from models.tower import Tower
from map.path_graph import PathGraph
from map.augment_manager import AugmentManager
from data.tiles import TILE_TYPES
from data.units import UNIT_TYPES, TOWER_TRAITS
from data.upgrades import UPGRADE_DEFS, EGREM_SPAWN_CONFIG
from data.loader import DataLoader
from utils.path_generator import PathGenerator
from config import log_debug, INTEL_CONFIG, SORT_CONFIG, ECONOMY_CONFIG, LOOT_CONFIG, BENCH_CONFIG, WAVE_CONFIG
from .economy import EconomyManager
from .wave_manager import WaveManager
from .board import BoardManager
from .sort_orchestrator import SortOrchestrator
from .run_setup import RunSetup, MODIFIER_DEFS


class Direction(Enum):
    N = (0, -1)   # dy = -1 (up)
    S = (0, 1)    # dy = 1 (down)
    E = (1, 0)    # dx = 1 (right)
    W = (-1, 0)   # dx = -1 (left)


class Game:
    def __init__(self, height=6, width=10, min_path_len=20, web_mode=False, minimal_mode=False, run_setup=None):
        log_debug("Game.__init__ start", {"height": height, "width": width, "web_mode": web_mode, "minimal_mode": minimal_mode}, location="game.py")

        # Core playable area (center of expanded grid)
        self.core_height = height
        self.core_width = width
        # Expanded grid with border (add 4 nodes on each side)
        self.border_size = 4
        self.height = height + 2 * self.border_size
        self.width = width + 2 * self.border_size
        log_debug("Grid dimensions set", {"core_height": self.core_height, "core_width": self.core_width, "height": self.height, "width": self.width}, location="game.py")

        self.grid = [["." for _ in range(self.width)] for _ in range(self.height)]
        log_debug("Grid initialized", location="game.py")

        self.path_graph = PathGraph()
        log_debug("PathGraph initialized", location="game.py")

        self.path_gen = PathGenerator(self.core_height, self.core_width)
        log_debug("PathGenerator initialized", location="game.py")

        self.regenerate_map(min_path_len)
        log_debug("Map regenerated", location="game.py")
        self.enemies = []
        self.enemy_grid = [[[] for _ in range(self.width)] for _ in range(self.height)]
        self.towers = []
        self.gold = int(ECONOMY_CONFIG.get("starting_gold", 25))
        self.lives = int(ECONOMY_CONFIG.get("starting_lives", 20))
        self.round_num = 1
        self.wave_active = False
        self.paused = False
        self.reroll_cost = int(ECONOMY_CONFIG.get("reroll_cost", 3))
        self.shop = [None] * 5
        tower_slots = int(BENCH_CONFIG.get("tower_slots", 5))
        self.bench = [None] * tower_slots
        # Shared loot bag: path tiles + upgrades (limited — use them or lose drops)
        bag_slots = int(LOOT_CONFIG.get("bag_slots", 4))
        self.loot_bag = [None] * bag_slots
        self.loot_misses = 0
        self.last_loot_miss = None  # {kind, source, wave} when a drop was refused
        self.milestone_draft = None  # pending 1-of-3 offers after a milestone clear
        self.selected_tower = None
        self.selected_loot = None  # index into loot_bag (tile or upgrade)
        log_debug("Shop and bench initialized", location="game.py")
        self.selected_tile_rotation = 0  # 0, 90, 180, 270 degrees
        self.collective_ids = set()
        self.conversion_frames = None
        self.hold_card = False
        self.shop_locked = [False] * 5
        self.tile_facing = False
        self.last_tile_rotation = 0
        self.merge_caption = False
        self.draft_traits = False
        self.peel_mark = False
        self.curve_bias = False
        self.clear_stamp = False
        self.egrem_spark = False
        self.egrem_spark_used = False
        self.egrem_intel_gain = None
        self.deep_contact = False
        self.hidden_scan = False
        self.compile_reroll = False
        Tower.default_target_mode = "first"
        self.run_over_reason = None  # None | defeat | forfeit | victory
        self.on_wave_cleared = None
        self.on_run_over = None
        self.merge_tower_1 = None
        self.merge_tower_2 = None
        self.merge_preview = None
        self.current_merge_cost = 0  # Display cost of current merge/egrem
        self.game_over = False
        self.final_wave = 1
        self.final_gold = self.gold
        self.spawn_queue = []
        self.spawn_timer = 0
        self.spawn_interval = int(WAVE_CONFIG.get("spawn_interval", 30))
        self.wave_bonus_text = ""
        self.wave_bonus_show_until = 0
        self.adaptation_tell = ""
        self.adaptation_toast_until = 0
        self.combat_pops = []
        # Latch debug counters (reset each wave start; Dev Tools latch.debug logs too)
        self.latch_stats = {
            "assim": 0, "scanned": 0, "targets": 0, "rolls": 0,
            "sticks": 0, "fails": 0, "soaks": 0, "unlatches": 0,
        }
        # Single inspector panel (replaces upgrade_dialog / enemy stats / tower stats overlays)
        self.inspector_mode = None  # None | "tower" | "enemy" | "stats"
        self.inspector_tower = None
        self.inspector_enemy = None
        self.inspector_scroll = 0
        self.stats_selected_tower = None  # picked in the damage panel
        self.upgrade_dialog_choices = []  # legacy; unused by UI
        self.current_frame = 0
        self.wave_start_frame = 0
        self.last_wave_duration_frames = 0
        # Egrem (wrong-tier merge) state
        self.egrem_preview = False
        self.egrem_consecutive = 0
        self.egrem_combo = None       # (type1, type2) sorted, for tracking total spent
        self.egrem_total_spent = 0
        self.egrem_flash_until = 0    # frame when flash ends
        self.egrem_flash_bench_idx = None
        self.incompatible_preview = False  # Show "Incompatible" when same-tier towers can't merge
        self.incompatible_show_until = 0   # frame when to auto-clear
        self.auto_merge = False  # Pure merges skip confirmation when on
        self.bench_sell_armed = None  # Bench tower waiting for a second Sell click
        self.auto_mode = False  # Auto wave toggle — chains after clear_beat
        self.show_tower_radius = False  # Side toggle. Off hides unselected radius highlights.
        self.sim_speed = 1.0  # 1x default. 1.5x matches the previous live loop.
        self.clear_beat_until = None  # frame when Auto may start the next wave
        self.web_mode = web_mode  # Flag for reduced load in browser
        self.minimal_mode = minimal_mode  # True = reduced features for debugging/performance
        self.reward_toast_text = ""
        self.reward_toast_until = 0
        # Scout intel (0–100) — gates Round Guide detail; egrem kills raise it
        self.intel = int(INTEL_CONFIG.get("starting_intel", 0))
        self.intel_max = int(INTEL_CONFIG.get("max_intel", 100))
        # Recent egrem noise injections (decays scout confidence)
        self.noise_injections = 0
        self.last_egrem_noise = None  # {added, swaps, types, composition_changed}
        # Pre-run Sort setup (directive + modifiers)
        seed = SORT_CONFIG.get("seed")
        self.run_seed = int(seed) if seed is not None else random.randint(0, 2**31 - 1)
        force_dir = SORT_CONFIG.get("force_directive")
        force_mods = SORT_CONFIG.get("force_modifiers")
        force_hidden = SORT_CONFIG.get("force_hidden")
        if run_setup is not None:
            self.run_setup = run_setup
            self.run_seed = int(getattr(run_setup, "seed", self.run_seed))
        elif force_dir is not None or force_mods is not None or force_hidden is not None:
            self.run_setup = RunSetup(
                seed=self.run_seed,
                directive_name=force_dir,
                directive_hidden=bool(force_hidden) if force_hidden is not None else False,
                modifier_ids=force_mods or [],
            )
        else:
            self.run_setup = RunSetup.random_offer(
                seed=self.run_seed,
                hidden_chance=float(SORT_CONFIG.get("directive_hidden_chance", 0.35)),
            )
            self.run_seed = self.run_setup.seed
        self.sort_orchestrator = None

        # Shop Power Level and XP system (disabled in minimal mode)
        if not minimal_mode:
            self.shop_power_level = 1
            self.xp = 0
            self.xp_to_next = 100
            self.spl_max = 10
            log_debug("SPL/XP system initialized", location="game.py")

        # Load YAML data
        log_debug("Loading YAML data", location="game.py")
        self.data_loader = DataLoader()
        Tower.set_data_loader(self.data_loader)
        self.augment_manager = AugmentManager(self.data_loader)
        log_debug("YAML data loaded", location="game.py")

        # Initialize enemy base_xp (disabled in minimal mode)
        log_debug("Initializing enemy base_xp", location="game.py")
        Enemy.init_for_minimal_mode(minimal_mode)
        log_debug("Enemy base_xp initialized", location="game.py")

        # Check for pygame availability (pygbag compatibility)
        log_debug("Checking pygame availability", location="game.py")
        try:
            import pygame
            self.pygame_available = True
            log_debug("Pygame available", location="game.py")
        except ImportError:
            self.pygame_available = False
            log_debug("Pygame not available", location="game.py")
            print("Warning: Pygame not available, visual effects will be disabled")

        # Initialize managers
        log_debug("Initializing managers", location="game.py")
        self.economy = EconomyManager(self)
        log_debug("EconomyManager initialized", location="game.py")

        self.wave_manager = WaveManager(self)
        log_debug("WaveManager initialized", location="game.py")

        if SORT_CONFIG.get("enabled", True):
            self.sort_orchestrator = SortOrchestrator.create(
                run_setup=self.run_setup,
                web_mode=self.web_mode,
            )
            log_debug("SortOrchestrator initialized", {
                "seed": self.run_seed,
                "directive": self.sort_orchestrator.directive_name,
                "hidden": self.run_setup.directive_hidden,
                "modifiers": self.run_setup.modifier_ids,
                "waves": len(self.sort_orchestrator.remaining),
            }, location="game.py")
            if self.run_setup.starting_intel_bonus:
                self.add_intel(self.run_setup.starting_intel_bonus)

        def spawn_enemy_at_position(enemy_type, x, y, wave_num=1):
            return self.wave_manager.spawn_enemy_at_position(enemy_type, x, y, wave_num)
        self.spawn_enemy_at_position = spawn_enemy_at_position

        self.board = BoardManager(self)
        log_debug("BoardManager initialized", location="game.py")

        log_debug("Generating initial shop", location="game.py")
        self.economy.generate_shop()
        log_debug("Initial shop generated", location="game.py")
        self.economy.seed_starting_tiles()

        log_debug("Game.__init__ complete", location="game.py")

    def open_inspector(self, mode, target=None):
        """Open the right-side inspector. Modes: tower | enemy | stats."""
        if mode not in ("tower", "enemy", "stats"):
            return
        self.inspector_mode = mode
        self.stats_selected_tower = None
        self.inspector_scroll = 0
        if mode == "tower":
            self.inspector_tower = target
            self.inspector_enemy = None
        elif mode == "enemy":
            self.inspector_enemy = target
            self.inspector_tower = None
        else:
            self.inspector_tower = None
            self.inspector_enemy = None

    def close_inspector(self):
        self.stats_selected_tower = None
        self.inspector_mode = None
        self.inspector_tower = None
        self.inspector_enemy = None
        self.inspector_scroll = 0

    def _loot_item(self, idx=None):
        i = self.selected_loot if idx is None else idx
        if i is None or not isinstance(self.loot_bag, list):
            return None
        if 0 <= i < len(self.loot_bag):
            return self.loot_bag[i]
        return None

    @property
    def selected_map_tile(self):
        """Index into loot_bag when the selected item is a path tile; else None."""
        item = self._loot_item()
        if isinstance(item, dict) and "name" in item and "width" in item:
            return self.selected_loot
        return None

    @property
    def selected_upgrade(self):
        """Index into loot_bag when the selected item is an upgrade id; else None."""
        item = self._loot_item()
        if isinstance(item, str):
            return self.selected_loot
        return None

    def add_intel(self, amount):
        """Raise scout intel (clamped). Returns new intel value."""
        gain = int(amount)
        if gain <= 0:
            return self.intel
        self.intel = min(self.intel_max, self.intel + gain)
        return self.intel

    def intel_tier(self):
        """Return the INTEL_CONFIG tier dict for current intel."""
        tiers = INTEL_CONFIG.get("tiers", [])
        chosen = tiers[0] if tiers else {"min": 0, "horizon": 1, "show_types": False, "show_percents": False}
        for tier in tiers:
            if self.intel >= tier.get("min", 0):
                chosen = tier
        if getattr(self, "deep_contact", False) and int(chosen.get("min", 0) or 0) == 0:
            chosen = dict(chosen)
            chosen["horizon"] = 2
        return chosen

    # Backward-compatible aliases used during UI migration
    @property
    def upgrade_dialog_tower(self):
        return self.inspector_tower if self.inspector_mode == "tower" else None

    @upgrade_dialog_tower.setter
    def upgrade_dialog_tower(self, tower):
        if tower is None:
            if self.inspector_mode == "tower":
                self.close_inspector()
        else:
            self.open_inspector("tower", tower)

    @property
    def selected_enemy(self):
        return self.inspector_enemy if self.inspector_mode == "enemy" else None

    @selected_enemy.setter
    def selected_enemy(self, enemy):
        if enemy is None:
            if self.inspector_mode == "enemy":
                self.close_inspector()
        else:
            self.open_inspector("enemy", enemy)

    @property
    def tower_stats_open(self):
        return self.inspector_mode == "stats"

    @tower_stats_open.setter
    def tower_stats_open(self, open_):
        if open_:
            self.open_inspector("stats")
        elif self.inspector_mode == "stats":
            self.close_inspector()

    @property
    def tower_stats_scroll(self):
        return self.inspector_scroll

    @tower_stats_scroll.setter
    def tower_stats_scroll(self, value):
        self.inspector_scroll = value

    def regenerate_map(self, min_len):
        while True:
            self.path_gen.generate_path()
            loops = 0
            while self.path_gen.generate_loop() and loops < 1:  # Limit to 1 loop for less cramping
                loops += 1
            if len(self.path_gen.path) >= min_len:
                break

        # Build PathGraph from generated path
        self.path_graph = PathGraph()
        # Offset path coordinates to full grid space (account for borders)
        path_coords = [(x + self.border_size, y + self.border_size) for x, y in self.path_gen.path]

        # Set start and end
        if path_coords:
            self.path_graph.set_start(path_coords[0])
            self.path_graph.set_end(path_coords[-1])

            # Add all nodes and edges
            for pos in path_coords:
                self.path_graph.add_node(pos)

            for i in range(len(path_coords) - 1):
                self.path_graph.add_edge(path_coords[i], path_coords[i+1])

        # Mark initial path cells on the grid
        for x, y in path_coords:
            if 0 <= x < self.width and 0 <= y < self.height:
                self.grid[y][x] = 'P'  # Mark as path cell

        # Keep backward compatibility - compute ordered path
        self.path = self.path_graph.get_ordered_path()

    # ------------------------------------------------------------------
    # Tile placement helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _rotate_grid(grid, times):
        """Rotate a 2-D list of booleans 90° clockwise `times` times."""
        result = [list(row) for row in grid]
        for _ in range(times % 4):
            result = [list(row) for row in zip(*result[::-1])]
        return result

    @staticmethod
    def _get_tile_path_cells(tile_data, gx, gy, rotation):
        """Return list of world-coord (wx, wy) cells that are path cells in the rotated tile."""
        rotated = Game._rotate_grid(tile_data["path_grid"], rotation)
        cells = []
        for dy, row in enumerate(rotated):
            for dx, val in enumerate(row):
                if val:
                    cells.append((gx + dx, gy + dy))
        return cells

    @staticmethod
    def _get_endpoints(cell_list):
        """Return cells that have exactly 1 neighbour within the cell list (path endpoints)."""
        cell_set = set(cell_list)
        endpoints = []
        for (x, y) in cell_list:
            neighbours = sum(1 for nx, ny in [(x+1,y),(x-1,y),(x,y+1),(x,y-1)] if (nx,ny) in cell_set)
            if neighbours <= 1:
                endpoints.append((x, y))
        return endpoints

    def can_place_tile(self, tile_data, gx, gy, rotation):
        """Check if a tile can be placed at the given grid position with rotation.

        Rules:
          1. Tile must fit within grid bounds.
          2. No tile cell may overlap an existing tower or path cell.
          3. At least one tile path endpoint must be adjacent to the map path end.
        """

        rotated = self._rotate_grid(tile_data["path_grid"], rotation)
        tile_h = len(rotated)
        tile_w = len(rotated[0]) if rotated else 0

        # Rule 1 – bounds
        bounds_ok = not (gx < 0 or gy < 0 or gx + tile_w > self.width or gy + tile_h > self.height)
        if not bounds_ok:
            return False

        # Rule 2 – no overlap with towers or existing path
        overlap_found = False
        for dy in range(tile_h):
            for dx in range(tile_w):
                cell = self.grid[gy + dy][gx + dx]
                if cell != '.':
                    overlap_found = True
                    break
            if overlap_found:
                break

        if overlap_found:
            return False

        tile_cells = self._get_tile_path_cells(tile_data, gx, gy, rotation)
        if not tile_cells:
            return False

        # Rule 3 – at least one tile cell must be adjacent to the path end
        tile_endpoints = self._get_endpoints(tile_cells)
        map_end = self.path[-1] if self.path else None

        def adjacent(a, b):
            return abs(a[0]-b[0]) + abs(a[1]-b[1]) == 1

        # For tiles with endpoints (straight, turn), check if any endpoint is adjacent
        # For loops (no endpoints), check if any tile cell is adjacent
        if tile_endpoints:
            connects = map_end and any(adjacent(te, map_end) for te in tile_endpoints)
        else:
            # Loop tile - check if any tile cell is adjacent to map end
            connects = map_end and any(adjacent(tc, map_end) for tc in tile_cells)

        if not connects:
            return False

        return True

    def place_map_tile(self, tile_data, gx, gy, rotation):
        """Place a map tile at the given position, extending the map and path.

        The new path cells are inserted at the correct end of game.path so that
        the path remains a continuous ordered sequence. Updates path_graph.end
        so enemies and directional rendering follow the extended path.
        """
        import json
        tile_placement_log = lambda step, data=None: None  # Disable logging for now
        tile_placement_log("place_map_tile_START", {"gx": gx, "gy": gy, "rotation": rotation, "tile": tile_data["name"]})
        rotated = self._rotate_grid(tile_data["path_grid"], rotation)
        tile_h = len(rotated)
        tile_w = len(rotated[0]) if rotated else 0

        tile_cells = self._get_tile_path_cells(tile_data, gx, gy, rotation)
        tile_cell_set = set(tile_cells)
        tile_endpoints = self._get_endpoints(tile_cells)
        tile_placement_log("place_map_tile_tile_cells", {"tile_cells": list(tile_cells), "tile_endpoints": tile_endpoints})

        def adjacent(a, b):
            return abs(a[0]-b[0]) + abs(a[1]-b[1]) == 1

        map_end = self.path[-1] if self.path else None
        # Find entry (tile cell adjacent to path end) and exit (where path extends)
        entry = None
        exit_cell = None
        for ep in tile_endpoints:
            if map_end and adjacent(ep, map_end):
                entry = ep
                break
        if entry is None and map_end:
            # No endpoints (e.g. loop); find any tile cell adjacent to path end
            for c in tile_cells:
                if adjacent(c, map_end):
                    entry = c
                    break
        for ep in tile_endpoints:
            if ep != entry:
                exit_cell = ep
                break
        if exit_cell is None and entry is not None and len(tile_cells) > 1:
            # Loop or single-endpoint: exit is tile cell farthest from map_end (excluding entry)
            others = [c for c in tile_cells if c != entry]
            exit_cell = max(others, key=lambda c: abs(c[0]-map_end[0]) + abs(c[1]-map_end[1])) if map_end and others else (others[0] if others else entry)

        # Order tile cells from entry to exit via BFS within the tile
        from collections import deque
        ordered = []
        if not tile_endpoints and entry is not None:
            # Loop: walk every path cell so the appended polyline matches the tile.
            ordered = [entry]
            unused = set(tile_cells) - {entry}
            while unused:
                cur = ordered[-1]
                nxt = None
                for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                    nb = (cur[0] + dx, cur[1] + dy)
                    if nb in unused:
                        nxt = nb
                        break
                if nxt is None:
                    break
                ordered.append(nxt)
                unused.remove(nxt)
        elif entry is not None:
            queue = deque([entry])
            visited = {entry}
            came_from = {entry: None}
            while queue:
                cur = queue.popleft()
                for dx, dy in [(1,0), (-1,0), (0,1), (0,-1)]:
                    nb = (cur[0]+dx, cur[1]+dy)
                    if nb in tile_cell_set and nb not in visited:
                        visited.add(nb)
                        came_from[nb] = cur
                        queue.append(nb)
            if exit_cell and exit_cell in came_from:
                cur = exit_cell
                while cur is not None:
                    ordered.append(cur)
                    cur = came_from[cur]
                ordered.reverse()
            else:
                ordered = list(tile_cells)
        else:
            ordered = list(tile_cells)

        tile_placement_log("place_map_tile_ordered", {"ordered": ordered, "path_end": map_end, "new_end": exit_cell})

        # Update PathGraph with new tiles (keep graph in sync for tooling/debug)
        for pos in ordered:
            self.path_graph.add_node(pos)
        for i in range(len(ordered) - 1):
            self.path_graph.add_edge(ordered[i], ordered[i + 1])
        if ordered and self.path:
            self.path_graph.add_edge(self.path[-1], ordered[0])

        new_end = ordered[-1] if ordered else (exit_cell or map_end)
        if new_end is not None:
            self.path_graph.set_end(new_end)

        # Append-only polyline: never clear/rebuild via BFS (Loop tiles can
        # create cycles that make get_ordered_path() return [] and wipe path).
        if ordered:
            self.path.extend(ordered)
        tile_placement_log("place_map_tile_path_updated", {"new_path_length": len(self.path), "new_end": new_end})

        # Mark grid cells
        for dy in range(tile_h):
            for dx in range(tile_w):
                if rotated[dy][dx]:
                    self.grid[gy + dy][gx + dx] = 'P'  # path
                else:
                    self.grid[gy + dy][gx + dx] = 'X'  # expanded non-path

        self.augment_manager.on_tile_placed()
        self.augment_manager.try_add_corruption(self)
        tile_placement_log("place_map_tile_DONE")

    def should_expand_map(self, tile_cells):
        """Check if tile placement should trigger map expansion."""
        for tx, ty in tile_cells:
            # Check if any tile cell is within 2 units of any edge
            if tx <= 1 or tx >= self.width - 3 or ty <= 1 or ty >= self.height - 3:
                return True
        return False

    def expand_grid(self, tile_cells):
        """Expand grid by 2 rows/columns in directions needed."""
        expand_north = any(ty <= 1 for tx, ty in tile_cells)
        expand_south = any(ty >= self.height - 3 for tx, ty in tile_cells)
        expand_west = any(tx <= 1 for tx, ty in tile_cells)
        expand_east = any(tx >= self.width - 3 for tx, ty in tile_cells)

        # Calculate new dimensions
        new_width = self.width + (2 if expand_east else 0) + (2 if expand_west else 0)
        new_height = self.height + (2 if expand_south else 0) + (2 if expand_north else 0)

        # Create new grid and enemy_grid
        new_grid = [["." for _ in range(new_width)] for _ in range(new_height)]
        new_enemy_grid = [[[] for _ in range(new_width)] for _ in range(new_height)]

        # Copy existing data with offset
        offset_x = 2 if expand_west else 0
        offset_y = 2 if expand_north else 0

        for y in range(self.height):
            for x in range(self.width):
                new_grid[y + offset_y][x + offset_x] = self.grid[y][x]
                new_enemy_grid[y + offset_y][x + offset_x] = self.enemy_grid[y][x]

        # Update coordinates if expanding west/north
        if expand_west or expand_north:
            # Mutate path in place so enemies/spawn_queue (which hold path refs) see the update
            for i in range(len(self.path)):
                x, y = self.path[i]
                self.path[i] = (x + offset_x, y + offset_y)

            # Update path graph (preserve start so BFS remains valid)
            self.path_graph = PathGraph()
            for pos in self.path:
                self.path_graph.add_node(pos)
            for i in range(len(self.path) - 1):
                self.path_graph.add_edge(self.path[i], self.path[i + 1])
            if self.path:
                self.path_graph.set_start(self.path[0])
                self.path_graph.set_end(self.path[-1])

            # Update towers
            for tower in self.towers:
                tower.x += offset_x
                tower.y += offset_y

        # Update grid references
        self.grid = new_grid
        self.enemy_grid = new_enemy_grid
        self.width = new_width
        self.height = new_height

    def check_spl_level_up(self):
        """Check for SPL level up based on current XP."""
        while self.xp >= self.xp_to_next and self.shop_power_level < self.spl_max:
            self.xp -= self.xp_to_next
            self.shop_power_level += 1
            self.xp_to_next = int(100 * (1.5 ** (self.shop_power_level - 1)))

    def integrity_tick(self):
        """
        Update board integrity by applying drain from latched assimilators.
        Called each frame in wave update loop.
        """
        if hasattr(self, 'board') and self.board:
            self.board.update_walls()