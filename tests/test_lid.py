"""LidTracker: opening from the controller, closing from the pit temperature."""

from datetime import datetime, timedelta, timezone

from custom_components.smobot.lid import LidTracker

T0 = datetime(2026, 12, 26, 20, 39, tzinfo=timezone.utc)


def run(tracker, polls, start=T0, step=15):
    """Feed (ld, pit) or (ld, pit, flagged) polls ``step`` s apart; return results."""
    out = []
    for n, poll in enumerate(polls):
        ld, pit, *rest = poll
        flagged = bool(rest and rest[0])
        out.append(tracker.update(start + timedelta(seconds=n * step), ld, flagged, pit))
    return out


def test_detection_off_is_unknown() -> None:
    assert run(LidTracker(), [(0, 230), (None, 230)]) == [None, None]


def test_armed_and_steady_is_shut() -> None:
    assert run(LidTracker(), [(1, 231), (1, 230), (1, 231)]) == [False] * 3


def test_real_opening_closes_when_the_pit_recovers() -> None:
    # 2026-12-26 14:39: ld 1 -> 2, pit 231 -> 205, then climbing; ld stays 2.
    polls = [(1, 231), (2, 228), (2, 215), (2, 208), (2, 206), (2, 205),
             (2, 206), (2, 207), (2, 208), (2, 209), (2, 230), (2, 232)]
    assert run(LidTracker(), polls) == [
        False, True, True, True, True, True, True, True, False, False, False, False
    ]


def test_ld_already_2_at_start_is_shut() -> None:
    # Home Assistant restarted hours after an opening.
    assert run(LidTracker(), [(2, 232), (2, 231), (2, 232)]) == [False] * 3


def test_second_opening_is_seen_from_the_pit_drop() -> None:
    # ld is stuck at 2, so only the temperature can show it.
    polls = [(2, 232), (2, 231), (2, 219), (2, 210), (2, 209), (2, 210), (2, 212)]
    assert run(LidTracker(), polls) == [False, False, True, True, True, True, False]


def test_slow_cooling_is_not_an_opening() -> None:
    polls = [(2, 240 - n) for n in range(20)]  # 1 F per poll
    assert run(LidTracker(), polls) == [False] * 20


def test_opening_gives_up_after_30_minutes_without_recovery() -> None:
    tracker = LidTracker()
    assert run(tracker, [(1, 230), (2, 200)]) == [False, True]
    assert tracker.update(T0 + timedelta(minutes=29), 2, False, 200) is True
    assert tracker.update(T0 + timedelta(minutes=31), 2, False, 200) is False


def test_lid_key_from_the_controller_wins() -> None:
    assert run(LidTracker(), [(1, 230, True), (1, 235, True), (1, 235, False)]) == [
        True, True, False
    ]
    assert run(LidTracker(), [(0, 230, True)]) == [True]


def test_switching_detection_off_clears_an_opening() -> None:
    assert run(LidTracker(), [(1, 230), (2, 215), (0, 214), (1, 214)]) == [
        False, True, None, False
    ]
