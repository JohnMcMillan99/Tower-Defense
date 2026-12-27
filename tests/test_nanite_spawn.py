"""Nanite Swarm should spawn during combat, not also at wave start."""
from core.game import Game
from models.assimilator import Assimilator
from models.tower import Tower


def test_wave_start_does_not_queue_extra_nanite_assimilators():
    game = Game(minimal_mode=True)
    swarm = Tower(3, 3, "Nanite Swarm")
    swarm.egrem_source_types = ["Neural Processor", "Plasma Capacitor"]
    swarm._configure_egrem_spawning()
    swarm.game = game
    game.towers.append(swarm)

    game.wave_manager.start_next_wave(frame=0, forced=True)
    queued_assim = [
        e for e in game.spawn_queue
        if isinstance(e, Assimilator) and getattr(e, "is_egrem_spawned", False)
    ]
    assert queued_assim == []
    assert game.spawn_queue
