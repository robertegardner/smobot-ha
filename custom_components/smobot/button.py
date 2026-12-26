"""Buttons for the Smobot integration."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import SmobotConfigEntry, SmobotCoordinator
from .entity import SmobotEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmobotConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Smobot buttons."""
    async_add_entities([SmobotResetCookTimerButton(entry.runtime_data)])


class SmobotResetCookTimerButton(SmobotEntity, ButtonEntity):
    """Restart the cook timer from zero; clears it when the grill is off."""

    _attr_translation_key = "reset_cook_timer"
    _attr_icon = "mdi:timer-refresh-outline"

    def __init__(self, coordinator: SmobotCoordinator) -> None:
        super().__init__(coordinator, "reset_cook_timer")

    @property
    def available(self) -> bool:
        return True

    async def async_press(self) -> None:
        self.coordinator.reset_cook_timer()
