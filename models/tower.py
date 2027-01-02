# ==============================
# TOWER (Hardware + Software Upgrades)
# ==============================
from data.upgrades import UPGRADE_DEFS
from data.units import TOWER_TRAITS

def _type_to_slug(name):
    """Convert 'Neural Processor' -> 'neural_processor'."""
    return name.lower().replace(" ", "_")

class Tower:
    UPGRADE_CAPACITY = 3
    _data_loader = None  # set once by Game.__init__
    default_target_mode = "first"

    BASE_TYPES = {
        "Neural Processor": {"dmg": 6,  "range": 3, "fire_rate": 1, "display": "Neural Processor", "fire_type": "TargetBeam"},
        "Plasma Capacitor":  {"dmg": 10, "range": 2, "fire_rate": 4, "display": "Plasma Capacitor", "fire_type": "Ball"},
        "Thermal Regulator":   {"dmg": 4,  "range": 4, "fire_rate": 2, "display": "Thermal Regulator", "fire_type": "DirectionalBeam"},
        "Signal Router":      {"dmg": 7,  "range": 1, "fire_rate": 2, "display": "Signal Router", "fire_type": "Track"},
        "Quantum Field Gen":   {"dmg": 180, "range": 99, "fire_rate": 120, "display": "Quantum Field Gen", "fire_type": "Overwatch"},
        "Interlink Scanner":   {"dmg": 0,  "range": 3, "fire_rate": 140, "display": "Interlink Scanner", "fire_type": "Scan"},
        "Nanite Swarm":      {"dmg": 0,  "range": 0, "fire_rate": 0, "display": "Nanite Swarm", "fire_type": "Spawner"},
    }

    @classmethod
    def set_data_loader(cls, loader):
        """Register the DataLoader so all Tower instances can access YAML data."""
        cls._data_loader = loader
        for ht in loader.get_hybrid_trees():
            result_name = ht["result"]
            if result_name not in cls.BASE_TYPES:
                cls.BASE_TYPES[result_name] = {
                    "dmg": ht.get("dmg", 6),
                    "range": ht.get("range", 2),
                    "fire_rate": ht.get("fire_rate", 2),
                    "fire_type": ht.get("fire_type", "TargetBeam"),
                    "display": result_name,
                }

    def __init__(self, x, y, tower_type="Neural Processor", parents=None):
        self.x = x
        self.y = y
        self.base_type = tower_type if tower_type in self.BASE_TYPES else "Neural Processor"
        base = self.BASE_TYPES.get(self.base_type, self.BASE_TYPES["Neural Processor"])
        self.fire_type = base.get("fire_type", "Ball")
        self.parents = parents or []
        self.merge_generation = 0  # Track tier: 0=T0, 1=T1, 2=T2, etc.
        self.cooldown = 0
        self.last_shot_target = None
        self.last_shot_targets = []
        self.last_shot_frame = 0
        self.last_shot_style = None  # None | "flame_beam" | "lock_beam" | "burst" | "tile_pulse" | "map_pulse"
        self.last_shot_ramp = 0.0   # beam ramp progress, 0..1
        self.beam_lock = None       # held beam target and when the ramp began
        self.gold_invested = 0
        self.upgrades = []          # list of upgrade ids
        from config import HEAT_CONFIG
        self.heat = 0.0
        self.max_heat = float(HEAT_CONFIG.get("max_heat", 10.0) or 10.0)
        self.status_effects = {}    # e.g. {'stun': 120 frames}
        self.buffs = {}             # buff_type: {'amount': val, 'frames_left': int}

        # Fire type specific attributes
        self.beam_targets = {}      # For Beam: enemy_id: (damage_per_frame, frames_applied)
        self.track_direction = 0    # For Track: 0=N, 1=E, 2=S, 3=W
        mode = getattr(Tower, "default_target_mode", "first") or "first"
        self.target_mode = mode if self.uses_target_mode() else "first"  # first | last | strongest | assimilator
        if self.fire_type == "Overwatch":
            from core.sniper import default_mode
            self.target_mode = default_mode(mode)
        self.sniper_locks = []      # targets Strong mode keeps
        self.sniper_hits = []       # (enemy, tile) of the last volley, for drawing
        self.sniper_gap = 0
        self.spec = None            # T4 path id (core/tower_paths.py)
        self.spec_choice = []       # path ids still to choose from
        self.spec_state = {}

        # Egrem spawning state (only set for Egrem towers)
        self.egrem_source_types = []  # List of base_type strings that created this egrem
        self.egrem_lineages = []      # Shop lineages after hybrid names are resolved
        self.egrem_spawn_timer = 0    # Frames until next spawn
        self.egrem_spawn_interval = 0 # Interval between spawns
        self.egrem_spawn_budget = 0
        self.egrem_spawned_this_wave = 0

        self.damage_dealt_this_wave = 0
        self.damage_dealt_last_wave = 0
        self.kills_this_wave = 0
        self.kills_last_wave = 0

        self._calculate_stats()

    def get_traits(self):
        """Return base traits + auto-generated purity/hybrid tags."""
        base_traits = list(TOWER_TRAITS.get(self.base_type, []))
        if self._data_loader:
            slug = _type_to_slug(self.base_type)
            loader_traits = self._data_loader.traits.get(slug, [])
            for t in loader_traits:
                if t not in base_traits:
                    base_traits.append(t)

        if self.merge_generation >= 1 and self.parents:
            purity = self.calculate_purity()
            slug = _type_to_slug(self.base_type)
            gen = min(self.merge_generation, 3)
            if purity == 100:
                base_traits.append(f"pure_{slug}_gen{gen}")
                base_traits.append("pure_lineage")
                if gen >= 2:
                    base_traits.append("mastery")
                if gen >= 3:
                    base_traits.append("apex")
            elif purity < 100:
                base_traits.append("hybrid")
        for tag in self._lineage_tags():
            if tag not in base_traits:
                base_traits.append(tag)
        return base_traits

    def _lineage_tags(self):
        """Stable combat tags the swarm can resist (neural / plasma / …)."""
        from config import ADAPTATION_CONFIG
        mapping = ((ADAPTATION_CONFIG.get("lineage") or {}).get("tags")) or {}
        names = [self.base_type]
        names.extend(self.parents or [])
        out = []
        for name in names:
            tag = mapping.get(name)
            if tag and tag not in out:
                out.append(tag)
        return out

    def get_effective_traits(self):
        traits = set(self.get_traits())
        for uid in self.upgrades:
            for t in UPGRADE_DEFS.get(uid, {}).get("traits", []):
                if t != "wildcard":
                    traits.add(t)
        return traits

    def calculate_purity(self):
        """Return purity score 0-100. 100 = all parents match self.base_type."""
        if not self.parents:
            return 100
        matching = sum(1 for p in self.parents if p == self.base_type)
        return int(matching / len(self.parents) * 100)

    def _apply_lineage_bonuses(self):
        """Apply purity / hybrid bonuses from trait_bonuses YAML data."""
        if self.merge_generation < 1:
            return
        loader = self._data_loader
        if not loader:
            return
        bonuses = loader.get_trait_bonuses()
        if not bonuses:
            return

        purity = self.calculate_purity()
        gen = self.merge_generation

        if purity == 100:
            pure_b = bonuses.get("pure_lineage", {})
            req = pure_b.get("purity_requirement", 100)
            if purity >= req:
                self.dmg = int(self.dmg * pure_b.get("dmg_mult", 1.0))
                self.range += pure_b.get("range_bonus", 0)
                self.fire_rate = max(1, int(self.fire_rate / pure_b.get("fire_rate_mult", 1.0)))
            exp_b = bonuses.get("exponential_bonus", {})
            stack = exp_b.get("stack_mult", 1.25)
            self.dmg = int(self.dmg * (stack ** gen))
            if gen >= 2:
                mastery_b = bonuses.get("mastery", {})
                self.dmg = int(self.dmg * mastery_b.get("dmg_mult", 1.0))
            if gen >= 3:
                apex_b = bonuses.get("apex", {})
                self.dmg = int(self.dmg * apex_b.get("dmg_mult", 1.0))
        else:
            hybrid_b = bonuses.get("hybrid", {})
            self.dmg = int(self.dmg * hybrid_b.get("dmg_mult", 1.0))

    def get_display_name(self):
        """Return the display name based on purity and merge generation."""
        if self.merge_generation < 1:
            return self.base_type

        loader = self._data_loader
        purity = self.calculate_purity()

        if purity == 100:
            rules = {}
            if loader:
                rules = loader.get_pure_naming_rules()
            if not rules:
                rules = loader.get_trait_rules().get("naming_conventions", {}).get("pure", {}) if loader else {}
            gen_key = f"gen{min(self.merge_generation, 3)}"
            template = rules.get(gen_key, self.base_type)
            return template.replace("{base_type}", self.base_type)
        else:
            if loader:
                for ht in loader.get_hybrid_trees():
                    if self.base_type == ht.get("result"):
                        return self.base_type
            return self.base_type

    def _calculate_stats(self):
        base = self.BASE_TYPES.get(self.base_type, self.BASE_TYPES["Neural Processor"])
        merge_level = self.merge_generation
        boost = 1.0 + merge_level * 0.3
        if self.fire_type == "Scan":
            # Fixed pulse and its own ladder: no merge, upgrade, or synergy stat bonuses.
            from core.scanner import tower_profile
            profile = tower_profile(self)
            self.dmg, self.range, self.fire_rate = 0, profile["range"], profile["pulse"]
            return

        self.dmg = int(base["dmg"] * boost)
        self.range = base["range"] + merge_level
        self.fire_rate = max(1, int(base["fire_rate"] / boost) or 1)

        from core import hybrids
        self.hybrid_dmg = None
        if self.fire_type == "Overwatch":
            from core.sniper import sniper_profile, tower_profile
            profile = tower_profile(self)
            self.dmg, self.range, self.fire_rate = profile["dmg"], 99, profile["cooldown"]
            if hybrids.is_scaled(self):
                safe = sniper_profile(self.base_type, merge_level, self.upgrades,
                                      base=hybrids.ladder(self.base_type, merge_level, False)[0])["dmg"]
                self._pick_hybrid_dmg((self.dmg, safe))
            return

        scaled = hybrids.is_scaled(self)
        if scaled:
            self.dmg, self.fire_rate = hybrids.ladder(self.base_type, merge_level)
        elif self.base_type in hybrids.T1_STATS and merge_level == 1:
            self.dmg, self.fire_rate = hybrids.T1_STATS[self.base_type]
        else:
            self._apply_lineage_bonuses()

        from core.neural import tier_damage, tier_range
        self.dmg = tier_damage(self.base_type, merge_level, self.dmg)
        table_range = tier_range(self.base_type, merge_level)
        if table_range is not None:
            self.range = table_range

        self.dmg = self._upgraded_dmg(self.dmg)
        if scaled:
            safe = self._upgraded_dmg(hybrids.ladder(self.base_type, merge_level, False)[0])
            self._pick_hybrid_dmg((self.dmg, safe))

        for uid in self.upgrades:
            u = UPGRADE_DEFS.get(uid, {})
            self.range = max(1, self.range + u.get("range_bonus", 0))
            fr_mult = float(u.get("fire_rate_mult", 0) or 0)
            if fr_mult:
                self.fire_rate = max(1, int(self.fire_rate / (1.0 + fr_mult)))

        for uid in self.upgrades:
            u = UPGRADE_DEFS.get(uid, {})
            if any(s in TOWER_TRAITS.get(self.base_type, []) for s in u.get("synergizes_with", [])):
                self.dmg = int(self.dmg * 1.10)
                self.range += 1
        self.range = max(0, int(self.range))
        if getattr(self, "spec", None):
            from core.tower_paths import apply_stats
            apply_stats(self)
        # Track hits only the aimed adjacent tile. Listed range matches that reach.
        if self.fire_type == "Track":
            from config import TOWER_CONFIG
            self.range = 1
            self.dmg = max(1, int(round(self.dmg * float(TOWER_CONFIG.get("router_chain_dmg_mult", 1.0)))))

    def _upgraded_dmg(self, dmg):
        for uid in self.upgrades:
            dmg = max(1, int(dmg * (1 + UPGRADE_DEFS.get(uid, {}).get("dmg_mult", 0))))
        return dmg

    def _pick_hybrid_dmg(self, pair):
        """Off the board a hybrid shows its full, exposed damage."""
        from core.hybrids import placed_state
        self.hybrid_dmg = pair
        self.dmg = pair[1] if placed_state(self) is False else pair[0]

    def get_merge_tier(self):
        return self.merge_generation

    def get_merge_type(self):
        """Returns 'egrem' | 'pure' | 'hybrid' | 'base' for visual styling."""
        if self.base_type == "Nanite Swarm":
            return "egrem"
        if self.merge_generation < 1:
            return "base"
        return "pure" if self.calculate_purity() == 100 else "hybrid"

    @staticmethod
    def merge_towers(tower1, tower2):
        result_type = tower1.base_type

        loader = Tower._data_loader
        if loader and tower1.base_type != tower2.base_type:
            pair = tuple(sorted([tower1.base_type, tower2.base_type]))
            for ht in loader.get_hybrid_trees():
                ht_pair = tuple(sorted(ht["parents"]))
                if pair == ht_pair:
                    result_type = ht["result"]
                    break

        new_tower = Tower(0, 0, tower_type=result_type)
        new_tower.merge_generation = tower1.merge_generation + 1
        new_tower.parents = tower1.parents + tower2.parents + [tower1.base_type, tower2.base_type]
        new_tower.gold_invested = tower1.gold_invested + tower2.gold_invested
        combined = []
        for uid in list(tower1.upgrades or []) + list(tower2.upgrades or []):
            if uid not in combined:
                combined.append(uid)
        new_tower.upgrades = combined[: new_tower.UPGRADE_CAPACITY]
        new_tower.target_mode = getattr(tower1, "target_mode", "first")
        from core.sniper import COOLING, default_mode, is_sniper
        if is_sniper(new_tower) != is_sniper(tower1):
            # Crossing between sniper and ordinary targeting starts from the new tower's default.
            source = tower2 if is_sniper(tower2) == is_sniper(new_tower) else None
            fallback = getattr(Tower, "default_target_mode", "first") or "first"
            new_tower.target_mode = source.target_mode if source else (default_mode(fallback) if is_sniper(new_tower) else fallback)
        if is_sniper(new_tower) and COOLING in combined:
            new_tower.upgrades = [u for u in combined if u != COOLING][: new_tower.UPGRADE_CAPACITY]
        new_tower.track_direction = getattr(tower1, "track_direction", 0)
        new_tower._calculate_stats()
        from core.tower_paths import inherit
        new_tower.spec_options = inherit(new_tower, tower1, tower2)
        return new_tower

    @staticmethod
    def can_merge(tower1, tower2):
        """Check if two towers can merge (same tier + same type or hybrid tree match)."""
        if tower1.base_type == "Nanite Swarm" or tower2.base_type == "Nanite Swarm":
            return False
        if tower1.get_merge_tier() != tower2.get_merge_tier():
            return False
        if tower1.base_type == tower2.base_type:
            return True
        loader = Tower._data_loader
        if loader:
            pair = tuple(sorted([tower1.base_type, tower2.base_type]))
            for ht in loader.get_hybrid_trees():
                ht_pair = tuple(sorted(ht["parents"]))
                if pair == ht_pair:
                    return True
        return False

    def _configure_egrem_spawning(self):
        from core.swarm_spawn import configure_swarm
        configure_swarm(self)

    def _damage_enemy(self, enemy, raw_dmg, attacker_tags=None):
        """Apply damage; count effective HP removed and kills for per-wave stats."""
        hp_before = max(0, enemy.health)
        mark = (getattr(enemy, "debuffs", None) or {}).get("mark")
        if getattr(self, "spec", None):
            from core.path_traits import before_hit
            raw_dmg = before_hit(self, enemy, raw_dmg)
        killed = enemy.take_damage(raw_dmg, attacker_tags)
        dealt = hp_before - max(0, enemy.health)
        bonus = min(dealt, getattr(enemy, "last_mark_bonus", 0)) if mark else 0
        if bonus and mark.get("source") is not None:
            mark["source"].damage_dealt_this_wave += bonus
            self.damage_dealt_this_wave += dealt - bonus
        else:
            self.damage_dealt_this_wave += dealt
        if dealt > 0:
            game = getattr(self, "game", None)
            pops = getattr(game, "combat_pops", None) if game is not None else None
            if pops is not None:
                pos = enemy.get_position() if hasattr(enemy, "get_position") else None
                if pos:
                    pops.append({
                        "x": pos[0],
                        "y": pos[1],
                        "dmg": int(dealt),
                        "kill": bool(killed),
                        "weak": bool(getattr(enemy, "last_hit_weak", False)),
                        "big": self.fire_type == "Overwatch",
                    })
        if killed:
            self.kills_this_wave += 1
            if mark or getattr(self, "spec", None):
                from core.path_traits import on_kill
                on_kill(self, enemy, mark, attacker_tags)
        return killed

    def _heat_cfg(self):
        from config import HEAT_CONFIG
        return HEAT_CONFIG

    def _cool_heat(self):
        cool = float(self._heat_cfg().get("cool_per_frame", 0.04) or 0)
        if cool > 0 and self.heat > 0:
            self.heat = max(0.0, float(self.heat) - cool)

    def _shot_heat_gain(self):
        gain = float(self._heat_cfg().get("heat_per_shot", 0.8) or 0)
        for uid in self.upgrades:
            gain += float(UPGRADE_DEFS.get(uid, {}).get("heat_delta", 0) or 0)
        return gain

    def _commit_shot(self):
        """Apply heat from a real shot. Overheat adds cooldown after fire_rate."""
        cfg = self._heat_cfg()
        self.max_heat = float(cfg.get("max_heat", self.max_heat) or self.max_heat)
        self.heat = min(self.max_heat, max(0.0, float(self.heat) + self._shot_heat_gain()))
        extra = 0
        if self.heat >= self.max_heat:
            self.heat = self.max_heat
            extra = int(cfg.get("overheat_cooldown", 12) or 0)
        self.cooldown = int(self.fire_rate) + extra

    def _stun_enemy(self, enemy):
        from config import STUN_CONFIG
        frames = int(STUN_CONFIG.get("stun_frames", 36) or 0)
        if frames > 0 and enemy is not None and getattr(enemy, "alive", False):
            enemy.apply_debuff("stun", 1, frames)

    def _apply_stun_upgrades(self, hit_enemies, game):
        hits = [e for e in (hit_enemies or []) if e is not None and getattr(e, "alive", False)]
        if "charge_2" in self.upgrades:
            stunned = set()
            aoe = self._enemies_in_range(game, self.range) if self.fire_type == "Ball" else hits
            for enemy in aoe:
                self._stun_enemy(enemy)
                stunned.add(id(enemy))
            for enemy in hits:
                if id(enemy) not in stunned:
                    self._stun_enemy(enemy)
        if "filter_2" in self.upgrades:
            for enemy in hits:
                self._stun_enemy(enemy)

    def update(self, enemies, current_frame, game):
        from core.latch_convert import tower_is_soaking
        if tower_is_soaking(game, self):
            if self.beam_lock is not None:
                from core.neural import reset
                reset(self)
            if self.cooldown > 0:
                self.cooldown -= 1
            self._cool_heat()
            return None

        if 'stun' in self.status_effects and self.status_effects['stun'] > 0:
            self.status_effects['stun'] -= 1
            return None

        self._cool_heat()
        if self.cooldown > 0:
            self.cooldown -= 1
            return None

        attacker_tags = self.get_effective_traits() if hasattr(self, "get_effective_traits") else self.get_traits()
        spec = None
        if getattr(self, "spec", None):
            from core import tower_paths
            spec = tower_paths.pid(self)

        if self.fire_type == "Spawner":
            remaining = int(getattr(self, "egrem_spawn_budget", 0) or 0) - int(getattr(self, "egrem_spawned_this_wave", 0) or 0)
            if remaining > 0 and getattr(self, "egrem_spawn_interval", 0) > 0:
                self.egrem_spawn_timer -= 1
                if self.egrem_spawn_timer <= 0:
                    from core.swarm_spawn import pick_enemy_type
                    self.egrem_spawn_timer = self.egrem_spawn_interval
                    enemy_type = pick_enemy_type(getattr(self, "egrem_lineages", None), self.merge_generation)
                    game.spawn_enemy_at_position(enemy_type, self.x, self.y, game.round_num)
                    self.egrem_spawned_this_wave = int(getattr(self, "egrem_spawned_this_wave", 0) or 0) + 1
            return None

        elif self.fire_type == "Radius":
            # Damage all enemies in range each frame
            killed_any = False
            hit = []
            for dy in range(-int(self.range), int(self.range) + 1):
                for dx in range(-int(self.range), int(self.range) + 1):
                    if abs(dx) + abs(dy) > self.range:
                        continue
                    nx, ny = self.x + dx, self.y + dy
                    if 0 <= nx < len(game.enemy_grid[0]) and 0 <= ny < len(game.enemy_grid):
                        for e in game.enemy_grid[ny][nx][:]:  # copy to avoid modification issues
                            if e.alive and not e.leaked:
                                hit.append(e)
                                killed = self._damage_enemy(e, self.dmg, attacker_tags)
                                if killed:
                                    killed_any = True
            if hit:
                self._commit_shot()
                self._apply_stun_upgrades(hit, game)
            return (None, killed_any) if killed_any else None

        elif self.fire_type == "Scan":
            from core.scanner import apply_mark, pick_mark_targets, tower_profile
            self._calculate_stats()  # pick up live Dev Tools edits
            profile = tower_profile(self)
            seen = self._enemies_in_range(game, self.range)
            mode = tower_paths.scan_mode(self, seen) if spec else self.target_mode
            targets = pick_mark_targets(seen, mode, profile)
            if not targets:
                return None
            for target in targets:
                apply_mark(target, profile, self)
                if spec:
                    tower_paths.after_mark(self, target, profile)
            self.cooldown = max(0, profile["pulse"] - 1)  # the firing frame counts toward the gap
            self.last_shot_target = targets[0].get_position()
            self.last_shot_targets = [tgt.get_position() for tgt in targets if tgt.get_position()]
            self.last_shot_frame = current_frame
            self.last_shot_style = "scan_pulse"
            return None

        elif self.fire_type == "Track":
            # Chain relay: from the aimed tile, hit every enemy along the path both ways.
            killed_any = False
            hit = []
            dx, dy = self.aim_delta()
            adjacent_x = self.x + dx
            adjacent_y = self.y + dy
            grid = game.enemy_grid
            path = getattr(game, "path", None)
            if not path:
                path = next((e.path for e in enemies if getattr(e, "path", None)), None)
            tiles = self.chain_tiles(path)
            focus = tower_paths.focus(self, game, tiles) if spec else None
            for cx, cy in tiles:
                if 0 <= cx < len(grid[0]) and 0 <= cy < len(grid):
                    for e in grid[cy][cx][:]:
                        if e.alive and not e.leaked:
                            hit.append(e)
                            if spec:
                                killed_any |= bool(tower_paths.area_hit(self, e, attacker_tags, first=e is focus))
                            elif self._damage_enemy(e, self.dmg, attacker_tags):
                                killed_any = True
            if hit:
                self._commit_shot()
                self._apply_stun_upgrades(hit, game)
                self.last_chain_frame = current_frame
            else:
                self.cooldown = self.fire_rate
            self.last_shot_target = (adjacent_x, adjacent_y)
            self.last_shot_targets = [e.get_position() for e in hit if e.get_position()] or [(adjacent_x, adjacent_y)]
            self.last_shot_frame = current_frame
            self.last_shot_style = "tile_pulse"
            return (None, killed_any) if killed_any else None

        elif self.fire_type == "DirectionalBeam":
            # Pierce: damage EVERY living enemy on each tile along the aim line
            # out to max range (no early exit after first contact).
            killed_any = False
            hit_any = False
            hit = []
            # Indices match inspector labels: 0=W, 1=E, 2=N, 3=S
            directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]
            dx, dy = directions[self.track_direction % 4]
            beam_range = max(1, int(self.range))
            if spec:
                for nx, ny in tower_paths.line_tiles(self, len(game.enemy_grid[0]), len(game.enemy_grid)):
                    for e in game.enemy_grid[ny][nx][:]:
                        if e.alive and not e.leaked:
                            killed_any |= bool(tower_paths.area_hit(self, e, attacker_tags, first=not hit))
                            hit_any = True
                            hit.append(e)
            for dist in range(1, 1 if spec else beam_range + 1):
                nx = self.x + dx * dist
                ny = self.y + dy * dist
                if not (0 <= nx < len(game.enemy_grid[0]) and 0 <= ny < len(game.enemy_grid)):
                    break
                for e in game.enemy_grid[ny][nx][:]:
                    if e.alive and not e.leaked:
                        hit_any = True
                        hit.append(e)
                        killed = self._damage_enemy(e, self.dmg, attacker_tags)
                        if killed:
                            killed_any = True
            if hit_any:
                self._commit_shot()
                self._apply_stun_upgrades(hit, game)
            else:
                self.cooldown = self.fire_rate
            # Visual: flame beam always reaches max range in aim direction
            end_x = self.x + dx * beam_range
            end_y = self.y + dy * beam_range
            self.last_shot_target = (end_x, end_y)
            self.last_shot_targets = [(end_x, end_y)]
            self.last_shot_frame = current_frame
            self.last_shot_style = "flame_beam"
            return (None, killed_any) if (killed_any or hit_any) else None

        elif self.fire_type in ("Beam", "TargetBeam"):
            from core.neural import fire
            return fire(self, current_frame, game, attacker_tags)

        elif self.fire_type == "Overwatch":
            from core.sniper import fire
            return fire(self, current_frame, game, attacker_tags)

        elif spec and self.fire_type == "Ball":
            return tower_paths.fire_plasma(self, current_frame, game, attacker_tags)

        else:  # Ball / Plasma burst
            from config import TOWER_CONFIG
            from core.targeting import pick_targets
            burst = max(1, int(TOWER_CONFIG.get("plasma_burst_count", 3) or 1))
            targets = pick_targets(self._enemies_in_range(game, self.range), self.target_mode, burst)
            if not targets:
                return None
            killed_any = False
            for target in targets:
                killed = self._damage_enemy(target, self.dmg, attacker_tags)
                if killed:
                    killed_any = True
            self._commit_shot()
            self._apply_stun_upgrades(targets, game)
            self.last_shot_target = targets[0].get_position()
            self.last_shot_targets = [tgt.get_position() for tgt in targets if tgt.get_position()]
            self.last_shot_frame = current_frame
            self.last_shot_style = "burst"
            return (targets[0], killed_any)

    def uses_target_mode(self) -> bool:
        return self.fire_type in ("Beam", "TargetBeam", "Ball", "Scan", "Overwatch")

    AIM_DELTAS = ((-1, 0), (1, 0), (0, -1), (0, 1))  # W, E, N, S

    def aim_delta(self):
        idx = int(getattr(self, "track_direction", 0) or 0) % 4
        return self.AIM_DELTAS[idx]

    def hit_shape_kind(self):
        """Live overlay family: diamond | line | tile | none."""
        if self.fire_type in ("Overwatch", "Spawner"):
            return "none"
        if self.fire_type == "Track":
            return "tile"
        if self.fire_type == "DirectionalBeam":
            return "line"
        return "diamond"

    def chain_reach(self):
        from core.scanner import chain_reach
        reach = chain_reach(self.merge_generation)
        if getattr(self, "spec", None):
            from core import tower_paths
            return tower_paths.chain_reach(self, reach)
        return reach

    def chain_tiles(self, path, origin=None):
        """Router chain in walking order, starting from the aimed tile."""
        from core.scanner import chain_tiles
        ox, oy = origin if origin is not None else (self.x, self.y)
        dx, dy = self.aim_delta()
        return chain_tiles(path, (ox + dx, oy + dy), self.chain_reach())

    def hit_tiles(self, width, height, origin=None, path=None):
        """Tiles the live shot can hit from origin (defaults to this tower)."""
        ox, oy = origin if origin is not None else (self.x, self.y)
        kind = self.hit_shape_kind()
        if kind == "none":
            return []
        tiles = []
        if kind == "tile":
            dx, dy = self.aim_delta()
            nx, ny = ox + dx, oy + dy
            if 0 <= nx < width and 0 <= ny < height:
                tiles.append((nx, ny))  # the aimed tile stays first
                if path is None:
                    path = getattr(getattr(self, "game", None), "path", None)
                for cell in self.chain_tiles(path, (ox, oy)):
                    if cell != (nx, ny) and 0 <= cell[0] < width and 0 <= cell[1] < height:
                        tiles.append(cell)
            return tiles
        if kind == "line":
            if getattr(self, "spec", None):
                from core.tower_paths import line_tiles
                return line_tiles(self, width, height, (ox, oy))
            dx, dy = self.aim_delta()
            for dist in range(1, max(1, int(self.range)) + 1):
                nx, ny = ox + dx * dist, oy + dy * dist
                if not (0 <= nx < width and 0 <= ny < height):
                    break
                tiles.append((nx, ny))
            return tiles
        reach = max(0, int(self.range))
        for dy in range(-reach, reach + 1):
            for dx in range(-reach, reach + 1):
                if abs(dx) + abs(dy) > reach:
                    continue
                nx, ny = ox + dx, oy + dy
                if 0 <= nx < width and 0 <= ny < height:
                    tiles.append((nx, ny))
        return tiles

    def cycle_target_mode(self) -> str:
        from core.targeting import next_mode
        self.set_target_mode(next_mode(getattr(self, "target_mode", "first")))
        return self.target_mode

    def set_target_mode(self, mode):
        if mode != getattr(self, "target_mode", "first") and getattr(self, "beam_lock", None) is not None:
            from core.neural import reset
            reset(self)
        self.target_mode = mode

    def _enemies_in_range(self, game, reach):
        found = []
        reach = max(0, int(reach))
        for dy in range(-reach, reach + 1):
            for dx in range(-reach, reach + 1):
                if abs(dx) + abs(dy) > reach:
                    continue
                nx, ny = self.x + dx, self.y + dy
                if 0 <= nx < len(game.enemy_grid[0]) and 0 <= ny < len(game.enemy_grid):
                    for e in game.enemy_grid[ny][nx]:
                        if e.alive and not e.leaked:
                            found.append(e)
        return found

    def can_be_latched(self):
        """Assimilators stick to base and hybrid. Pure merges and egrems are immune."""
        return self.get_merge_type() not in ("pure", "egrem")

    def camouflage_repels(self):
        """
        Check if this tower's camouflage repels assimilators.

        Returns:
            bool: True if camouflage is active and repels assimilators
        """
        # Camouflage is a meta-unlock that makes pure towers repel assimilators
        # Check if game has the enable_camouflage meta-unlock active
        if hasattr(self, 'game') and self.game and hasattr(self.game, 'meta_unlocks_active'):
            return 'enable_camouflage' in self.game.meta_unlocks_active and self.can_be_latched() is False
        return False