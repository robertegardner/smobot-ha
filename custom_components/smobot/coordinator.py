"""Data update coordinator for the Smobot integration."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import SmobotClient, SmobotError, SmobotStatus
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)

type SmobotConfigEntry = ConfigEntry[SmobotCoordinator]


class SmobotCoordinator(DataUpdateCoordinator[SmobotStatus]):
    """Polls the Smobot local API.

    A grill that is powered off between cooks is the normal state: update
    failures simply mark entities unavailable and the next successful poll
    recovers them.
    """

    config_entry: SmobotConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: SmobotConfigEntry,
        client: SmobotClient,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.client = client

    async def _async_update_data(self) -> SmobotStatus:
        try:
            return await self.client.get_status()
        except SmobotError as err:
            raise UpdateFailed(str(err)) from err

    async def async_set_setpoint(self, setpoint: int) -> None:
        """Write the grill setpoint, then refresh so the UI updates."""
        await self.client.set_setpoint(setpoint)
        await self.async_request_refresh()
