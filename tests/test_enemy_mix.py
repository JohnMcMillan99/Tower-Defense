"""Enemy mix curve in the shared pool."""
from collections import Counter

from config import ENEMY_MIX_CONFIG
from core.enemy_mix import mix_weights
from core.run_setup import build_modified_pool
from core.sort_directives import get_directive, list_directives
from core.sort_orchestrator import SortOrchestrator, build_run_pool, default_wave_size, unlocked_types_for_wave

TYPES = ["Drone", "Scout", "Harvester", "Adaptor", "Assimilator"]


def _share(waves, lo, hi, names):
    picked = [d.enemy_type for wave in waves[lo - 1:hi] for d in wave]
    return sum(t in names for t in picked) / len(picked)


def _plan(name, seed=3, mods=None):
    return SortOrchestrator.create(seed=seed, directive_name=name, planned_waves=80, modifier_ids=mods)


def test_bands_shift_from_light_to_heavy():
    assert mix_weights(10, TYPES) is None
    assert mix_weights(11, TYPES)["Assimilator"] == 12
    assert mix_weights(40, TYPES)["Drone"] == 22
    assert mix_weights(80, TYPES)["Assimilator"] == 27
    assert mix_weights(80, TYPES, 0.5)["Assimilator"] == 23.5


def test_opening_pool_is_unchanged(monkeypatch):
    curved = build_run_pool(5, 10, default_wave_size, unlocked_types_for_wave)
    monkeypatch.setitem(ENEMY_MIX_CONFIG, "enabled", False)
    assert mix_weights(50, TYPES) is None
    flat = build_run_pool(5, 10, default_wave_size, unlocked_types_for_wave)
    assert [d.to_dict() for d in curved] == [d.to_dict() for d in flat]


def test_modifiers_multiply_the_curve():
    def late(mods):
        pool = build_modified_pool(9, 80, default_wave_size, unlocked_types_for_wave, mods)
        return Counter(d.enemy_type for d in pool if d.origin_wave > 60)

    plain, scouts = late(["dense_swarm"]), late(["speed_skew"])
    assert plain["Assimilator"] > plain["Drone"]
    assert scouts["Scout"] > scouts["Drone"]


def test_curve_keeps_pool_and_wave_sizes():
    for name in list_directives():
        orch = _plan(name, mods=["thin_signal"])
        assert Counter(id(d) for w in orch.remaining for d in w) == Counter(id(d) for d in orch.raw_pool)


def test_shuffling_directives_keep_their_opening_and_ramp():
    for name in ("DroneBubble", "PivotPartition"):
        orch = _plan(name)
        sizes = [default_wave_size(w) for w in range(1, 81)]
        raw = get_directive(name).restructure(orch.raw_pool, sizes, 3)
        assert orch.remaining[:10] == raw[:10]
        assert _share(orch.remaining, 61, 80, {"Assimilator"}) > _share(orch.remaining, 11, 40, {"Assimilator"})


def test_power_sort_ramps_and_spike_stays_hard_first():
    light, heavy = {"Drone", "Scout"}, {"Assimilator"}
    up = _plan("PowerSort").remaining
    assert _share(up, 11, 20, light) > _share(up, 61, 80, light) + 0.2
    down = _plan("DescendingSpike").remaining
    assert _share(down, 1, 20, heavy) > _share(down, 61, 80, heavy)
