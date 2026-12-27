"""Read-only latch state for HUD, inspector, and tests. Does not change soak math."""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def _living_latched(game) -> List[Any]:
    out = []
    for enemy in getattr(game, "enemies", None) or []:
        if not getattr(enemy, "alive", False) or getattr(enemy, "leaked", False):
            continue
        if getattr(enemy, "is_latched", False) and getattr(enemy, "latch_target_type", None) == "tower":
            out.append(enemy)
    return out


def tower_latch_state(game, tower) -> Dict[str, Any]:
    """Soak / silence snapshot for one placed tower."""
    silence = max(0, int(getattr(tower, "silence_frames", 0) or 0))
    pos = (int(getattr(tower, "x", 0)), int(getattr(tower, "y", 0)))
    attached = [e for e in _living_latched(game) if tuple(getattr(e, "latch_target", ()) or ()) == pos]
    progress = 0.0
    stack = 0
    if attached:
        progress = max(float(getattr(e, "assimilate_progress", 0.0) or 0.0) for e in attached)
        stack = max(int(getattr(e, "stack_count", 1) or 1) for e in attached)
        stack = max(stack, len(attached))
    return {
        "soaking": bool(attached),
        "suppressed": bool(attached),
        "progress": max(0.0, min(1.0, progress)),
        "stack": stack,
        "silenced": silence > 0,
        "silence_frames": silence,
        "vulnerable": bool(getattr(tower, "can_be_latched", lambda: False)()),
    }


def assimilator_latch_state(enemy, game=None) -> Dict[str, Any]:
    latched = bool(getattr(enemy, "is_latched", False))
    stack = 0
    if latched:
        stack = max(1, int(getattr(enemy, "stack_count", 1) or 1))
        target = getattr(enemy, "latch_target", None)
        host = game if game is not None else getattr(enemy, "game", None)
        if host is not None and target:
            live = [
                other for other in _living_latched(host)
                if tuple(getattr(other, "latch_target", ()) or ()) == tuple(target)
            ]
            if live:
                stack = max(stack, len(live))
    return {
        "latched": latched,
        "progress": max(0.0, min(1.0, float(getattr(enemy, "assimilate_progress", 0.0) or 0.0))) if latched else 0.0,
        "stack": stack,
        "target": getattr(enemy, "latch_target", None) if latched else None,
    }


def tower_latch_lines(state: Dict[str, Any]) -> List[str]:
    lines = []
    if state.get("soaking"):
        pct = int(round(100 * float(state.get("progress", 0.0) or 0.0)))
        stack = int(state.get("stack", 1) or 1)
        lines.append(f"Suppressed · soak {pct}% · stack {stack}")
    elif state.get("silenced"):
        frames = int(state.get("silence_frames", 0) or 0)
        lines.append(f"Silenced {frames} frames")
    return lines


def enemy_latch_lines(state: Dict[str, Any]) -> List[str]:
    if not state.get("latched"):
        return []
    pct = int(round(100 * float(state.get("progress", 0.0) or 0.0)))
    stack = int(state.get("stack", 1) or 1)
    target = state.get("target")
    where = f" at {target[0]},{target[1]}" if isinstance(target, (tuple, list)) and len(target) == 2 else ""
    return [f"Latched{where}", f"Soak {pct}% · stack {stack}"]


def soak_label(progress: float, stack: int = 1) -> str:
    pct = int(round(100 * max(0.0, min(1.0, float(progress or 0.0)))))
    n = max(1, int(stack or 1))
    return f"Soak {pct}%" if n <= 1 else f"Soak {pct}% x{n}"
