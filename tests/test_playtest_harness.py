"""Headless playtest harness: determinism, metrics, and strategy floor."""
from core.playtest import PlayBot, format_summary, run_one, run_suite, summarize
from config import ECONOMY_CONFIG, WAVE_CONFIG


def test_same_seed_is_repeatable():
    a = run_one(seed=3, strategy="greedy", max_waves=4, max_frames=20000)
    b = run_one(seed=3, strategy="greedy", max_waves=4, max_frames=20000)
    assert a.to_dict() == b.to_dict()


def test_idle_dies_earlier_than_greedy():
    idle = run_one(seed=5, strategy="idle", max_waves=8, max_frames=30000)
    greedy = run_one(seed=5, strategy="greedy", max_waves=8, max_frames=30000)
    assert idle.strategy == "idle"
    assert idle.buys == 0
    assert idle.towers_placed == 0
    assert idle.outcome in ("defeat", "timeout", "stopped")
    assert greedy.buys >= 1
    assert greedy.towers_placed >= 1
    assert greedy.wave >= idle.wave


def test_merge_strategy_can_merge():
    report = run_one(seed=11, strategy="merge", max_waves=6, max_frames=30000)
    assert report.buys >= 2
    assert report.merges >= 1
    assert report.wave >= 1


def test_suite_summary_keeps_frozen_balance():
    reports = run_suite(
        seeds=(2,),
        directives=("PowerSort",),
        strategies=("idle", "greedy"),
        max_waves=3,
        max_frames=20000,
    )
    payload = summarize(reports)
    assert payload["balance"]["hp_mult"] == WAVE_CONFIG["hp_mult"] == 6.0
    assert payload["balance"]["kill_gold_mult"] == ECONOMY_CONFIG["kill_gold_mult"] == 0.18
    assert payload["balance"]["wave_bonus_mult"] == ECONOMY_CONFIG["wave_bonus_mult"] == 0.18
    assert len(payload["runs"]) == 2
    text = format_summary(payload)
    assert "Playtest baseline" in text
    assert "greedy" in text
    assert "idle" in text


def test_unknown_strategy_rejected():
    try:
        PlayBot("nope")
    except ValueError as exc:
        assert "unknown strategy" in str(exc)
    else:
        raise AssertionError("expected ValueError")
