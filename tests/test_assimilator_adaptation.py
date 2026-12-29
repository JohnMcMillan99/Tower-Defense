"""Assimilators own adaptation: tuning, weakness, retune, and the swarm-mode switch."""
import pytest

from config import ADAPTATION_CONFIG
from core.game import Game
from core.latch_view import assimilator_shield_lines
from core.run_setup import RunSetup
from core.strategy_analyzer import (
    StrategyAnalyzer, others_share, tell_from_profile, tuning_from_profile, weakness_mult,
)
from models.assimilator import Assimilator
from models.enemy import Enemy
from models.tower import Tower

PATH = [(0, 0), (1, 0), (2, 0)]
NEURAL = ["neural"]
PLASMA = ["plasma"]
SHIPPED = (ADAPTATION_CONFIG["others_share"], ADAPTATION_CONFIG["assimilator"]["weakness_mult"])
HYBRID = ["neural", "plasma", "hybrid"]


@pytest.fixture(autouse=True)
def rule(monkeypatch):
    """Fixed numbers so tuning config.py does not break the rule's tests."""
    monkeypatch.setitem(ADAPTATION_CONFIG, "mode", "assimilator")
    monkeypatch.setitem(ADAPTATION_CONFIG, "assimilator", {"weakness_mult": 2.0, "retune_lead": 0.10})
    monkeypatch.setitem(ADAPTATION_CONFIG, "others_share", 0.0)


def _tuned(profile=None, hp=1000):
    a = Assimilator(PATH, 9)
    a.adapt_to_profile(profile if profile is not None else {"neural": 5.0, "plasma": 2.0})
    a.health = a.max_health = hp
    return a


def _hit(enemy, dmg, tags):
    before = enemy.health
    enemy.take_damage(dmg, attacker_tags=tags)
    return before - enemy.health


def _board(*types):
    # Power Sort keeps Assimilators out of the opening waves.
    g = Game(minimal_mode=True, run_setup=RunSetup(seed=1, directive_name="PowerSort"))
    g.towers.extend(Tower(i, 0, t) for i, t in enumerate(types))
    return g


def test_only_assimilators_adapt_when_others_share_is_zero():
    profile = {"neural": 5.0, "_hybrid_exposure": 5.0}
    drone = Enemy(PATH, "Drone", 9)
    drone.adapt_to_profile(profile)
    assert drone.resistances == {}
    assert drone.speed_mult == 1.0
    a = _tuned(profile)
    assert a.tuned_tag == "neural"
    assert a.get_resistance(["hybrid"]) == 0.75
    assert a.speed_mult == 1.1


def test_others_share_scales_resist_and_speed(monkeypatch):
    profile = {"neural": 5.0, "_hybrid_exposure": 5.0}
    monkeypatch.setitem(ADAPTATION_CONFIG, "others_share", 0.5)
    drone = Enemy(PATH, "Drone", 9)
    drone.adapt_to_profile(profile)
    assert drone.resistances["neural"] == pytest.approx(0.85)
    assert drone.resistances["hybrid"] == pytest.approx(0.875)
    assert drone.speed_mult == pytest.approx(1.05)
    assert _tuned(profile).tuned_resist == pytest.approx(0.30)


def test_swarm_mode_keeps_the_whole_wave_rule(monkeypatch):
    monkeypatch.setitem(ADAPTATION_CONFIG, "mode", "swarm")
    profile = {"neural": 5.0, "plasma": 5.0, "_hybrid_exposure": 5.0}
    drone = Enemy(PATH, "Drone", 9)
    a = Assimilator(PATH, 9)
    drone.adapt_to_profile(profile)
    a.adapt_to_profile(profile)
    assert a.attuned is False
    assert a.resistances == drone.resistances
    assert a.speed_mult == drone.speed_mult
    assert a.get_resistance(PLASMA) == pytest.approx(0.70)
    a.health = a.max_health = 1000
    _hit(a, 500, PLASMA)
    assert a.lineage_damage == {}
    assert a.last_hit_weak is False
    assert assimilator_shield_lines(a) == []


def test_tuning_picks_the_top_lineage():
    assert tuning_from_profile({"neural": 2.0, "plasma": 5.0}) == ("plasma", pytest.approx(0.30))
    assert tuning_from_profile({"thermal": 3.0, "signal": 3.0})[0] == "signal"  # ties are stable
    assert tuning_from_profile({"neural": 50.0})[1] == ADAPTATION_CONFIG["lineage"]["max_factor"]


def test_one_tower_leaves_the_shield_untuned():
    a = _tuned(StrategyAnalyzer().analyze(_board("Neural Processor"), force=True))
    assert a.tuned_tag is None
    assert _hit(a, 100, NEURAL) == 100
    assert _hit(a, 100, PLASMA) == 100
    assert a.tuned_tag is None
    assert assimilator_shield_lines(a) == ["Shield: not tuned"]


def test_tuned_line_resists_other_lines_hit_the_weakness_and_hybrids_are_even():
    assert _hit(_tuned(), 100, NEURAL) == 70
    a = _tuned()
    assert _hit(a, 100, PLASMA) == 200
    assert a.last_hit_weak is True
    a = _tuned()
    assert _hit(a, 100, HYBRID) == 100
    assert a.last_hit_weak is False
    assert _hit(_tuned(), 100, ["thermal", "plasma", "hybrid"]) == 200


def test_untagged_damage_is_neutral_and_not_tallied():
    a = _tuned()
    assert _hit(a, 100, None) == 100
    assert _hit(a, 100, ["pure_lineage"]) == 100
    assert a.lineage_damage == {}


def test_retunes_once_another_line_leads_by_the_margin():
    a = _tuned(hp=1000)
    _hit(a, 40, PLASMA)
    assert (a.tuned_tag, a.retune_count) == ("neural", 0)
    _hit(a, 10, PLASMA)
    assert (a.tuned_tag, a.retune_count) == ("plasma", 1)
    assert a.get_resistance(PLASMA) == pytest.approx(0.70)
    assert a.get_resistance(NEURAL) == 2.0


def test_even_damage_does_not_flicker():
    a = _tuned(hp=100_000)
    for _ in range(200):
        _hit(a, 100, NEURAL)
        _hit(a, 100, PLASMA)
    assert 0 < a.retune_count <= 200 * 300 / (0.10 * 100_000)


def test_overkill_is_not_credited():
    a = _tuned(hp=100)
    _hit(a, 20, NEURAL)
    a.take_damage(10_000, attacker_tags=PLASMA)
    assert a.retune_count == 0


def test_hybrid_damage_is_split_between_its_lines():
    a = _tuned(hp=1000)
    _hit(a, 100, HYBRID)
    assert a.lineage_damage == {"neural": 50.0, "plasma": 50.0}
    assert a.tuned_tag == "neural"


def test_directive_hooks_still_shape_the_tuning():
    base = tuning_from_profile({"neural": 5.0})[1]
    assert tuning_from_profile({"neural": 5.0, "_combat_hooks": {"lineage_factor_mult": 1.25}})[1] == pytest.approx(base * 1.25)
    assert tuning_from_profile({"neural": 1.2}) == (None, 0.0)
    assert tuning_from_profile({"neural": 1.2, "_combat_hooks": {"lineage_min_score": 1.0}})[0] == "neural"
    a = _tuned({"_hybrid_exposure": 5.0, "_combat_hooks": {"hybrid_speed_mult": 1.25}})
    assert a.speed_mult == pytest.approx(1.125)


def test_missing_config_keys_fall_back(monkeypatch):
    """Dev Tools presets saved before this rule drop keys they do not know."""
    for key in ("mode", "assimilator", "others_share"):
        monkeypatch.delitem(ADAPTATION_CONFIG, key)
    assert (others_share(), weakness_mult()) == SHIPPED
    a = _tuned()
    _hit(a, 500, PLASMA)
    assert a.attuned is True
    assert a.tuned_tag == "plasma"


def test_tell_speaks_about_assimilators(monkeypatch):
    profile = {"neural": 5.0, "plasma": 3.0, "_hybrid_exposure": 4.0}
    assert tell_from_profile(profile) == (
        "Assimilators: tuned neural -30% · other lines +100% · hybrids -20% · +8% spd"
    )
    monkeypatch.setitem(ADAPTATION_CONFIG, "others_share", 0.5)
    assert tell_from_profile(profile).endswith("+8% spd · Others: neural -15% · plasma -9% · hybrids -10% · +4% spd")
    assert tell_from_profile({"_hybrid_exposure": 4.0}).startswith("Assimilators: hybrids -20%")


def test_toast_is_off_by_default():
    g = _board("Neural Processor", "Neural Processor", "Neural Processor")
    g.round_num = 10
    g.wave_manager.start_next_wave(frame=10, forced=True)
    assert g.adaptation_tell
    assert any(isinstance(e, Assimilator) for e in g.spawn_queue)
    assert not getattr(g, "adaptation_toast_until", 0)


def test_toast_waits_for_a_wave_that_adapts(monkeypatch):
    monkeypatch.setitem(ADAPTATION_CONFIG, "toast", True)
    g = _board("Neural Processor", "Neural Processor", "Neural Processor")
    g.wave_manager.start_next_wave(frame=10, forced=True)
    assert g.adaptation_tell
    assert not any(isinstance(e, Assimilator) for e in g.spawn_queue)
    assert not getattr(g, "adaptation_toast_until", 0)

    g = _board("Neural Processor", "Neural Processor", "Neural Processor")
    g.round_num = 10
    g.wave_manager.start_next_wave(frame=10, forced=True)
    spawned = [e for e in g.spawn_queue if isinstance(e, Assimilator)]
    assert spawned and all(e.tuned_tag == "neural" for e in spawned)
    assert g.adaptation_toast_until == 370

    monkeypatch.setitem(ADAPTATION_CONFIG, "others_share", 0.5)
    g = _board("Neural Processor", "Neural Processor", "Neural Processor")
    g.wave_manager.start_next_wave(frame=10, forced=True)
    assert g.adaptation_toast_until == 370


def test_inspector_names_the_tuning_and_retunes():
    a = _tuned(hp=1000)
    assert assimilator_shield_lines(a) == ["Shield: neural -30%", "Weak: other lines +100%"]
    _hit(a, 100, PLASMA)
    assert assimilator_shield_lines(a) == ["Shield: plasma -30%", "Weak: other lines +100%", "Retuned x1"]


def test_ring_uses_the_tuned_tower_color():
    import pygame
    from ui.renderer import Renderer
    pygame.init()
    g = _board("Neural Processor", "Neural Processor")
    r = Renderer(g)
    assert tuple(r.lineage_color("plasma")) == tuple(r.tower_colors["Plasma Capacitor"])
    a = _tuned(hp=1000)
    for frame, retuned in ((0, None), (5, 0), (500, 0)):
        g.current_frame = frame
        a.retuned_frame = retuned
        r.screen.fill((0, 0, 0))
        r._draw_shield_ring(a, (200, 200), 32)
        radius = max(8, int(32 * 0.62))
        assert r.screen.get_at((200 + radius - 1, 200))[:3] == tuple(r.lineage_color("neural"))[:3]


def test_devtools_switches_between_both_rules():
    from core.devtools import catalog, reset_catalog_for_tests
    reset_catalog_for_tests()
    cat = catalog()
    cat.ensure()
    leaf = next(lf for lf in cat.leaves("adaptation") if lf.path == ("mode",))
    assert leaf.kind == "enum"
    assert tuple(leaf.choices) == ("assimilator", "swarm")
    toast = next(lf for lf in cat.leaves("adaptation") if lf.path == ("toast",))
    assert toast.kind == "bool"
    assert toast.value is False
    cat.set("adaptation", ("toast",), True)
    from config import ADAPTATION_CONFIG
    assert ADAPTATION_CONFIG["toast"] is True
    cat.reset_all()
    assert ADAPTATION_CONFIG["toast"] is False
    reset_catalog_for_tests()
