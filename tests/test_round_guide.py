"""Round Guide preview + intel fog-of-war."""
from config import ADAPTATION_CONFIG, INTEL_CONFIG, REWARD_CONFIG
from core.game import Game
from core.wave_manager import WaveManager


def test_unlocked_types_ramp():
    assert WaveManager.unlocked_types_for_wave(1) == ["Drone"]
    assert "Scout" in WaveManager.unlocked_types_for_wave(3)
    assert "Harvester" in WaveManager.unlocked_types_for_wave(5)
    assert "Adaptor" in WaveManager.unlocked_types_for_wave(7)
    assert "Assimilator" in WaveManager.unlocked_types_for_wave(9)


def test_preview_low_intel_hides_types():
    g = Game(minimal_mode=True)
    g.intel = 0
    g.round_num = 1
    preview = g.wave_manager.preview_upcoming()
    assert preview["tier_label"] == "Contact"
    assert len(preview["waves"]) == 1
    entry = preview["waves"][0]
    assert entry["wave"] == 1
    assert entry["count"] >= 1
    if g.sort_orchestrator:
        assert entry["count"] == g.sort_orchestrator.forecast(1)[0]["count"]
    assert entry["composition"] == {}
    assert entry["show_types"] is False


def test_preview_scan_shows_percents():
    g = Game(minimal_mode=True)
    g.intel = 25
    g.round_num = 1
    preview = g.wave_manager.preview_upcoming()
    assert preview["tier_label"] == "Scan"
    entry = preview["waves"][0]
    assert entry["show_types"] is True
    assert entry["show_percents"] is True
    # Orchestrator exact chunk → percent breakdown (may be softened by confidence)
    assert entry["composition"]
    assert set(entry["composition"].keys()) <= set(WaveManager.unlocked_types_for_wave(40))
    assert abs(sum(entry["composition"].values()) - 100.0) < 1.5
    assert entry["is_exact"] is True
    assert "confidence" in preview


def test_preview_horizon_grows_with_intel():
    g = Game(minimal_mode=True)
    g.round_num = 1
    g.intel = 0
    assert len(g.wave_manager.preview_upcoming()["waves"]) == 1
    g.intel = 50
    assert len(g.wave_manager.preview_upcoming()["waves"]) == 2
    g.intel = 75
    assert len(g.wave_manager.preview_upcoming()["waves"]) == 3


def test_loot_countdown():
    g = Game(minimal_mode=True)
    g.round_num = 3
    loot = g.wave_manager.waves_until_loot()
    assert loot["kind"] == "mini_boss"
    assert loot["waves"] == 2  # clear wave 5
    g.round_num = 5
    assert g.wave_manager.waves_until_loot()["waves"] == 0
    g.round_num = 20
    assert g.wave_manager.waves_until_loot()["kind"] == "boss"


def test_add_intel_clamps_and_egrem_gain(monkeypatch):
    g = Game(minimal_mode=True)
    g.intel = 0
    gain = INTEL_CONFIG.get("egrem_intel_gain", 8)
    g.add_intel(gain)
    assert g.intel == gain
    g.add_intel(9999)
    assert g.intel == g.intel_max


def test_round_guide_rect_below_auto():
    from ui.layout import UILayout

    g = Game(minimal_mode=True)
    L = UILayout(g)
    _, _, auto = L.panel_control_rects(show_spl=False)
    guide = L.round_guide_rect(show_spl=False)
    assert guide.y >= auto.bottom
    insp = L.inspector_rect()
    assert insp.y >= guide.y + L.GUIDE_H


def test_compile_identity_visible_at_contact_intel():
    from core.run_setup import RunSetup, DIRECTIVE_BLURBS

    g = Game(minimal_mode=True, run_setup=RunSetup(seed=3, directive_name="PowerSort", directive_hidden=False))
    g.intel = 0
    preview = g.wave_manager.preview_upcoming()
    assert preview["directive_hint"] == "Power Sort"
    assert preview["directive_blurb"] == DIRECTIVE_BLURBS["PowerSort"]
    assert preview["directive_hidden"] is False
    assert preview.get("adaptation_tell") == ""


def test_preview_pure_merge_is_latch_safe():
    from models.tower import Tower

    g = Game(minimal_mode=True)
    pure = Tower.merge_towers(
        Tower(0, 0, "Neural Processor"),
        Tower(0, 0, "Neural Processor"),
    )
    g.towers.append(pure)
    preview = g.wave_manager.preview_upcoming()
    tell = (preview.get("adaptation_tell") or "").lower()
    assert "neural" in tell
    assert preview.get("hybrid_exposure", 0) == 0
    assert pure.can_be_latched() is False


def test_preview_names_hybrid_adaptation(monkeypatch):
    from models.tower import Tower

    monkeypatch.setitem(ADAPTATION_CONFIG, "mode", "swarm")
    g = Game(minimal_mode=True)
    hybrid = Tower.merge_towers(
        Tower(0, 0, "Neural Processor"),
        Tower(0, 0, "Plasma Capacitor"),
    )
    g.towers.append(hybrid)
    preview = g.wave_manager.preview_upcoming()
    tell = preview.get("adaptation_tell") or ""
    lower = tell.lower()
    assert "hybrid" in lower
    assert "neural" in lower
    assert "plasma" in lower
    assert preview["hybrid_exposure"] > 0
    assert "adaptation_tell_next" not in preview


def test_preview_names_every_adapted_lineage(monkeypatch):
    from models.tower import Tower

    monkeypatch.setitem(ADAPTATION_CONFIG, "mode", "swarm")
    g = Game(minimal_mode=True)
    g.towers.extend([
        Tower(0, 0, "Neural Processor"),
        Tower(1, 0, "Neural Processor"),
        Tower(2, 0, "Plasma Capacitor"),
        Tower(3, 0, "Plasma Capacitor"),
    ])
    tell = (g.wave_manager.preview_upcoming().get("adaptation_tell") or "").lower()
    assert "neural" in tell
    assert "plasma" in tell


def test_round_guide_tell_wraps_instead_of_ellipsizing():
    import pygame
    from ui.layout import UILayout
    from ui.text import wrap_lines

    pygame.font.init()
    font_s = pygame.font.SysFont("consolas", 13, bold=True)
    g = Game(minimal_mode=True)
    L = UILayout(g)
    inner_w = L.round_guide_rect(show_spl=False).w - 16
    tell = "Adapted: neural -45% · plasma -45% · thermal -45% · signal -45% · quantum -45% · hybrids -50% · +40% spd"
    lines = wrap_lines(font_s, tell, inner_w, max_lines=4)
    assert len(lines) > 1
    assert all(not line.endswith("...") for line in lines)
    joined = " ".join(lines)
    for token in ("neural", "plasma", "thermal", "signal", "quantum", "hybrids", "spd"):
        assert token in joined


def test_wave_start_toasts_adaptation(monkeypatch):
    from models.tower import Tower

    monkeypatch.setitem(ADAPTATION_CONFIG, "mode", "swarm")
    monkeypatch.setitem(ADAPTATION_CONFIG, "toast", True)
    g = Game(minimal_mode=True)
    hybrid = Tower.merge_towers(
        Tower(0, 0, "Neural Processor"),
        Tower(0, 0, "Plasma Capacitor"),
    )
    g.towers.append(hybrid)
    g.wave_manager.start_next_wave(frame=10, forced=True)
    assert "hybrid" in g.adaptation_tell.lower()
    assert g.adaptation_toast_until == 370
    # This wave's tell stays frozen even if the board changes mid-combat
    g.towers.append(hybrid)
    mid = g.wave_manager.preview_upcoming()
    assert mid["adaptation_tell"] == g.adaptation_tell
    next_tell = (mid.get("adaptation_tell_next") or "").lower()
    assert "hybrid" in next_tell
    assert mid["adaptation_tell_next"] != mid["adaptation_tell"]


def test_combat_next_tell_clears_when_grid_empties():
    from models.tower import Tower

    g = Game(minimal_mode=True)
    hybrid = Tower.merge_towers(
        Tower(0, 0, "Neural Processor"),
        Tower(0, 0, "Plasma Capacitor"),
    )
    g.towers.append(hybrid)
    g.wave_manager.start_next_wave(frame=10, forced=True)
    g.towers.clear()
    mid = g.wave_manager.preview_upcoming()
    assert mid["adaptation_tell"] == g.adaptation_tell
    assert mid.get("adaptation_tell_next") == ""

