import pytest

from bots import helpers


def test_target_worker_count_caps():
    assert helpers.target_worker_count(1) == 22
    assert helpers.target_worker_count(2) == 44
    assert helpers.target_worker_count(5) == 66
    assert helpers.target_worker_count(0) == 0


def test_target_gas_buildings():
    assert helpers.target_gas_buildings(1, 0) == 0
    assert helpers.target_gas_buildings(1, 1) == 2
    assert helpers.target_gas_buildings(2, 3) == 4
    assert helpers.target_gas_buildings(0, 3) == 0


def test_needs_pylon():
    assert helpers.needs_pylon(2, 0, 23)
    assert not helpers.needs_pylon(2, 1, 23)
    assert not helpers.needs_pylon(10, 0, 23)
    assert not helpers.needs_pylon(2, 0, 200)


def test_attack_threshold():
    assert not helpers.should_attack(helpers.army_supply(5, 5), 30)
    assert helpers.should_attack(helpers.army_supply(8, 8), 30)


def test_wilson_interval():
    lo, hi = helpers.wilson_interval(50, 100)
    assert lo < 0.5 < hi
    assert 0.40 < lo < 0.41 and 0.59 < hi < 0.60
    lo, hi = helpers.wilson_interval(0, 20)
    assert lo == 0.0 and 0 < hi < 0.2
    with pytest.raises(ValueError):
        helpers.wilson_interval(1, 0)
    with pytest.raises(ValueError):
        helpers.wilson_interval(5, 4)
