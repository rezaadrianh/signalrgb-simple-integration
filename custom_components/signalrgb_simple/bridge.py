"""Resolve configured HASS.Agent .NET10 command buttons."""

from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN, SERVICE_PRESS
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import DOMAIN, HASS_AGENT_DOMAIN


@callback
def async_agent_serial(device: dr.DeviceEntry) -> str | None:
    """Return the HASS.Agent identifier for this device."""
    return next(
        (serial for domain, serial in device.identifiers if domain == HASS_AGENT_DOMAIN),
        None,
    )


@callback
def async_is_custom_button(
    button: er.RegistryEntry, device_id: str, serial: str
) -> bool:
    """Allow only HASS.Agent .NET10 custom commands from the selected PC."""
    return (
        button.platform == HASS_AGENT_DOMAIN
        and button.domain == BUTTON_DOMAIN
        and button.device_id == device_id
        and not button.disabled
        and button.unique_id.startswith(f"button_{serial}_customcmd_")
    )


@callback
def async_source_entity_id(
    hass: HomeAssistant, device_id: str, unique_id: str
) -> str | None:
    """Resolve by registry identity so user-facing entity renames keep working."""
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(BUTTON_DOMAIN, HASS_AGENT_DOMAIN, unique_id)
    device = dr.async_get(hass).async_get(device_id)
    if entity_id is None or device is None:
        return None

    serial = async_agent_serial(device)
    button = registry.async_get(entity_id)
    if serial is None or button is None or not async_is_custom_button(button, device_id, serial):
        return None
    return entity_id


@callback
def async_source_available(hass: HomeAssistant, entity_id: str | None) -> bool:
    """Check whether the source exists and can accept a command."""
    if entity_id is None:
        return False
    state = hass.states.get(entity_id)
    return state is not None and state.state != STATE_UNAVAILABLE


async def async_press(
    hass: HomeAssistant,
    device_id: str,
    unique_id: str,
    context: Context | None,
) -> None:
    """Press only the mapped command, preserving the calling user's context."""
    entity_id = async_source_entity_id(hass, device_id, unique_id)
    if entity_id is None:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="source_missing")
    if not async_source_available(hass, entity_id):
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="source_unavailable")

    await hass.services.async_call(
        BUTTON_DOMAIN,
        SERVICE_PRESS,
        {ATTR_ENTITY_ID: entity_id},
        blocking=True,
        context=context,
    )
