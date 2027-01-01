"""Enemy mix curve: pool weights by origin wave."""
from __future__ import annotations

from typing import Dict, Optional, Sequence


def mix_enabled() -> bool:
    from config import ENEMY_MIX_CONFIG
    return bool(ENEMY_MIX_CONFIG.get("enabled", True))


def mix_weights(wave_num: int, types: Sequence[str], strength: float = 1.0) -> Optional[Dict[str, float]]:
    """Weights for this origin wave, or None when every type is equally likely."""
    from config import ENEMY_MIX_CONFIG
    if not mix_enabled() or not types or strength <= 0:
        return None
    band = None
    for entry in ENEMY_MIX_CONFIG.get("bands") or []:
        if int(wave_num) >= int(entry.get("first_wave", 0)):
            band = entry
    if band is None:
        return None
    raw = {t: max(0.0, float(band.get(t, 0) or 0)) for t in types}
    total = sum(raw.values())
    if total <= 0:
        return None
    equal = total / len(types)
    s = min(1.0, float(strength))
    return {t: equal + (w - equal) * s for t, w in raw.items()}
