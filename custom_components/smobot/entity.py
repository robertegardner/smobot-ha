"""Base entity for the Smobot integration."""

from __future__ import annotations

from homeassistant.const import CONF_HOST
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SmobotCoordinator


class SmobotEntity(CoordinatorEntity[SmobotCoordinator]):
    """Common base: device info, unique id, availability via coordinator."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SmobotCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        host = entry.data[CONF_HOST]
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Smobot",
            manufacturer="IOT Controls, LLC",
            model="SMOBOT WiFi Damper Controller",
            configuration_url=f"http://{host}",
        )
