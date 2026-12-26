"""Lid open/closed, worked out from what the controller reports.

The controller says when the lid is opened but not when it is shut again:
``ld`` goes 1 -> 2 at the opening and then stays at 2 (seen 2026-12-26: opened
14:39, still 2 more than two hours later with the pit back on its setpoint).
So the closing is inferred from the pit temperature: an open lid makes the pit
fall, and it only climbs again once the lid is shut.

Because ``ld`` stays at 2, it cannot announce a second opening either. A pit
temperature that falls fast (the first opening was 13 F in one 15 s poll;
normal control moves about 1 F a minute) counts as an opening as well.

No Home Assistant imports, so it can be unit tested on its own.
"""

from __future__ import annotations

from datetime import datetime, timedelta

# The lid counts as shut once the pit is this far above its lowest reading
# since the opening.
RECOVERY_F = 3
# Give up on an opening after this long with no recovery (pit probe unplugged,
# fire out): better "closed" than open for ever.
MAX_OPEN = timedelta(minutes=30)
# A fall of at least DROP_F within DROP_WINDOW is an opening.
DROP_F = 8
DROP_WINDOW = timedelta(seconds=35)


class LidTracker:
    """Turns the controller's lid fields and the pit temperature into open/closed."""

    def __init__(self) -> None:
        self._prev_detection: int | None = None
        self._opened_at: datetime | None = None
        self._lowest: int | None = None
        self._recent: list[tuple[datetime, int]] = []

    def update(
        self,
        now: datetime,
        detection: int | None,
        flagged: bool,
        pit: int | None,
    ) -> bool | None:
        """Feed one poll; return True (open), False (shut) or None (not detecting).

        ``detection`` is the ``ld`` field, ``flagged`` the ``LID`` key the
        controller's own page looks at.
        """
        prev, self._prev_detection = self._prev_detection, detection

        dropped = False
        if pit is not None:
            self._recent = [(t, p) for t, p in self._recent if now - t <= DROP_WINDOW]
            dropped = any(p - pit >= DROP_F for _, p in self._recent)
            self._recent.append((now, pit))

        if not detection:
            # Lid detection is switched off on the controller.
            self._opened_at = None
            return True if flagged else None

        tripped = detection >= 2 and prev is not None and prev < 2
        if self._opened_at is None:
            if not (flagged or tripped or dropped):
                # Includes ld already at 2 when we start: an old opening.
                return False
            self._opened_at = now
            self._lowest = pit
            return True

        if pit is not None:
            self._lowest = pit if self._lowest is None else min(self._lowest, pit)
        if flagged or dropped:
            return True
        recovered = (
            pit is not None
            and self._lowest is not None
            and pit - self._lowest >= RECOVERY_F
        )
        if recovered or now - self._opened_at >= MAX_OPEN:
            self._opened_at = None
            return False
        return True
