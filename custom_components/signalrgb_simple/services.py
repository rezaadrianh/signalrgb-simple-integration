"""Register the integration's On and Off actions."""

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_DEVICE_ID, CONF_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr

from .bridge import async_press
from .const import CONF_OFF_BUTTON, CONF_ON_BUTTON, DOMAIN, SERVICE_TURN_OFF, SERVICE_TURN_ON

SERVICE_SCHEMA = vol.Schema({vol.Required(ATTR_DEVICE_ID): cv.string})


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the two actions for use in automations and scripts."""

    async def async_handle(call: ServiceCall) -> None:
        device = dr.async_get(hass).async_get(call.data[ATTR_DEVICE_ID])
        entry = next(
            (
                entry
                for entry in hass.config_entries.async_entries(DOMAIN)
                if device is not None
                and entry.entry_id in device.config_entries
                and (DOMAIN, entry.data[CONF_DEVICE_ID]) in device.identifiers
            ),
            None,
        )
        if entry is None or entry.state is not ConfigEntryState.LOADED:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="invalid_device")

        key = CONF_ON_BUTTON if call.service == SERVICE_TURN_ON else CONF_OFF_BUTTON
        await async_press(hass, entry.data[CONF_DEVICE_ID], entry.data[key], call.context)

    for service in (SERVICE_TURN_ON, SERVICE_TURN_OFF):
        hass.services.async_register(DOMAIN, service, async_handle, schema=SERVICE_SCHEMA)
