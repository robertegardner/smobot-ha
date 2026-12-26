"""End-to-end tests: config flow, entity setup, setpoint write, offline grill."""

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.climate import (
    ATTR_TEMPERATURE,
    DOMAIN as CLIMATE_DOMAIN,
    SERVICE_SET_TEMPERATURE,
)
from homeassistant.const import ATTR_ENTITY_ID, CONF_HOST, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.smobot.api import SmobotConnectionError, SmobotStatus
from custom_components.smobot.const import DOMAIN

LIVE_PAYLOAD = {
    "time": "00:00:00", "grl": 219, "fd1": 141, "fd2": 999, "err": 6,
    "p": 5, "i": 25, "d": 0, "dpr": 30, "ld": 0, "set": 225, "ds": 1,
    "sot": 1, "kp": 80, "ki": 60, "kd": 100, "flg": 67,
}
STATUS = SmobotStatus.from_json(LIVE_PAYLOAD)


def _patch_client(**kwargs):
    return patch(
        "custom_components.smobot.SmobotClient",
        return_value=AsyncMock(**kwargs),
    )


async def test_config_flow_creates_entry(hass: HomeAssistant) -> None:
    with patch(
        "custom_components.smobot.config_flow.SmobotClient",
        return_value=AsyncMock(get_status=AsyncMock(return_value=STATUS)),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}
        )
        assert result["type"] == "form"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: "192.168.5.68"}
        )
    assert result["type"] == "create_entry"
    assert result["data"] == {CONF_HOST: "192.168.5.68"}


async def test_config_flow_offline_confirm(hass: HomeAssistant) -> None:
    with patch(
        "custom_components.smobot.config_flow.SmobotClient",
        return_value=AsyncMock(
            get_status=AsyncMock(side_effect=SmobotConnectionError("off"))
        ),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: "192.168.5.68"}
        )
        assert result["step_id"] == "confirm_offline"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {}
        )
    assert result["type"] == "create_entry"


async def _setup_entry(hass: HomeAssistant, client) -> MockConfigEntry:
    # The grill reports °F; keep hass in US units so states match the payload.
    hass.config.units = US_CUSTOMARY_SYSTEM
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_HOST: "192.168.5.68"})
    entry.add_to_hass(hass)
    with (
        patch("custom_components.smobot.SmobotClient", return_value=client),
        patch("custom_components.smobot.create_smobot_session"),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


async def test_entities_created_with_live_payload(hass: HomeAssistant) -> None:
    client = AsyncMock(get_status=AsyncMock(return_value=STATUS))
    await _setup_entry(hass, client)

    climate = hass.states.get("climate.smobot")
    assert climate is not None
    assert climate.attributes["current_temperature"] == 219
    assert climate.attributes["temperature"] == 225

    assert hass.states.get("sensor.smobot_pit_temperature").state == "219"
    assert hass.states.get("sensor.smobot_food_probe_1").state == "141"
    # 999 sentinel -> unknown
    assert hass.states.get("sensor.smobot_food_probe_2").state == "unknown"
    assert hass.states.get("sensor.smobot_damper_position").state == "30"
    # ld 0 = lid detection switched off on the controller
    assert hass.states.get("binary_sensor.smobot_lid").state == "unknown"
    assert hass.states.get("binary_sensor.smobot_connectivity").state == "on"


async def test_setpoint_service_calls_client(hass: HomeAssistant) -> None:
    client = AsyncMock(get_status=AsyncMock(return_value=STATUS))
    await _setup_entry(hass, client)

    await hass.services.async_call(
        CLIMATE_DOMAIN,
        SERVICE_SET_TEMPERATURE,
        {ATTR_ENTITY_ID: "climate.smobot", ATTR_TEMPERATURE: 250},
        blocking=True,
    )
    client.set_setpoint.assert_awaited_once_with(250)


async def test_setup_succeeds_with_grill_off(hass: HomeAssistant) -> None:
    """A powered-off grill must not block setup; entities are unavailable."""
    client = AsyncMock(
        get_status=AsyncMock(side_effect=SmobotConnectionError("unreachable"))
    )
    entry = await _setup_entry(hass, client)

    assert entry.state.value == "loaded"
    assert hass.states.get("climate.smobot").state == STATE_UNAVAILABLE
    assert hass.states.get("sensor.smobot_pit_temperature").state == STATE_UNAVAILABLE
    # Connectivity sensor stays available and reports the grill as off(line)
    assert hass.states.get("binary_sensor.smobot_connectivity").state == "off"


async def test_cook_timer_runs_and_resets(hass: HomeAssistant, freezer) -> None:
    """Hot pit starts the timer; the button restarts it from zero."""
    client = AsyncMock(get_status=AsyncMock(return_value=STATUS))
    entry = await _setup_entry(hass, client)
    coordinator = entry.runtime_data

    timer = hass.states.get("sensor.smobot_cook_timer")
    assert timer.state == "00:00:00"
    assert timer.attributes["running"] is True

    freezer.tick(3725)
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.smobot_cook_timer").state == "01:02:05"

    await hass.services.async_call(
        "button",
        "press",
        {ATTR_ENTITY_ID: "button.smobot_reset_cook_timer"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.smobot_cook_timer").state == "00:00:00"
    assert coordinator.cook_timer.running


async def test_cook_timer_idle_with_grill_off(hass: HomeAssistant) -> None:
    """Grill off: the timer is still readable and shows zero."""
    client = AsyncMock(
        get_status=AsyncMock(side_effect=SmobotConnectionError("unreachable"))
    )
    await _setup_entry(hass, client)

    timer = hass.states.get("sensor.smobot_cook_timer")
    assert timer.state == "00:00:00"
    assert timer.attributes["running"] is False


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ({"ld": 0}, None),      # detection off
        ({}, None),
        ({"ld": 1}, False),     # armed, lid shut
        ({"ld": 2}, False),     # stays at 2 after the lid is shut
        ({"ld": 0, "LID": 1}, True),
        ({"ld": 1, "LID": 0}, False),
    ],
)
def test_lid_parsing(payload, expected) -> None:
    from custom_components.smobot.api import parse_lid_open

    assert parse_lid_open(payload) is expected
