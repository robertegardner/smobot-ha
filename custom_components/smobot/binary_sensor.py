"""Binary sensors for the Smobot integration."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import SmobotConfigEntry, SmobotCoordinator
from .entity import SmobotEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmobotConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Smobot binary sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        [SmobotLidSensor(coordinator), SmobotConnectivitySensor(coordinator)]
    )


class SmobotLidSensor(SmobotEntity, BinarySensorEntity):
    """Lid open.

    The controller reports the opening; the closing is worked out from the pit
    temperature (see lid.py). Unknown while lid detection is switched off on
    the controller.
    """

    _attr_translation_key = "lid"
    _attr_device_class = BinarySensorDeviceClass.OPENING

    def __init__(self, coordinator: SmobotCoordinator) -> None:
        super().__init__(coordinator, "lid")

    @property
    def is_on(self) -> bool | None:
        if (status := self.coordinator.data) is None:
            return None
        return status.lid_open


class SmobotConnectivitySensor(SmobotEntity, BinarySensorEntity):
    """Whether the grill controller is reachable (i.e. powered on).

    Stays available even when polling fails so automations can trigger on
    the grill powering on or off.
    """

    _attr_translation_key = "connectivity"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SmobotCoordinator) -> None:
        super().__init__(coordinator, "connectivity")

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return self.coordinator.last_update_success
