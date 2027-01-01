"""Live play speed. The previous 60 FPS loop is 1.5x. Default play is 1x."""
from __future__ import annotations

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
