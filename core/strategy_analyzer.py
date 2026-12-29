class StrategyAnalyzer:
    """Aggregates placed-tower trait tags into an exposure profile used by enemy adaptation."""

    def __init__(self):
        self._cached_profile = {}
        self._last_analyzed_wave = -1

    def analyze(self, game, force=False):
        """Build an exposure dict from all placed towers' trait tags.

        Returns dict[str, float] mapping each tag to its weighted exposure score.
        Recomputes every ADAPTATION_CONFIG.recompute_every_n_waves (1 = each wave start)
        unless *force* is True.
        """
        from config import ADAPTATION_CONFIG
        n = max(1, int(ADAPTATION_CONFIG.get("recompute_every_n_waves", 1)))
        if not force and game.round_num == self._last_analyzed_wave and self._cached_profile:
            return self._cached_profile
        if not force and n > 1 and self._cached_profile and game.round_num % n != 0:
            return self._cached_profile

        exposure = {}
        tier = ADAPTATION_CONFIG.get("tier") or {}
        base_w = float(tier.get("base_weight", 1.0))
        per_g = float(tier.get("per_generation", 1.0))
        for tower in game.towers:
            traits = tower.get_traits()
            weight = base_w + tower.merge_generation * per_g
            for tag in traits:
                exposure[tag] = exposure.get(tag, 0.0) + weight

        hybrid_score = 0.0
        pure_score = 0.0
        for tower in game.towers:
            if tower.get_merge_type() == "hybrid":
                hybrid_score += 1.0 + tower.merge_generation
            elif tower.get_merge_type() == "pure" and tower.merge_generation >= 1:
                pure_score += 1.0 + tower.merge_generation
        exposure["_hybrid_exposure"] = hybrid_score
        exposure["_pure_exposure"] = pure_score
        exposure["_tower_count"] = float(len(game.towers))
        self._apply_lineage_dominance(exposure, tier)

        self._cached_profile = exposure
        self._last_analyzed_wave = game.round_num
        return exposure

    @staticmethod
    def _apply_lineage_dominance(exposure, tier):
        """Same-line boards get extra lineage score so mixing tiers/types is the answer."""
        tags = set(lineage_tag_map().values())
        total = sum(float(exposure.get(tag, 0) or 0) for tag in tags)
        if total <= 0:
            return
        share_cut = float(tier.get("dominate_share", 0.65))
        mult = float(tier.get("dominate_mult", 1.35))
        dominated = None
        for tag in tags:
            score = float(exposure.get(tag, 0) or 0)
            if score / total >= share_cut:
                exposure[tag] = score * mult
                dominated = tag
        if dominated:
            exposure["_tier_dominate"] = dominated


def lineage_tag_map():
    from config import ADAPTATION_CONFIG
    return dict((ADAPTATION_CONFIG.get("lineage") or {}).get("tags") or {})


def lineage_scores(profile):
    tags = set(lineage_tag_map().values())
    out = {}
    for key, value in (profile or {}).items():
        if key in tags:
            out[key] = float(value)
    return out


def lineage_factor(score, cfg=None, hooks=None):
    from config import ADAPTATION_CONFIG
    cfg = dict(cfg if cfg is not None else (ADAPTATION_CONFIG.get("lineage") or {}))
    hooks = hooks or {}
    if "lineage_min_score" in hooks:
        cfg["min_score"] = hooks["lineage_min_score"]
    if float(score) < float(cfg.get("min_score", 1.5)):
        return 0.0
    factor = min(
        float(score) * float(cfg.get("factor_per_point", 0.06)),
        float(cfg.get("max_factor", 0.45)),
    )
    factor *= float(hooks.get("lineage_factor_mult", 1.0))
    return min(factor, float(cfg.get("max_factor", 0.45)))


def assimilators_adapt() -> bool:
    """True when adaptation belongs to Assimilators, False for the whole-swarm rule."""
    from config import ADAPTATION_CONFIG
    return ADAPTATION_CONFIG.get("mode", "assimilator") != "swarm"


def adaptation_toast() -> bool:
    """Mid-screen wave-start popup. Off by default; Round Guide still shows the tell."""
    from config import ADAPTATION_CONFIG
    return bool(ADAPTATION_CONFIG.get("toast", False))


def others_share() -> float:
    """Share of the swarm-wide resist and speed that ordinary enemies use."""
    from config import ADAPTATION_CONFIG
    if not assimilators_adapt():
        return 1.0
    return max(0.0, float(ADAPTATION_CONFIG.get("others_share", 0.75)))


def weakness_mult() -> float:
    from config import ADAPTATION_CONFIG
    cfg = ADAPTATION_CONFIG.get("assimilator") or {}
    return float(cfg.get("weakness_mult", 1.5))


def tuning_from_profile(profile):
    """(lineage, resist) an Assimilator spawns with. (None, 0.0) if the board is too small to read."""
    scores = lineage_scores(profile)
    if not scores:
        return None, 0.0
    tag, score = min(scores.items(), key=lambda item: (-item[1], item[0]))
    factor = lineage_factor(score, hooks=(profile or {}).get("_combat_hooks"))
    return (tag, factor) if factor > 0 else (None, 0.0)


def hybrid_exposure_factors(profile):
    """(resist, speed bonus) from hybrid exposure at wave start."""
    from config import ADAPTATION_CONFIG
    cfg = ADAPTATION_CONFIG.get("hybrid_exposure") or {}
    hybrid = float((profile or {}).get("_hybrid_exposure", 0) or 0)
    hooks = (profile or {}).get("_combat_hooks") or {}
    resist = min(hybrid * float(cfg.get("factor_per_point", 0.05)), float(cfg.get("max_factor", 0.5)))
    speed = min(
        hybrid * float(cfg.get("speed_boost_per_point", 0.02)) * float(hooks.get("hybrid_speed_mult", 1.0)),
        float(cfg.get("max_speed_boost", 0.4)),
    )
    return resist, speed


def tell_from_profile(profile) -> str:
    """HUD tell matching adapt_to_profile math. Empty if the swarm has nothing to answer."""
    if not profile:
        return ""
    if assimilators_adapt():
        return _assimilator_tell(profile)
    return _swarm_tell(profile)


def _assimilator_tell(profile) -> str:
    tag, factor = tuning_from_profile(profile)
    parts = []
    if tag:
        parts.append(f"Assimilators: tuned {tag} -{int(round(factor * 100))}%")
        bonus = int(round((weakness_mult() - 1.0) * 100))
        if bonus > 0:
            parts.append(f"other lines +{bonus}%")
    resist, speed = hybrid_exposure_factors(profile)
    if resist > 0:
        parts.append(f"hybrids -{int(round(resist * 100))}%" if parts else f"Assimilators: hybrids -{int(round(resist * 100))}%")
    if speed > 0:
        parts.append(f"+{int(round(speed * 100))}% spd")
    share = others_share()
    others = _resist_tell(profile, "Others", share) if share > 0 else ""
    if others:
        parts.append(others)
    if parts:
        return " · ".join(parts)
    if float(profile.get("_pure_exposure", 0) or 0) > 0:
        return "Pure lines latch-safe"
    return ""


def _swarm_tell(profile) -> str:
    text = _resist_tell(profile, "Adapted", 1.0)
    if text:
        return text
    if float(profile.get("_pure_exposure", 0) or 0) > 0:
        return "Pure lines latch-safe"
    return ""


def _resist_tell(profile, label, share) -> str:
    """Every resisted lineage plus hybrid resist and speed, scaled like Enemy.adapt_to_profile."""
    from config import ADAPTATION_CONFIG
    lin_cfg = ADAPTATION_CONFIG.get("lineage") or {}
    hooks = (profile or {}).get("_combat_hooks") or {}
    adapted = []
    for tag, score in lineage_scores(profile).items():
        factor = lineage_factor(score, lin_cfg, hooks) * share
        if factor > 0:
            adapted.append((score, tag, factor))
    adapted.sort(key=lambda item: (-item[0], item[1]))

    parts = [f"{tag} -{int(round(factor * 100))}%" for _score, tag, factor in adapted]
    resist, speed = hybrid_exposure_factors(profile)
    resist_pct = int(round(resist * share * 100))
    speed_pct = int(round(speed * share * 100))
    if resist_pct > 0:
        parts.append(f"hybrids -{resist_pct}%")
    if speed_pct > 0:
        parts.append(f"+{speed_pct}% spd")
    return f"{label}: " + " · ".join(parts) if parts else ""
