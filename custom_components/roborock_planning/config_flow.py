"""Config flow: kies de Roborock-integratie waarvan de planning getoond wordt."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import CONF_ROBOROCK_ENTRY_ID, DOMAIN, ROBOROCK_DOMAIN


class RoborockPlanningConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Kies de Roborock-config-entry (automatisch als er maar één is)."""
        entries = [
            e
            for e in self.hass.config_entries.async_entries(ROBOROCK_DOMAIN)
            if e.disabled_by is None
        ]
        if not entries:
            return self.async_abort(reason="geen_roborock")

        if user_input is None and len(entries) > 1:
            return self.async_show_form(
                step_id="user",
                data_schema=vol.Schema(
                    {
                        vol.Required(CONF_ROBOROCK_ENTRY_ID): vol.In(
                            {e.entry_id: e.title for e in entries}
                        )
                    }
                ),
            )

        entry_id = user_input[CONF_ROBOROCK_ENTRY_ID] if user_input else entries[0].entry_id
        await self.async_set_unique_id(entry_id)
        self._abort_if_unique_id_configured()
        # Bewust niet de titel van de Roborock-entry overnemen: dat is het e-mailadres.
        return self.async_create_entry(
            title="Roborock planning", data={CONF_ROBOROCK_ENTRY_ID: entry_id}
        )
