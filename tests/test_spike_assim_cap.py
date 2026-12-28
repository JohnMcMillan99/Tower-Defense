"""Descending Spike opening Assimilator cap."""
from collections import Counter

from config import ECONOMY_CONFIG, SORT_CONFIG, WAVE_CONFIG
from core.sort_directives import (
    DescendingSpikeDirective,
    PowerSortDirective,
    cap_opening_assimilators,
    get_directive,
)
from core.sort_orchestrator import SortOrchestrator, default_wave_size
from models.drone_data import DroneData


def _assim_count(chunk):
    return sum(1 for drone in chunk if drone.enemy_type == "Assimilator")


def _opening_counts(directive, seed, waves=8):
    orch = SortOrchestrator.create(
        seed=seed,
        directive_name=directive,
        planned_waves=80,
        modifier_ids=[],
    )
    return [_assim_count(orch.peek_wave(i)) for i in range(waves)], orch


def test_descending_spike_opening_caps_assimilators():
    cap = int(SORT_CONFIG["spike_assim_cap"])
    window = int(SORT_CONFIG["spike_assim_cap_waves"])
    for seed in (1, 7, 42):
        counts, orch = _opening_counts("DescendingSpike", seed, waves=window)
        assert all(count <= cap for count in counts), (seed, counts)
        for wave_num in range(1, window + 1):
            chunk = orch.peek_wave(wave_num - 1)
            assert len(chunk) == default_wave_size(wave_num)
            assert _assim_count(chunk) <= cap
            assert any(drone.enemy_type != "Assimilator" for drone in chunk)


def test_cap_keeps_wave_size_and_pool():
    orch = SortOrchestrator.create(seed=1, directive_name="DescendingSpike", planned_waves=80)
    raw = list(orch.raw_pool)
    planned = [drone for wave in orch.remaining for drone in wave]
    assert len(planned) == len(raw)
    assert Counter(d.enemy_type for d in planned) == Counter(d.enemy_type for d in raw)
    sizes = [default_wave_size(w) for w in range(1, 81)]
    assert [len(wave) for wave in orch.remaining] == sizes


def test_waves_after_cap_window_stay_uncapped():
    window = int(SORT_CONFIG["spike_assim_cap_waves"])
    orch = SortOrchestrator.create(seed=1, directive_name="DescendingSpike", planned_waves=80)
    later = [_assim_count(orch.peek_wave(i)) for i in range(window, 20)]
    assert any(count > int(SORT_CONFIG["spike_assim_cap"]) for count in later)


def test_other_directives_are_not_capped():
    power, _ = _opening_counts("PowerSort", 1, waves=8)
    assert power == [0] * 8
    bubble = SortOrchestrator.create(seed=1, directive_name="DroneBubble", planned_waves=8)
    spike = SortOrchestrator.create(seed=1, directive_name="DescendingSpike", planned_waves=8)
    assert [d.enemy_type for d in bubble.peek_wave(0)] != [d.enemy_type for d in spike.peek_wave(0)]


def test_cap_helper_swaps_nearest_later_non_assimilator():
    waves = [
        [
            DroneData.from_type("Assimilator", 80),
            DroneData.from_type("Assimilator", 79),
            DroneData.from_type("Assimilator", 78),
        ],
        [
            DroneData.from_type("Adaptor", 80),
            DroneData.from_type("Assimilator", 77),
        ],
        [
            DroneData.from_type("Harvester", 70),
            DroneData.from_type("Scout", 70),
        ],
    ]
    capped = cap_opening_assimilators(waves, cap=2, cap_waves=1)
    assert _assim_count(capped[0]) == 2
    assert [d.enemy_type for d in capped[0]] == ["Assimilator", "Assimilator", "Adaptor"]
    assert [len(wave) for wave in capped] == [3, 2, 2]
    flat = [d.enemy_type for wave in capped for d in wave]
    assert Counter(flat) == Counter(
        ["Assimilator", "Assimilator", "Assimilator", "Adaptor", "Assimilator", "Harvester", "Scout"]
    )


def test_power_sort_restructure_unchanged_by_spike_cap():
    pool = [
        DroneData.from_type("Drone", 1),
        DroneData.from_type("Assimilator", 9),
        DroneData.from_type("Scout", 3),
        DroneData.from_type("Harvester", 5),
    ]
    waves = PowerSortDirective().restructure(pool, [2, 2], 1)
    assert waves[0][0].power <= waves[0][1].power
    desc = DescendingSpikeDirective().restructure(pool, [2, 2], 1)
    assert _assim_count(desc[0]) <= 2


def test_sort_config_exposes_spike_cap_defaults():
    assert SORT_CONFIG["spike_assim_cap"] == 2
    assert SORT_CONFIG["spike_assim_cap_waves"] == 8
    assert get_directive("DescendingSpike").name == "DescendingSpike"


def test_gold_and_hp_stay_frozen():
    assert WAVE_CONFIG["hp_mult"] == 6.0
    assert ECONOMY_CONFIG["kill_gold_mult"] == 0.18
    assert ECONOMY_CONFIG["wave_bonus_mult"] == 0.18
