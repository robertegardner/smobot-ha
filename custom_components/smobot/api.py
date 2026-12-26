"""Async client for the Smobot local HTTP API.

The Smobot damper controller serves a small web UI on port 80. Its own
frontend polls these endpoints, which we reuse:

- GET  /ajax/smobot       -> JSON status
- POST /ajax/setgrillset  -> set grill setpoint (form-encoded, ``setpoint=<int>``)

Observed status payload (firmware as of 2026-07):
{"time":"00:00:00","grl":219,"fd1":141,"fd2":999,"err":6,"p":5,"i":25,"d":0,
 "dpr":30,"ld":0,"set":225,"ds":1,"sot":1,"kp":80,"ki":60,"kd":100,"flg":67}

``ld`` is the lid-detection state, not "lid open": 0 = detection switched off
on the controller, 1 = switched on and armed (it went 0 -> 1 the moment the
owner enabled the feature with the lid shut, 2026-12-26), 2 = an opening was
detected. It goes 1 -> 2 when the lid is opened and then STAYS at 2 after the
lid is shut (hours later, same day), so it marks the opening only; ``lid.py``
works out the closing. The device's own page looks at a ``LID`` key instead,
which was absent while ``ld`` was 2 with the lid shut; it has not been seen
set.

Temperature fields use 999 as a "probe not connected / invalid" sentinel.

The device's HTTP server is slow and erratic (observed 0.6-13s per response),
so callers should use a session that does NOT reuse connections
(``TCPConnector(force_close=True, limit=1)``); requests here are additionally
serialized with a lock and retried once on timeout.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import aiohttp

# The device's own UI treats 999 as N/A for grl/fd1/fd2.
NA_SENTINEL = 999

# Observed latency on real hardware ranges from <1s to ~17s (WiFi power
# saving on the device, most likely) — be generous before declaring it gone.
DEFAULT_TIMEOUT = aiohttp.ClientTimeout(total=30)
RETRIES = 2


class SmobotError(Exception):
    """Base error talking to the Smobot."""


class SmobotConnectionError(SmobotError):
    """Device unreachable (typically powered off between cooks)."""


def _opt(value: Any) -> int | None:
    """Return an int field, mapping the 999 N/A sentinel to None."""
    if value is None:
        return None
    value = int(value)
    return None if value == NA_SENTINEL else value


def parse_lid_open(data: dict[str, Any]) -> bool | None:
    """The lid as one status payload alone can tell it.

    True when the controller flags it, None when lid detection is off, else
    False. ``ld`` >= 2 is not "open" (it stays at 2 after the lid is shut);
    the coordinator replaces this value with the one ``LidTracker`` works out.
    """
    if data.get("LID"):
        return True
    return None if int(data.get("ld") or 0) == 0 else False


@dataclass(frozen=True)
class SmobotStatus:
    """Parsed status of the Smobot."""

    grill_temp: int | None
    food1_temp: int | None
    food2_temp: int | None
    setpoint: int | None
    damper_position: int | None
    # None while lid detection is switched off on the controller.
    lid_open: bool | None
    lid_flag: bool
    lid_detection: int | None
    cook_timer: str | None
    pid_p: int | None
    pid_i: int | None
    pid_d: int | None
    pid_kp: int | None
    pid_ki: int | None
    pid_kd: int | None
    # "err" is the PID control error (setpoint - grill temp), not a fault code
    control_error: int | None
    damper_state: int | None
    sot: int | None
    flags: int | None
    raw: dict[str, Any]

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> SmobotStatus:
        """Build a status from the /ajax/smobot payload."""

        def _int(key: str) -> int | None:
            value = data.get(key)
            return None if value is None else int(value)

        return cls(
            grill_temp=_opt(data.get("grl")),
            food1_temp=_opt(data.get("fd1")),
            food2_temp=_opt(data.get("fd2")),
            setpoint=_int("set"),
            damper_position=_opt(data.get("dpr")),
            lid_open=parse_lid_open(data),
            lid_flag=bool(data.get("LID")),
            lid_detection=_int("ld"),
            cook_timer=data.get("time"),
            pid_p=_opt(data.get("p")),
            pid_i=_opt(data.get("i")),
            pid_d=_opt(data.get("d")),
            pid_kp=_int("kp"),
            pid_ki=_int("ki"),
            pid_kd=_int("kd"),
            control_error=_opt(data.get("err")),
            damper_state=_int("ds"),
            sot=_int("sot"),
            flags=_int("flg"),
            raw=data,
        )


class SmobotClient:
    """Minimal async client for a Smobot on the local network."""

    def __init__(self, host: str, session: aiohttp.ClientSession) -> None:
        self._base = f"http://{host}"
        self._session = session
        self._lock = asyncio.Lock()

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        last_err: Exception | None = None
        async with self._lock:
            for attempt in range(RETRIES):
                try:
                    async with self._session.request(
                        method,
                        f"{self._base}{path}",
                        timeout=DEFAULT_TIMEOUT,
                        **kwargs,
                    ) as resp:
                        resp.raise_for_status()
                        try:
                            # Device may not set a JSON content type.
                            return await resp.json(content_type=None)
                        except ValueError:
                            # e.g. empty body from the setpoint endpoint.
                            return None
                except asyncio.TimeoutError as err:
                    last_err = err  # device is sometimes very slow; retry once
                except (aiohttp.ClientError, OSError) as err:
                    raise SmobotConnectionError(
                        f"Cannot reach Smobot: {err}"
                    ) from err
        raise SmobotConnectionError(
            f"Smobot did not respond within {DEFAULT_TIMEOUT.total}s "
            f"({RETRIES} attempts)"
        ) from last_err

    async def get_status(self) -> SmobotStatus:
        """Fetch and parse current status."""
        data = await self._request("GET", "/ajax/smobot")
        if not isinstance(data, dict):
            raise SmobotError(f"Unexpected status payload: {data!r}")
        return SmobotStatus.from_json(data)

    async def set_setpoint(self, setpoint: int) -> None:
        """Set the grill target temperature.

        The device UI submits this form-encoded (jQuery default), not JSON.
        """
        await self._request(
            "POST", "/ajax/setgrillset", data={"setpoint": int(setpoint)}
        )

    async def close(self) -> None:
        """Close the underlying session (which this client owns in HA use)."""
        await self._session.close()
