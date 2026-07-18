"""Constants for the Smobot integration."""

from __future__ import annotations

DOMAIN = "smobot"

# The device is slow (up to ~17s per response observed); the client already
# retries with a 30s timeout, and the coordinator never overlaps updates.
DEFAULT_SCAN_INTERVAL = 15

# Setpoint bounds from the device's own web UI (<input min=100 max=800 step=5>).
MIN_TEMP_F = 100
MAX_TEMP_F = 800
TARGET_TEMP_STEP = 5
