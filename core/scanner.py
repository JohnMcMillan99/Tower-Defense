"""Interlink Scanner marks and Signal Router chain geometry."""
from __future__ import annotations

from data.upgrades import UPGRADE_DEFS


def _cfg():
    from config import SCANNER_CONFIG
    return SCANNER_CONFIG


def _by_tier(table, tier):
    rows = sorted((int(str(k).lstrip("tT")), v) for k, v in (table or {}).items())
    value = rows[0][1] if rows else 0
    for row_tier, row_value in rows:
        if row_tier <= tier:
            value = row_value
    return value


def seconds(frames):
    from core.sim_clock import SIM_FPS
    return f"{frames / SIM_FPS:.1f}".rstrip("0").rstrip(".") + "s"


def scanner_profile(tier, upgrades=()):
    """Every live Scanner stat at one tier."""
    cfg = _cfg()
    tier = max(0, int(tier or 0))
    cards = [UPGRADE_DEFS.get(uid, {}) for uid in upgrades or ()]
    targets = int(_by_tier(cfg.get("targets"), tier)) + sum(int(c.get("mark_targets", 0) or 0) for c in cards)
    frames = int(cfg.get("mark_frames", 160)) + sum(int(c.get("mark_frames", 0) or 0) for c in cards)
    return {
        "tier": tier,
        "pulse": max(1, int(cfg.get("fast_pulse_frames", 120) if tier >= int(cfg.get("fast_pulse_tier", 2))
                            else cfg.get("pulse_frames", 140))),
        "frames": max(1, frames),
        "range": max(0, int(_by_tier(cfg.get("range"), tier))),
        "targets": max(0, targets),
        "pct": max(0, int(_by_tier(cfg.get("mark_pct"), tier))),
        "strip": min(1.0, max(0.0, float(cfg.get("strip_share", 0.5)))) if tier >= int(cfg.get("strip_tier", 2)) else 0.0,
        "jam": tier >= int(cfg.get("jam_tier", 3)),
        "slow": min(95, max(0, int(cfg.get("slow_pct", 25)))) if tier >= int(cfg.get("slow_tier", 4)) else 0,
    }


def tower_profile(tower):
    from core.tower_paths import scan
    return scan(tower, scanner_profile(tower.merge_generation, tower.upgrades))


def active_mark(enemy):
    return (getattr(enemy, "debuffs", None) or {}).get("mark")


def can_mark(enemy, tier):
    """A lower-tier mark can neither replace nor extend a higher one."""
    mark = active_mark(enemy)
    return mark is None or tier >= mark["tier"]


def pick_mark_targets(enemies, mode, profile):
    """Unmarked (or lower-marked) enemies first, then refreshes, each in target-mode order."""
    from core.targeting import rank_enemies
    tier = profile["tier"]
    ranked = [e for e in rank_enemies(enemies, mode) if can_mark(e, tier)]
    fresh = [e for e in ranked if active_mark(e) is None or active_mark(e)["tier"] < tier]
    held = [e for e in ranked if active_mark(e) is not None and active_mark(e)["tier"] == tier]
    return (fresh + held)[: profile["targets"]]


def apply_mark(enemy, profile, source=None):
    if not can_mark(enemy, profile["tier"]):
        return False
    old = active_mark(enemy)
    frames = profile["frames"]
    if old is not None and old["tier"] == profile["tier"]:
        frames = max(frames, old["frames_left"])
    enemy.debuffs["mark"] = {
        "amount": profile["pct"],
        "frames_left": frames,
        "tier": profile["tier"],
        "strip": profile["strip"],
        "source": source,
    }
    if profile["slow"] > 0:
        enemy.apply_debuff("slow", profile["slow"], frames)
    # One jam window lasts a single mark duration, so refreshes cannot hold it open.
    if (profile["jam"] and getattr(enemy, "enemy_type", "") == "Assimilator"
            and "jam" not in enemy.debuffs and getattr(enemy, "jam_immune_frames", 0) <= 0):
        enemy.debuffs["jam"] = {"amount": 1, "frames_left": profile["frames"]}
    return True


def _end_jam(enemy):
    enemy.debuffs.pop("jam", None)
    enemy.jam_immune_frames = max(0, int(_cfg().get("jam_immune_frames", 160)))


def tick_mark(enemy):
    """Advance mark, jam, and jam immunity by one frame."""
    debuffs = enemy.debuffs
    if enemy.jam_immune_frames > 0:
        enemy.jam_immune_frames -= 1
    jam = debuffs.get("jam")
    if jam is not None:
        jam["frames_left"] -= 1
        if jam["frames_left"] <= 0:
            _end_jam(enemy)
    mark = debuffs.get("mark")
    if mark is not None:
        mark["frames_left"] -= 1
        if mark["frames_left"] <= 0:
            del debuffs["mark"]
            if "jam" in debuffs and not debuffs["jam"].get("free"):
                _end_jam(enemy)


def retune_mult(enemy):
    if "jam" in enemy.debuffs:
        return max(0.0, float(_cfg().get("jam_retune_mult", 2.0)))
    return 1.0


def marked_mult(mark, resist, shield=1.0):
    """Damage multiplier on a marked enemy. The mark and a weakness bonus do not stack."""
    keep = 1.0 - mark["strip"]
    bonus = 1.0 + mark["amount"] / 100.0
    if resist < 1.0:
        resist = 1.0 - (1.0 - resist) * keep
    if shield < 1.0:
        shield = 1.0 - (1.0 - shield) * keep
    if shield > 1.0:
        return resist * max(shield, bonus)
    return resist * shield * bonus


def effect_names(profile):
    cfg = _cfg()
    out = []
    if profile["strip"] > 0:
        out.append(f"Strip {round(profile['strip'] * 100)}% resist")
    if profile["jam"]:
        out.append(f"Jam latch, retune x{float(cfg.get('jam_retune_mult', 2.0)):g}")
    if profile["slow"] > 0:
        out.append(f"Slow {profile['slow']}%")
    return out


def next_unlock(tier):
    cfg = _cfg()
    ahead = sorted((int(cfg.get(key, 0)), name) for key, name in
                   (("strip_tier", "Strip"), ("jam_tier", "Jam"), ("slow_tier", "Slow"))
                   if int(cfg.get(key, 0)) > tier)
    return f"T{ahead[0][0]} unlocks {ahead[0][1]}" if ahead else ""


def summary_line(profile):
    return f"+{profile['pct']}% taken · {profile['targets']} target{'s' if profile['targets'] != 1 else ''}"


def timing_line(profile):
    return f"Mark {seconds(profile['frames'])} · pulse {seconds(profile['pulse'])}"


def inspector_lines(tower):
    profile = tower_profile(tower)
    lines = [summary_line(profile), timing_line(profile), *effect_names(profile)]
    upcoming = next_unlock(profile["tier"])
    if upcoming:
        lines.append(upcoming)
    return lines


def enemy_lines(enemy):
    mark = active_mark(enemy)
    if mark is None:
        return []
    text = f"Marked +{mark['amount']}% · {seconds(mark['frames_left'])}"
    extra = []
    if mark["strip"] > 0:
        extra.append("stripped")
    if "jam" in enemy.debuffs:
        extra.append("jammed")
    return [text] + ([" · ".join(extra).capitalize()] if extra else [])


def chain_reach(tier):
    from core.neural import tier_range
    return tier_range("Signal Router", tier) or 0


def chain_tiles(path, entry, reach):
    """Path tiles within reach of entry, in walking order. Just entry when it is off the path."""
    entry = tuple(entry)
    for i, cell in enumerate(path or ()):
        if tuple(cell) == entry:
            return [tuple(c) for c in path[max(0, i - reach): i + reach + 1]]
    return [entry]
