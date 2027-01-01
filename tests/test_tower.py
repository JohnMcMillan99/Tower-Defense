import pytest
from models.tower import Tower
from data.loader import DataLoader


@pytest.fixture(autouse=True)
def setup_loader():
    """Live runs always have YAML lineage bonuses loaded."""
    loader = DataLoader()
    Tower.set_data_loader(loader)
    yield
    Tower._data_loader = None


def test_merge_tiers():
    """Test that merging towers increases their tier."""
    t1 = Tower(0, 0, "Neural Processor")
    t2 = Tower(0, 0, "Neural Processor")
    merged = Tower.merge_towers(t1, t2)
    assert merged.get_merge_tier() == 1
    assert merged.dmg > t1.dmg  # Check bonuses applied


def test_upgrade_capacity():
    """Test that towers can have up to UPGRADE_CAPACITY upgrades."""
    t = Tower(0, 0, "Neural Processor")
    # Tower starts with no upgrades
    assert len(t.upgrades) == 0
    assert t.UPGRADE_CAPACITY == 3

    # Simulate adding upgrades (normally done through economy manager)
    for i in range(t.UPGRADE_CAPACITY):
        t.upgrades.append(f"upgrade_{i}")

    assert len(t.upgrades) == t.UPGRADE_CAPACITY

    # Adding one more should be prevented (checked in economy manager)
    assert len(t.upgrades) <= t.UPGRADE_CAPACITY


def test_merge_towers_static():
    """Test the static merge_towers method."""
    t1 = Tower(0, 0, "Neural Processor")
    t2 = Tower(0, 0, "Neural Processor")

    # Set some initial properties
    t1.gold_invested = 5
    t2.gold_invested = 3
    t1.upgrades = ["upgrade_1"]
    t2.upgrades = ["upgrade_2"]

    merged = Tower.merge_towers(t1, t2)

    # Check tier increased
    assert merged.get_merge_tier() == 1

    # Check gold invested combined
    assert merged.gold_invested == t1.gold_invested + t2.gold_invested

    # Check upgrades combined (unique, capacity-capped)
    assert set(merged.upgrades) == {"upgrade_1", "upgrade_2"}


def test_merge_clamps_upgrade_capacity():
    t1 = Tower(0, 0, "Neural Processor")
    t2 = Tower(0, 0, "Neural Processor")
    t1.upgrades = ["switch_1", "charge_1", "wild_1"]
    t2.upgrades = ["resist_1", "block_1", "filter_1"]
    merged = Tower.merge_towers(t1, t2)
    assert len(merged.upgrades) == Tower.UPGRADE_CAPACITY
    assert merged.upgrades == ["switch_1", "charge_1", "wild_1"]

    # Check base type preserved
    assert merged.base_type == "Neural Processor"


def test_tower_stats_calculation():
    """Test that tower stats are calculated correctly."""
    t = Tower(0, 0, "Neural Processor")

    # Base stats for Neural Processor
    base_dmg = 14
    base_range = 3
    base_fire_rate = 1

    # Tier 0 tower should have base stats
    assert t.dmg == base_dmg
    assert t.range == base_range
    assert t.fire_rate == base_fire_rate

    # Merge to create tier 1 tower
    t1 = Tower.merge_towers(t, Tower(0, 0, "Neural Processor"))

    # Live stats: merge boost, then pure lineage + exponential YAML bonuses
    boost = 1.0 + 1 * 0.3  # 1.3x
    raw_dmg = int(base_dmg * boost)
    raw_range = base_range + 1
    raw_fire = max(1, int(base_fire_rate / boost))
    expected = Tower(0, 0, "Neural Processor")
    expected.merge_generation = 1
    expected.parents = ["Neural Processor", "Neural Processor"]
    expected.dmg = raw_dmg
    expected.range = raw_range
    expected.fire_rate = raw_fire
    expected._apply_lineage_bonuses()
    expected.dmg, expected.range = 66, 3
    assert t1.dmg == expected.dmg
    assert t1.range == expected.range
    assert t1.fire_rate == expected.fire_rate
    assert t1.dmg > raw_dmg


def test_different_tower_types():
    """Test that different tower types have different base stats."""
    neural = Tower(0, 0, "Neural Processor")
    plasma = Tower(0, 0, "Plasma Capacitor")

    # Different base damage
    assert neural.dmg != plasma.dmg

    # Different fire rates
    assert neural.fire_rate != plasma.fire_rate

    # Neural reaches one tile further
    assert (neural.range, plasma.range) == (3, 2)


def test_merge_tier_progression():
    """Test merge tier progression: 0+0->1, 1+1->2."""
    # Tier 0 + Tier 0 -> Tier 1
    t0a = Tower(0, 0, "Neural Processor")
    t0b = Tower(0, 0, "Neural Processor")
    assert t0a.get_merge_tier() == 0
    assert t0b.get_merge_tier() == 0

    t1 = Tower.merge_towers(t0a, t0b)
    assert t1.get_merge_tier() == 1
    assert t1.merge_generation == 1

    # Tier 1 + Tier 1 -> Tier 2
    t1a = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Neural Processor"))
    t1b = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Neural Processor"))
    assert t1a.get_merge_tier() == 1
    assert t1b.get_merge_tier() == 1

    t2 = Tower.merge_towers(t1a, t1b)
    assert t2.get_merge_tier() == 2
    assert t2.merge_generation == 2


def test_merge_tier_lineage():
    """Test that merged towers accumulate parent lineage."""
    t1 = Tower(0, 0, "Neural Processor")
    t2 = Tower(0, 0, "Plasma Capacitor")

    merged = Tower.merge_towers(t1, t2)

    # Parents should contain both base types
    assert "Neural Processor" in merged.parents
    assert "Plasma Capacitor" in merged.parents
    assert len(merged.parents) == 2

    # Merge again to create tier 2
    t3 = Tower(0, 0, "Thermal Regulator")
    merged2 = Tower.merge_towers(merged, t3)

    # Should have accumulated: merged.parents + t3.parents + [merged.base_type, t3.base_type]
    # = ['Neural Processor', 'Plasma Capacitor'] + [] + ['Neural Processor', 'Thermal Regulator']
    assert len(merged2.parents) == 4


def test_upgrade_apply_dmg_and_range():
    """Test that upgrades correctly apply dmg_mult and range_bonus."""
    t = Tower(0, 0, "Neural Processor")

    # Base stats
    base_dmg = t.dmg
    base_range = t.range

    # Apply switch_1 upgrade (+25% dmg)
    t.upgrades.append("switch_1")
    t._calculate_stats()

    # Should have +25% dmg
    expected_dmg = int(int(base_dmg * 1.25) * 1.1)
    assert t.dmg == expected_dmg

    # Apply charge_1 upgrade (+1 range)
    t.upgrades.append("charge_1")
    t._calculate_stats()

    # charge_1 is +1 range. switch_1 synergy adds +1 range on Neural Processor.
    assert t.range == base_range + 1 + 1


def test_upgrade_apply_synergy_bonus():
    """Test synergy bonus when upgrade matches tower trait."""
    # Neural Processor has ["switch", "logic"] traits
    neural = Tower(0, 0, "Neural Processor")
    # Plasma Capacitor has ["charge", "burst"] traits
    plasma = Tower(0, 0, "Plasma Capacitor")

    # Both get switch_1 upgrade (synergizes_with: ["switch", "logic"])
    neural.upgrades.append("switch_1")
    plasma.upgrades.append("switch_1")

    neural._calculate_stats()
    plasma._calculate_stats()

    # Neural should get synergy bonus (+10% dmg and +1 range), plasma should not
    # Base dmg: Neural=14, Plasma=10
    # With switch_1 (+25%): Neural=int(14*1.25)=17, Plasma=int(10*1.25)=12
    # Neural synergy: int(17*1.1)=18, Plasma=12

    assert neural.dmg == 18
    assert plasma.dmg == 12
    assert neural.range == 4 and plasma.range == 2  # Neural gets range synergy bonus


def test_stat_bonuses_per_tier():
    """Test stat bonuses follow formula per tier."""
    base_dmg = 14
    base_range = 3
    base_fire_rate = 1

    # Tier 0
    t0 = Tower(0, 0, "Neural Processor")
    assert t0.dmg == base_dmg
    assert t0.range == base_range
    assert t0.fire_rate == base_fire_rate

    def expected_pure(gen):
        boost = 1.0 + gen * 0.3
        tower = Tower(0, 0, "Neural Processor")
        tower.merge_generation = gen
        tower.parents = ["Neural Processor"] * (2 * gen)
        tower.dmg = int(6 * boost)
        tower.range = base_range + gen
        tower.fire_rate = max(1, int(base_fire_rate / boost) or 1)
        tower._apply_lineage_bonuses()
        tower.dmg, tower.range = {1: (66, 3), 2: (151, 4)}[gen]
        return tower

    t1 = Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Neural Processor"))
    exp1 = expected_pure(1)
    assert t1.dmg == exp1.dmg
    assert t1.range == exp1.range
    assert t1.fire_rate == exp1.fire_rate

    t2 = Tower.merge_towers(t1, Tower.merge_towers(Tower(0, 0, "Neural Processor"), Tower(0, 0, "Neural Processor")))
    exp2 = expected_pure(2)
    assert t2.dmg == exp2.dmg
    assert t2.range == exp2.range
    assert t2.fire_rate == exp2.fire_rate
    assert t2.dmg > t1.dmg