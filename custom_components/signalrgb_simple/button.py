"""Expose RGB On and Off under a dedicated SignalRGB device."""

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_DEVICE_ID
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from .bridge import async_agent_serial, async_press, async_source_available, async_source_entity_id
from .const import CONF_OFF_BUTTON, CONF_ON_BUTTON, DOMAIN, HASS_AGENT_DOMAIN

BUTTONS = (
    ButtonEntityDescription(key=CONF_ON_BUTTON, translation_key="on", icon="mdi:lightbulb-on"),
    ButtonEntityDescription(key=CONF_OFF_BUTTON, translation_key="off", icon="mdi:lightbulb-off"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the two controls for a configured PC."""
    source_id = entry.data[CONF_DEVICE_ID]
    source = dr.async_get(hass).async_get(source_id)
    serial = async_agent_serial(source) if source is not None else None

    device_info = DeviceInfo(
        identifiers={(DOMAIN, source_id)},
        name=entry.title,
        manufacturer="SignalRGB Simple Integration",
    )
    if serial is not None:
        device_info["via_device"] = (HASS_AGENT_DOMAIN, serial)

    async_add_entities(
        SignalRgbButton(device_info, source_id, entry.data[description.key], description)
        for description in BUTTONS
    )


class SignalRgbButton(ButtonEntity):
    """Request playback or pause of the current SignalRGB canvas."""

    _attr_has_entity_name = True

    def __init__(
        self,
        device_info: DeviceInfo,
        device_id: str,
        source_unique_id: str,
        description: ButtonEntityDescription,
    ) -> None:
        """Initialize one command button."""
        self.entity_description = description
        self._attr_device_info = device_info
        self._attr_unique_id = f"{device_id}_{description.key}"
        self._device_id = device_id
        self._source_unique_id = source_unique_id
        self._source_entity_id: str | None = None
        self._unsubscribe_source = None

    @property
    def available(self) -> bool:
        """Mirror availability of the mapped custom command."""
        return async_source_available(self.hass, self._source_entity_id)

    async def async_added_to_hass(self) -> None:
        """Subscribe to upstream availability and entity ID changes."""
        self._async_bind_source()
        self.async_on_remove(self._async_unbind_source)
        self.async_on_remove(
            self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._async_registry_updated)
        )

    @callback
    def _async_unbind_source(self) -> None:
        if self._unsubscribe_source is not None:
            self._unsubscribe_source()
            self._unsubscribe_source = None

    @callback
    def _async_bind_source(self) -> None:
        self._async_unbind_source()
        self._source_entity_id = async_source_entity_id(
            self.hass, self._device_id, self._source_unique_id
        )
        if self._source_entity_id is not None:
            self._unsubscribe_source = async_track_state_change_event(
                self.hass, self._source_entity_id, self._async_source_changed
            )

    @callback
    def _async_source_changed(self, event: Event) -> None:
        self.async_write_ha_state()

    @callback
    def _async_registry_updated(self, event: Event) -> None:
        entity_id = event.data["entity_id"]
        entry = er.async_get(self.hass).async_get(entity_id)
        if (
            self._source_entity_id in (entity_id, event.data.get("old_entity_id"))
            and self._source_entity_id is not None
        ) or (
            entry is not None
            and entry.platform == HASS_AGENT_DOMAIN
            and entry.unique_id == self._source_unique_id
        ):
            self._async_bind_source()
            self.async_write_ha_state()

    async def async_press(self) -> None:
        """Run the mapped command."""
        await async_press(self.hass, self._device_id, self._source_unique_id, self._context)
