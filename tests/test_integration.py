"""Test the config flow and switching paths against Home Assistant Core."""

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockModule,
    MockPlatform,
    mock_integration,
    mock_platform,
)

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntryState, ConfigFlow
from homeassistant.const import CONF_DEVICE_ID, STATE_UNAVAILABLE
from homeassistant.core import Context
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo

from custom_components.signalrgb_simple.const import (
    CONF_OFF_BUTTON,
    CONF_ON_BUTTON,
    DOMAIN,
    HASS_AGENT_DOMAIN,
)

pytestmark = pytest.mark.asyncio


@pytest.fixture
def mock_bluetooth_adapters():
    """These tests use neither Bluetooth nor a Bluetooth adapter mock."""


class AgentButton(ButtonEntity):
    """Simulate a .NET10 button with the real registry identity format."""

    _attr_has_entity_name = True

    def __init__(self, serial, direction, presses):
        self._attr_name = f"SignalRGB Simple {direction.title()}"
        self._attr_unique_id = f"button_{serial}_customcmd_{direction}"
        self._attr_device_info = DeviceInfo(
            identifiers={(HASS_AGENT_DOMAIN, serial)}, name=f"PC {serial}"
        )
        self._presses = presses

    async def async_press(self):
        self._presses.append((self.unique_id, self._context.id))


@pytest.fixture
def agent_presses(hass, enable_custom_integrations):
    """Provide two real button entities for each simulated HASS.Agent PC."""
    presses = []

    class AgentConfigFlow(ConfigFlow, domain=HASS_AGENT_DOMAIN):
        """Identify the simulated config entry version."""

    async def setup_agent_entry(hass, entry):
        await hass.config_entries.async_forward_entry_setups(entry, ("button",))
        return True

    async def setup_agent_buttons(hass, entry, add_entities):
        add_entities(AgentButton(entry.unique_id, command, presses) for command in ("on", "off"))

    mock_integration(
        hass,
        MockModule(HASS_AGENT_DOMAIN, async_setup_entry=setup_agent_entry),
        built_in=False,
    )
    mock_platform(hass, f"{HASS_AGENT_DOMAIN}.config_flow", built_in=False)
    mock_platform(
        hass,
        f"{HASS_AGENT_DOMAIN}.button",
        MockPlatform(async_setup_entry=setup_agent_buttons),
        built_in=False,
    )
    return presses


async def add_pc(hass, serial):
    """Register a simulated HASS.Agent PC and wait for discovery."""
    agent_entry = MockConfigEntry(domain=HASS_AGENT_DOMAIN, unique_id=serial)
    agent_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(agent_entry.entry_id)
    await hass.async_block_till_done()
    return dr.async_get(hass).async_get_device(identifiers={(HASS_AGENT_DOMAIN, serial)})


async def open_command_step(hass, device):
    """Open the configuration form and select a PC."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["step_id"] == "user"
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_DEVICE_ID: device.id}
    )


async def configure_pc(hass, device, serial):
    """Save the integration entry through its normal config flow."""
    form = await open_command_step(hass, device)
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"],
        {CONF_ON_BUTTON: f"button_{serial}_customcmd_on", CONF_OFF_BUTTON: f"button_{serial}_customcmd_off"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert result["result"].state is ConfigEntryState.LOADED
    return result["result"]


async def test_configure_and_dispatch_two_pcs(hass, agent_presses):
    """Separate PCs, integration-owned buttons and actions dispatch correctly."""
    source_a = await add_pc(hass, "alpha")
    source_b = await add_pc(hass, "beta")
    entry_a = await configure_pc(hass, source_a, "alpha")
    await configure_pc(hass, source_b, "beta")

    devices = dr.async_get(hass)
    device_a = devices.async_get_device(identifiers={(DOMAIN, source_a.id)})
    device_b = devices.async_get_device(identifiers={(DOMAIN, source_b.id)})
    assert device_a.id != device_b.id
    assert device_a.via_device_id == source_a.id

    entities = er.async_get(hass)
    on_entity = entities.async_get_entity_id("button", DOMAIN, f"{source_a.id}_{CONF_ON_BUTTON}")
    context = Context()
    await hass.services.async_call("button", "press", {"entity_id": on_entity}, blocking=True, context=context)
    await hass.services.async_call(DOMAIN, "turn_off", {"device_id": device_b.id}, blocking=True, context=context)
    assert agent_presses == [
        ("button_alpha_customcmd_on", context.id),
        ("button_beta_customcmd_off", context.id),
    ]

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "turn_off", {"device_id": source_a.id}, blocking=True)
    assert await hass.config_entries.async_unload(entry_a.entry_id)
    assert hass.services.has_service(DOMAIN, "turn_on")


async def test_source_rename_and_offline(hass, agent_presses):
    """Renaming follows the command's stable ID, and an offline source is visible."""
    source = await add_pc(hass, "alpha")
    await configure_pc(hass, source, "alpha")

    registry = er.async_get(hass)
    source_entity = registry.async_get_entity_id("button", HASS_AGENT_DOMAIN, "button_alpha_customcmd_on")
    renamed = "button.renamed_signalrgb_source"
    registry.async_update_entity(source_entity, new_entity_id=renamed)
    await hass.async_block_till_done()

    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, source.id)})
    await hass.services.async_call(DOMAIN, "turn_on", {"device_id": device.id}, blocking=True)
    assert agent_presses[0][0] == "button_alpha_customcmd_on"

    hass.states.async_set(renamed, STATE_UNAVAILABLE)
    await hass.async_block_till_done()
    on_entity = registry.async_get_entity_id("button", DOMAIN, f"{source.id}_{CONF_ON_BUTTON}")
    assert hass.states.get(on_entity).state == STATE_UNAVAILABLE
    with pytest.raises(HomeAssistantError) as error:
        await hass.services.async_call(DOMAIN, "turn_on", {"device_id": device.id}, blocking=True)
    assert error.value.translation_key == "source_unavailable"
    assert len(agent_presses) == 1


async def test_duplicate_mapping_and_reconfiguration(hass, agent_presses):
    """Reject identical commands and allow remapping an existing entry."""
    source = await add_pc(hass, "alpha")
    form = await open_command_step(hass, source)
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"],
        {CONF_ON_BUTTON: "button_alpha_customcmd_on", CONF_OFF_BUTTON: "button_alpha_customcmd_on"},
    )
    assert result["errors"] == {"base": "same_command"}
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"],
        {CONF_ON_BUTTON: "button_alpha_customcmd_on", CONF_OFF_BUTTON: "button_alpha_customcmd_off"},
    )
    entry = result["result"]
    await hass.async_block_till_done()
    reconfigure = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
    )
    assert reconfigure["step_id"] == "commands"
    result = await hass.config_entries.flow.async_configure(
        reconfigure["flow_id"],
        {CONF_ON_BUTTON: "button_alpha_customcmd_off", CONF_OFF_BUTTON: "button_alpha_customcmd_on"},
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.data[CONF_ON_BUTTON] == "button_alpha_customcmd_off"
