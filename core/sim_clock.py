"""Live play speed. One clock drives the whole game: combat, timers, and effects.

The previous 60 FPS loop is 1.5x. Default play is 1x.
"""
from __future__ import annotations

DISPLAY_FPS = 60
CURRENT_PLAY_SPEED = 1.5
DEFAULT_SIM_SPEED = 1.0
SIM_FPS = 40  # simulation frames per second at 1x
SPEED_CHOICES = (0.5, 1.0, 1.5)


class SimClock:
    """Turn display frames into simulation steps. Drawing stays at the display rate."""

    def __init__(self):
        self.accum = 0.0
        self.frame = 0

    def advance(self, speed) -> int:
        rate = float(speed if speed is not None else DEFAULT_SIM_SPEED) / CURRENT_PLAY_SPEED
        if rate <= 0:
            return 0
        self.accum += rate
        steps = 0
        while self.accum >= 1.0 - 1e-9:
            self.accum -= 1.0
            steps += 1
            self.frame += 1
        return steps


def tick_app(app, clock: SimClock) -> int:
    """Run the simulation steps owed for one display frame. Returns the sim frame."""
    game = app.game
    rules = app.rules() if game is not None else None
    from core.tower_paths import is_open
    if game is not None and rules is not None and rules.sim_tick and not game.game_over and not is_open(game):
        speed = float(getattr(game, "sim_speed", DEFAULT_SIM_SPEED) or DEFAULT_SIM_SPEED)
        start = clock.frame
        for i in range(clock.advance(speed)):
            app.update(start + i + 1)
    else:
        app.update(clock.frame)
    return clock.frame
