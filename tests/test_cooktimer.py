"""Cook timer logic (no Home Assistant needed)."""

from datetime import datetime, timedelta, timezone

from custom_components.smobot.cooktimer import (
    OFFLINE_GRACE,
    START_PIT_TEMP_F,
    CookTimer,
    format_elapsed,
)

T0 = datetime(2026, 12, 26, 15, 0, tzinfo=timezone.utc)
MIN = timedelta(minutes=1)


def test_format():
    assert format_elapsed(timedelta(0)) == "00:00:00"
    assert format_elapsed(timedelta(hours=11, minutes=5, seconds=9)) == "11:05:09"
    assert format_elapsed(timedelta(hours=27)) == "27:00:00"
    assert format_elapsed(timedelta(seconds=-5)) == "00:00:00"


def test_cold_pit_does_not_start():
    timer = CookTimer()
    assert timer.update(T0, True, START_PIT_TEMP_F - 1) is False
    assert timer.update(T0, True, None) is False
    assert not timer.running
    assert timer.elapsed(T0 + MIN) == timedelta(0)


def test_starts_when_pit_is_hot_and_counts():
    timer = CookTimer()
    assert timer.update(T0, True, START_PIT_TEMP_F) is True
    assert timer.update(T0 + MIN, True, 225) is False
    assert timer.elapsed(T0 + 90 * MIN) == timedelta(minutes=90)


def test_pit_cooling_does_not_stop_it():
    timer = CookTimer()
    timer.update(T0, True, 225)
    timer.update(T0 + MIN, True, 90)
    assert timer.running


def test_short_outage_keeps_counting():
    timer = CookTimer()
    timer.update(T0, True, 225)
    assert timer.update(T0 + OFFLINE_GRACE - MIN, False, None) is False
    timer.update(T0 + OFFLINE_GRACE + MIN, True, 225)
    assert timer.elapsed(T0 + 60 * MIN) == timedelta(minutes=60)


def test_long_outage_ends_the_cook_at_last_contact():
    timer = CookTimer()
    timer.update(T0, True, 225)
    timer.update(T0 + 120 * MIN, True, 225)
    assert timer.update(T0 + 120 * MIN + OFFLINE_GRACE, False, None) is True
    assert not timer.running
    assert timer.elapsed(T0 + 500 * MIN) == timedelta(minutes=120)


def test_next_cook_starts_from_zero():
    timer = CookTimer()
    timer.update(T0, True, 225)
    timer.update(T0 + OFFLINE_GRACE, False, None)
    later = T0 + timedelta(days=3)
    assert timer.update(later, True, 80) is False
    assert timer.update(later + MIN, True, 150) is True
    assert timer.elapsed(later + 11 * MIN) == timedelta(minutes=10)


def test_reset_while_on_counts_from_now():
    timer = CookTimer()
    timer.update(T0, True, 225)
    timer.reset(T0 + 40 * MIN, True)
    assert timer.elapsed(T0 + 45 * MIN) == timedelta(minutes=5)


def test_reset_while_off_clears():
    timer = CookTimer()
    timer.update(T0, True, 225)
    timer.update(T0 + OFFLINE_GRACE, False, None)
    timer.reset(T0 + 90 * MIN, False)
    assert not timer.running
    assert timer.elapsed(T0 + 99 * MIN) == timedelta(0)


def test_round_trip_through_storage():
    timer = CookTimer()
    timer.update(T0, True, 225)
    again = CookTimer.from_dict(timer.as_dict())
    assert again.started_at == T0 and again.last_seen == T0 and again.final is None
    timer.update(T0 + OFFLINE_GRACE, False, None)
    again = CookTimer.from_dict(timer.as_dict())
    assert not again.running and again.final == timedelta(0)
    assert CookTimer.from_dict(None).elapsed(T0) == timedelta(0)
