# ==============================
# ENEMY
# ==============================
class Enemy:
    TYPES = {
        "Drone":       {"health": 10, "speed": 10, "difficulty": 1, "first_wave": 1, "latch_eligible": False, "display": "Drone", "symbol": "D"},
        "Scout":       {"health": 8,  "speed": 6,  "difficulty": 1, "first_wave": 3, "latch_eligible": False, "display": "Scout", "symbol": "S"},
        "Harvester":   {"health": 15, "speed": 12, "difficulty": 2, "first_wave": 5, "latch_eligible": False, "display": "Harvester", "symbol": "H"},
        "Adaptor":     {"health": 20, "speed": 8,  "difficulty": 2, "first_wave": 7, "latch_eligible": False, "display": "Adaptor", "symbol": "A"},
        "Assimilator": {"health": 25, "speed": 10, "difficulty": 3, "first_wave": 9, "latch_eligible": True,  "display": "Assimilator", "symbol": "X"},
    }

    # Add base_xp when not in minimal mode
    @classmethod
    def init_for_minimal_mode(cls, minimal_mode):
        if not minimal_mode:
            cls.TYPES["Drone"]["base_xp"] = 5
            cls.TYPES["Scout"]["base_xp"] = 5
            cls.TYPES["Harvester"]["base_xp"] = 10
            cls.TYPES["Adaptor"]["base_xp"] = 15
            cls.TYPES["Assimilator"]["base_xp"] = 20

    def __init__(self, path, enemy_type="Drone", wave_num=1, is_egrem_spawned=False, web_mode=False):
        self.path = path
        self.position_index = 0
        self.enemy_type = enemy_type if enemy_type in self.TYPES else "Drone"
        self.wave_num = wave_num
        self.alive = True
        self.leaked = False
        self.move_counter = 0.0
        self.is_egrem_spawned = is_egrem_spawned
        self.debuffs = {}
        self.stun_immune_frames = 0
        self.jam_immune_frames = 0
        self.last_mark_bonus = 0    # extra HP the last hit removed because of a mark
        self.resistances = {}  # tag -> damage multiplier (< 1.0 = resistant)
        self.speed_mult = 1.0  # adaptation speed modifier
        self.web_mode = web_mode
        self._calculate_stats()

    def _calculate_stats(self):
        from data.units import WEB_MODE_CONFIG
        from config import WAVE_CONFIG
        base_stats = self.TYPES.get(self.enemy_type, self.TYPES["Drone"])
        difficulty = base_stats["difficulty"]
        hp_scale = float(WAVE_CONFIG.get("hp_scale_per_wave", 3.5))
        hp_mult = float(WAVE_CONFIG.get("hp_mult", 1.0))
        wave_scale = 1.0 + (self.wave_num - 1) * hp_scale * difficulty

        # Apply web mode scaling if enabled
        web_scale = WEB_MODE_CONFIG["enemy_scale"] if self.web_mode else 1.0

        self.max_health = int(base_stats["health"] * wave_scale * web_scale * hp_mult)
        self.health = self.max_health
        self.move_speed = int(base_stats["speed"] * web_scale)
        self.difficulty = difficulty
        self.display_name = base_stats["display"]
        self.symbol = base_stats["symbol"]

    def tick_stun(self):
        """Advance stun and post-stun immunity by one frame. True while stunned."""
        if "stun" in self.debuffs:
            self.debuffs["stun"]["frames_left"] -= 1
            if self.debuffs["stun"]["frames_left"] <= 0:
                del self.debuffs["stun"]
                from config import STUN_CONFIG
                self.stun_immune_frames = max(0, int(STUN_CONFIG.get("immune_frames", 84) or 0))
            return True
        if self.stun_immune_frames > 0:
            self.stun_immune_frames -= 1
        return False

    def tick_mark(self):
        if self.jam_immune_frames > 0 or "mark" in self.debuffs or "jam" in self.debuffs:
            from core.scanner import tick_mark
            tick_mark(self)

    def is_jammed(self):
        return "jam" in self.debuffs

    def move(self):
        if not self.alive or self.leaked:
            return
        self.tick_mark()
        if self.tick_stun():
            return
        increment = self.speed_mult
        if 'slow' in self.debuffs:
            slow_pct = self.debuffs['slow']['amount'] / 100.0
            increment *= (1 - slow_pct)
            self.debuffs['slow']['frames_left'] -= 1
            if self.debuffs['slow']['frames_left'] <= 0:
                del self.debuffs['slow']
        self.move_counter += increment
        if self.move_counter >= self.move_speed:
            self.move_counter -= self.move_speed
            self.position_index += 1
            if self.position_index >= len(self.path):
                self.leaked = True
                self.alive = False

    def get_position(self):
        if 0 <= self.position_index < len(self.path):
            return self.path[self.position_index]
        return None

    def take_damage(self, dmg, attacker_tags=None):
        """Apply damage, optionally reduced by resistances matching attacker_tags."""
        self.last_mark_bonus = 0
        mark = self.debuffs.get("mark")
        if mark is not None:
            from core.scanner import marked_mult
            base = int(dmg * self.get_resistance(attacker_tags)) if attacker_tags else dmg
            resist = Enemy.get_resistance(self, attacker_tags)
            shield = self.shield_mult(attacker_tags) if attacker_tags and getattr(self, "attuned", False) else 1.0
            dmg = int(round(dmg * marked_mult(mark, resist, shield), 6))
            self.last_mark_bonus = max(0, min(self.health, dmg) - min(self.health, base))
        elif attacker_tags:
            dmg = int(dmg * self.get_resistance(attacker_tags))
        self.health -= dmg
        if self.health <= 0:
            self.alive = False
            return True
        return False

    def adapt_to_profile(self, profile, resistance_tables=None):
        """Set resistances from strategy profile and ADAPTATION_CONFIG.

        *profile* is a dict[str, float] from StrategyAnalyzer.analyze().
        *resistance_tables* overrides ADAPTATION_CONFIG (tests / rare YAML).
        """
        if not profile:
            return
        from config import ADAPTATION_CONFIG
        from core.strategy_analyzer import others_share
        share = others_share()
        if share <= 0:
            self.resistances = {}
            self.speed_mult = 1.0
            return
        rt = resistance_tables if resistance_tables is not None else ADAPTATION_CONFIG
        hybrid_cfg = rt.get("hybrid_exposure") or ADAPTATION_CONFIG.get("hybrid_exposure", {})
        factor_per_pt = hybrid_cfg.get("factor_per_point", 0.05)
        max_factor = hybrid_cfg.get("max_factor", 0.5)
        target_tags = hybrid_cfg.get("applies_to_tags", ["hybrid"])

        hybrid_exp = profile.get("_hybrid_exposure", 0.0)
        hooks = profile.get("_combat_hooks") or {}
        factor = min(hybrid_exp * factor_per_pt, max_factor) * share

        for tag in target_tags:
            self.resistances[tag] = max(0.3, 1.0 - factor)

        speed_boost = hybrid_cfg.get("speed_boost_per_point", 0.02)
        max_speed_boost = hybrid_cfg.get("max_speed_boost", 0.4)
        speed_mult = float(hooks.get("hybrid_speed_mult", 1.0))
        self.speed_mult = 1.0 + min(hybrid_exp * speed_boost * speed_mult, max_speed_boost) * share

        from core.strategy_analyzer import lineage_scores, lineage_factor
        lin_cfg = rt.get("lineage")
        if lin_cfg is None:
            lin_cfg = ADAPTATION_CONFIG.get("lineage") or {}
        for tag, score in lineage_scores(profile).items():
            lin_factor = lineage_factor(score, lin_cfg, hooks) * share
            if lin_factor > 0:
                self.resistances[tag] = max(0.3, 1.0 - lin_factor)

    def get_resistance(self, attacker_tags):
        """Return combined damage multiplier given the attacker's trait tags.

        Multipliers stack multiplicatively; lower = more resistant.
        """
        if not self.resistances or not attacker_tags:
            return 1.0
        mult = 1.0
        if "hybrid" in attacker_tags:
            # Hybrid resistance once, plus only the strongest parent lineage resistance.
            from core.strategy_analyzer import lineage_tag_map
            lineages = set(lineage_tag_map().values())
            worst = 1.0
            for tag in set(attacker_tags):
                if tag in self.resistances:
                    if tag in lineages:
                        worst = min(worst, self.resistances[tag])
                    else:
                        mult *= self.resistances[tag]
            return mult * worst
        for tag in attacker_tags:
            if tag in self.resistances:
                mult *= self.resistances[tag]
        return mult

    def apply_debuff(self, debuff_type, amount, duration):
        if debuff_type == "stun" and ("stun" in self.debuffs or self.stun_immune_frames > 0):
            return  # a stun cannot be refreshed or chained
        if debuff_type not in self.debuffs:
            self.debuffs[debuff_type] = {'amount': amount, 'frames_left': duration}
        else:
            if duration > self.debuffs[debuff_type]['frames_left']:
                self.debuffs[debuff_type]['frames_left'] = duration
            self.debuffs[debuff_type]['amount'] = max(self.debuffs[debuff_type]['amount'], amount)