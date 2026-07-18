"""Config flow for the Smobot integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST

from . import create_smobot_session
from .api import SmobotClient, SmobotError
from .const import DOMAIN

USER_SCHEMA = vol.Schema({vol.Required(CONF_HOST): str})


class SmobotConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the Smobot config flow."""

    VERSION = 1

    def __init__(self) -> None:
        self._host: str | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the host and try to reach it."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            self._async_abort_entries_match({CONF_HOST: host})
            self._host = host

            session = create_smobot_session()
            client = SmobotClient(host, session)
            try:
                await client.get_status()
            except SmobotError:
                # A powered-off grill is normal; offer to add it anyway.
                return await self.async_step_confirm_offline()
            finally:
                await session.close()

            return self._create_entry()

        return self.async_show_form(
            step_id="user", data_schema=USER_SCHEMA, errors=errors
        )

    async def async_step_confirm_offline(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Device unreachable — confirm adding it unverified."""
        if user_input is not None:
            return self._create_entry()
        return self.async_show_form(
            step_id="confirm_offline",
            data_schema=vol.Schema({}),
            description_placeholders={"host": self._host or ""},
        )

    def _create_entry(self) -> ConfigFlowResult:
        assert self._host is not None
        return self.async_create_entry(
            title=f"Smobot ({self._host})", data={CONF_HOST: self._host}
        )
