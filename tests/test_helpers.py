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


def _open(_point):
    return True


BOUNDS = (-100, -100, 200, 200)


def test_flank_waypoint_perpendicular_on_both_sides():
    # Direction +x, length 100: offset 35, left is +y (counter-clockwise).
    left = helpers.flank_waypoint((0, 0), (100, 0), 1, _open, BOUNDS)
    right = helpers.flank_waypoint((0, 0), (100, 0), -1, _open, BOUNDS)
    assert left == pytest.approx((50, 35))
    assert right == pytest.approx((50, -35))
    # Side is relative to the direction: reversing the line swaps it.
    assert helpers.flank_waypoint((100, 0), (0, 0), 1, _open, BOUNDS) == pytest.approx((50, -35))


def test_flank_waypoint_min_offset_and_clamping():
    short = helpers.flank_waypoint((0, 0), (20, 0), 1, _open, BOUNDS)
    assert short == pytest.approx((10, 12))  # 0.35 * 20 = 7 is below the minimum of 12
    clamped = helpers.flank_waypoint((0, 0), (100, 0), -1, _open, (0, 0, 200, 200))
    assert clamped == pytest.approx((50, 0))


def test_flank_waypoint_searches_rings_for_pathable_ground():
    wanted = (50.0, 35.0)
    calls = []

    def blocked_near(point):
        calls.append(point)
        return abs(point[0] - 50) + abs(point[1] - 35) >= 3

    found = helpers.flank_waypoint((0, 0), (100, 0), 1, blocked_near, BOUNDS)
    assert found is not None and found != wanted
    assert max(abs(found[0] - 50), abs(found[1] - 35)) <= 2
    assert abs(found[0] - 50) + abs(found[1] - 35) >= 3


def test_flank_waypoint_none_cases():
    assert helpers.flank_waypoint((5, 5), (5, 5), 1, _open, BOUNDS) is None
    assert helpers.flank_waypoint((0, 0), (100, 0), 1, lambda _p: False, BOUNDS) is None
    blocked = lambda p: p != (50.0, 35.0)  # noqa: E731
    assert helpers.flank_waypoint((0, 0), (100, 0), 1, blocked, BOUNDS, search_radius=0) is None


def test_side_coordinate_and_pincer_delay():
    assert helpers.side_coordinate((0, 0), (100, 0), (30, 7)) == pytest.approx(7)
    assert helpers.side_coordinate((0, 0), (100, 0), (30, -7)) == pytest.approx(-7)
    assert helpers.side_coordinate((1, 1), (1, 1), (5, 5)) == 0
    assert helpers.pincer_delay((0, 0), (50, 0), (100, 0), 2.8) == 0
    assert helpers.pincer_delay((0, 0), (50, 35), (100, 0), 2.8) == pytest.approx(
        (2 * (50**2 + 35**2) ** 0.5 - 100) / 2.8
    )
