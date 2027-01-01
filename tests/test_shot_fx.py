"""Plasma split orb and Scanner sweep drawing."""
import pygame

from core.game import Game
from core.scanner import apply_mark, scanner_profile
from models.enemy import Enemy
from models.tower import Tower
from ui import shot_fx
from ui.renderer import Renderer


def _plasma():
    t = Tower(2, 2, "Plasma Capacitor")
    t.last_shot_style, t.last_shot_frame, t.last_shot_targets = "burst", 10, [(5, 2), (5, 4), (6, 3)]
    return t


def test_one_orb_splits_to_every_target():
    targets = [(100, 0), (100, 50), (100, -50)]
    assert len(shot_fx.plasma_path((0, 0), targets, 0.2)[1]) == 1
    assert len(shot_fx.plasma_path((0, 0), targets, 0.7)[1]) == 3
    assert shot_fx.plasma_path((0, 0), targets, 1.0)[1] == targets
    assert shot_fx.plasma_path((0, 0), targets[:1], 1.0) == (None, [targets[0]])


def test_fast_fire_does_not_restart_the_orb():
    t = _plasma()
    ages = []
    for f in range(10, 10 + shot_fx.PLASMA_FRAMES + 1):
        t.last_shot_frame = f
        ages.append(shot_fx.plasma_volley(t, f)[0])
    assert ages == list(range(shot_fx.PLASMA_FRAMES)) + [0]
    assert shot_fx.plasma_volley(t, 500) is None


def test_effects_render_at_every_age():
    pygame.init()
    game = Game(minimal_mode=True)
    r = Renderer(game)
    t = _plasma()
    s = Tower(0, 0, "Interlink Scanner")
    s.merge_generation, s.parents = 4, ["Interlink Scanner"] * 2
    s._calculate_stats()
    s.last_shot_style, s.last_shot_frame = "scan_pulse", 10
    game.towers = [t, s]
    e = Enemy(game.path, "Drone", 1)
    apply_mark(e, scanner_profile(4))
    e.debuffs["jam"] = {"amount": 1, "frames_left": 10}
    game.enemies = [e]
    game.open_inspector("tower", s)
    for f in range(10, 10 + shot_fx.SCAN_FRAMES, 2):
        r._draw_attack_beams(f)
        r._draw_plasma_orbs(f)
    r.draw(14)
