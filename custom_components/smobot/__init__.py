"""The Smobot integration."""

from __future__ import annotations

import aiohttp

from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant

from .api import SmobotClient
from .coordinator import SmobotConfigEntry, SmobotCoordinator

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CLIMATE,
    Platform.SENSOR,
]


def create_smobot_session() -> aiohttp.ClientSession:
    """Session tuned for the Smobot's fragile embedded HTTP server.

    Fresh connection per request and at most one connection at a time —
    connection reuse and concurrency both make the device flaky.
    """
    return aiohttp.ClientSession(
        connector=aiohttp.TCPConnector(force_close=True, limit=1)
    )


async def async_setup_entry(hass: HomeAssistant, entry: SmobotConfigEntry) -> bool:
    """Set up Smobot from a config entry."""
    client = SmobotClient(entry.data[CONF_HOST], create_smobot_session())
    coordinator = SmobotCoordinator(hass, entry, client)
    await coordinator.async_load_cook_timer()

    # Deliberately async_refresh(), not async_config_entry_first_refresh():
    # a powered-off grill is the normal state, and setup must still succeed
    # (entities are created unavailable and recover when the grill powers on).
    await coordinator.async_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SmobotConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(
        entry, PLATFORMS
    ):
        await entry.runtime_data.client.close()
    return unload_ok
