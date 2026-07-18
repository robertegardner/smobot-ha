#!/usr/bin/env python3
"""Standalone smoke test for the Smobot local API — no Home Assistant needed.

Usage:
    python scripts/dev_test.py <host> status
    python scripts/dev_test.py <host> set <temp_f>

Requires: pip install aiohttp
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "custom_components" / "smobot"))

import aiohttp  # noqa: E402
from api import SmobotClient  # noqa: E402


async def main() -> None:
    if len(sys.argv) < 3 or sys.argv[2] not in ("status", "set"):
        sys.exit(__doc__)
    host, command = sys.argv[1], sys.argv[2]

    connector = aiohttp.TCPConnector(force_close=True, limit=1)
    async with aiohttp.ClientSession(connector=connector) as session:
        client = SmobotClient(host, session)
        if command == "status":
            status = await client.get_status()
            print("raw:", status.raw)
            for field in (
                "grill_temp", "food1_temp", "food2_temp", "setpoint",
                "damper_position", "lid_open", "cook_timer", "control_error",
            ):
                print(f"{field}: {getattr(status, field)}")
        else:
            setpoint = int(sys.argv[3])
            await client.set_setpoint(setpoint)
            print(f"setpoint {setpoint} accepted; re-reading...")
            status = await client.get_status()
            print(f"device now reports setpoint={status.setpoint}")


asyncio.run(main())
