"""Cook timer kept by Home Assistant.

The controller reports a ``time`` field, but nothing in its web UI, its app
or its local API starts it: it reads 00:00:00 for the whole cook. This timer
replaces it.

- It starts when the controller is reachable and the pit reaches
  ``START_PIT_TEMP_F``.
- It keeps counting through short losses of contact (the controller's HTTP
  server and Wi-Fi are erratic).
- It stops once the controller has been unreachable for ``OFFLINE_GRACE``:
  the cook is over. The final time, measured to the last contact, stays on
  display until the next cook starts or the timer is reset.

No Home Assistant imports here, so the logic is testable on its own.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

# Above any ambient reading of an unlit pit, well below any cooking setpoint.
START_PIT_TEMP_F = 130

OFFLINE_GRACE = timedelta(minutes=30)


def format_elapsed(elapsed: timedelta) -> str:
    """HH:MM:SS, the format the controller's own field uses."""
    seconds = max(0, int(elapsed.total_seconds()))
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


@dataclass
class CookTimer:
    """State of one cook timer. All datetimes are timezone-aware UTC."""

    started_at: datetime | None = None
    last_seen: datetime | None = None
    # Length of the last finished cook, shown until the next one starts.
    final: timedelta | None = None

    @property
    def running(self) -> bool:
        return self.started_at is not None

    def update(self, now: datetime, online: bool, pit_temp: int | None) -> bool:
        """Feed one poll result. Return True when the timer started or stopped."""
        if online:
            self.last_seen = now
            if (
                not self.running
                and pit_temp is not None
                and pit_temp >= START_PIT_TEMP_F
            ):
                self.started_at = now
                self.final = None
                return True
            return False

        if self.running:
            last = self.last_seen or self.started_at
            if now - last >= OFFLINE_GRACE:
                self.final = last - self.started_at
                self.started_at = None
                return True
        return False

    def reset(self, now: datetime, online: bool) -> None:
        """Manual reset: count from zero now if the controller is on, else clear."""
        self.final = None
        self.started_at = now if online else None
        if online:
            self.last_seen = now

    def elapsed(self, now: datetime) -> timedelta:
        if self.started_at is not None:
            return now - self.started_at
        return self.final or timedelta(0)

    def as_dict(self) -> dict[str, Any]:
        return {
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "last_seen": self.last_seen.isoformat() if self.last_seen else None,
            "final_seconds": self.final.total_seconds() if self.final is not None else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> CookTimer:
        data = data or {}

        def _dt(key: str) -> datetime | None:
            value = data.get(key)
            return datetime.fromisoformat(value) if value else None

        final = data.get("final_seconds")
        return cls(
            started_at=_dt("started_at"),
            last_seen=_dt("last_seen"),
            final=timedelta(seconds=final) if final is not None else None,
        )
