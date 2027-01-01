"""Select a Windows PC and its HASS.Agent command buttons."""

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_DEVICE_ID
from homeassistant.helpers import device_registry as dr, entity_registry as er, selector

from .bridge import async_agent_serial, async_is_custom_button
from .const import CONF_OFF_BUTTON, CONF_ON_BUTTON, DOMAIN, HASS_AGENT_DOMAIN

DEFAULT_COMMAND_NAMES = {
    CONF_ON_BUTTON: {"signalrgb simple on", "pc rgb on", "rgb pc nyala"},
    CONF_OFF_BUTTON: {"signalrgb simple off", "pc rgb off", "rgb pc mati"},
}


class SignalRgbConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure one SignalRGB PC per entry."""

    VERSION = 1
    _device_id: str

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose a HASS.Agent PC."""
        agent_entries = self.hass.config_entries.async_entries(HASS_AGENT_DOMAIN)
        if not agent_entries:
            return self.async_abort(reason="agent_not_configured")

        registry = dr.async_get(self.hass)
        devices = {
            device.id: device
            for entry in agent_entries
            for device in dr.async_entries_for_config_entry(registry, entry.entry_id)
            if async_agent_serial(device) is not None
        }
        if not devices:
            return self.async_abort(reason="no_agent_devices")

        if user_input is not None:
            device_id = user_input[CONF_DEVICE_ID]
            if device_id not in devices:
                return self.async_abort(reason="device_removed")
            await self.async_set_unique_id(device_id)
            self._abort_if_unique_id_configured()
            self._device_id = device_id
            return await self.async_step_commands()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_DEVICE_ID): _select(
                        {
                            device_id: device.name_by_user or device.name or device_id
                            for device_id, device in devices.items()
                        }
                    )
                }
            ),
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow remapping buttons after a Windows command is replaced."""
        self._device_id = self._get_reconfigure_entry().data[CONF_DEVICE_ID]
        return await self.async_step_commands()

    async def async_step_commands(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose two commands from the selected PC."""
        device = dr.async_get(self.hass).async_get(self._device_id)
        if device is None or (serial := async_agent_serial(device)) is None:
            return self.async_abort(reason="device_removed")

        registry = er.async_get(self.hass)
        commands = {
            button.unique_id: button
            for button in er.async_entries_for_device(registry, self._device_id)
            if async_is_custom_button(button, self._device_id, serial)
        }
        if len(commands) < 2:
            return self.async_abort(reason="missing_commands")

        errors = {}
        reconfigure = self.source == config_entries.SOURCE_RECONFIGURE
        if user_input is not None:
            on_button = user_input[CONF_ON_BUTTON]
            off_button = user_input[CONF_OFF_BUTTON]
            if on_button == off_button:
                errors["base"] = "same_command"
            elif on_button not in commands or off_button not in commands:
                errors["base"] = "command_removed"
            else:
                data = {CONF_DEVICE_ID: self._device_id, **user_input}
                if reconfigure:
                    return self.async_update_reload_and_abort(
                        self._get_reconfigure_entry(), data_updates=data
                    )
                name = device.name_by_user or device.name or "Windows PC"
                return self.async_create_entry(title=f"{name} SignalRGB", data=data)

        select = _select(
            {
                key: f"{button.name or button.original_name or button.entity_id} ({button.entity_id})"
                for key, button in commands.items()
            }
        )
        existing = self._get_reconfigure_entry().data if reconfigure else {}
        schema = {}
        for field, names in DEFAULT_COMMAND_NAMES.items():
            matches = [
                key
                for key, button in commands.items()
                if (button.original_name or button.name or "").casefold().strip() in names
            ]
            preferred = (user_input or existing).get(field)
            default = preferred if preferred in commands else None
            if default is None and len(matches) == 1:
                default = matches[0]
            if default is None:
                schema[vol.Required(field)] = select
            else:
                schema[vol.Required(field, default=default)] = select

        return self.async_show_form(
            step_id="commands",
            data_schema=vol.Schema(schema),
            errors=errors,
            description_placeholders={"pc": device.name_by_user or device.name or "Windows PC"},
        )


def _select(options: dict[str, str]) -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[
                selector.SelectOptionDict(value=value, label=label)
                for value, label in sorted(options.items(), key=lambda item: item[1].casefold())
            ],
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )
