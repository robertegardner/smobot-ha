"""Data update coordinator for the Smobot integration."""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

from .api import SmobotClient, SmobotError, SmobotStatus
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN
from .cooktimer import CookTimer
from .lid import LidTracker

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
        self.cook_timer = CookTimer()
        self.lid = LidTracker()
        self._timer_store: Store[dict] = Store(
            hass, 1, f"{DOMAIN}.cook_timer.{entry.entry_id}"
        )

    async def async_load_cook_timer(self) -> None:
        """Restore the cook timer so a Home Assistant restart does not reset it."""
        self.cook_timer = CookTimer.from_dict(await self._timer_store.async_load())
        if self.cook_timer.running:
            # Home Assistant was down, not the controller: the offline grace
            # period starts counting from now.
            self.cook_timer.last_seen = dt_util.utcnow()

    def _save_cook_timer(self) -> None:
        self._timer_store.async_delay_save(self.cook_timer.as_dict, 1)

    async def _async_update_data(self) -> SmobotStatus:
        try:
            status = await self.client.get_status()
        except SmobotError as err:
            if self.cook_timer.update(dt_util.utcnow(), False, None):
                self._save_cook_timer()
                # Repeated failures do not notify entities; the timer just
                # stopped, so tell them.
                self.async_update_listeners()
            raise UpdateFailed(str(err)) from err
        now = dt_util.utcnow()
        if self.cook_timer.update(now, True, status.grill_temp):
            self._save_cook_timer()
        lid_open = self.lid.update(
            now, status.lid_detection, status.lid_flag, status.grill_temp
        )
        return replace(status, lid_open=lid_open)

    def reset_cook_timer(self) -> None:
        """Restart the cook timer from zero (or clear it when the grill is off)."""
        self.cook_timer.reset(dt_util.utcnow(), self.last_update_success)
        self._save_cook_timer()
        self.async_update_listeners()

    async def async_set_setpoint(self, setpoint: int) -> None:
        """Write the grill setpoint, then refresh so the UI updates."""
        await self.client.set_setpoint(setpoint)
        await self.async_request_refresh()
