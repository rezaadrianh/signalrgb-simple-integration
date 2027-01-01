# SignalRGB Simple Integration

Turn the lights of a Windows PC on and off from Home Assistant with SignalRGB Free. Off pauses the canvas. On resumes the active effect with its current color and brightness settings.

Each PC has its own SignalRGB device, two buttons, and a target for the `signalrgb_simple.turn_on` and `signalrgb_simple.turn_off` actions. Configure each Windows PC separately.

## Requirements

- Home Assistant 2026.6 or later and HACS.
- [SignalRGB](https://signalrgb.com/download/) on a Windows PC with supported lighting devices. SignalRGB Free provides the two macro slots this setup uses.
- [HASS.Agent .NET10](https://hass-agent.com/) on each Windows PC and [HASS.Agent .NET10 Integration](https://hass-agent.com/integration/) in Home Assistant. Use version 10.15.0 or newer on both sides.
- The HASS.Agent tray app and SignalRGB run in the same logged-in Windows session. Connect the tray app over **HA API (WebSocket)** or **MQTT**.

## 1. Prepare each Windows PC

If you already have two working HASS.Agent custom buttons that **play and pause** the SignalRGB canvas, you can reuse them. Continue to [Install in Home Assistant](#2-install-in-home-assistant).

Download or clone this repository and open PowerShell in the extracted repository. Run the helper setup once.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\windows\Install-SignalRgbSimple.ps1"
```

The setup compiles two small GUI-subsystem executables from the included C# source and prints their paths. Each executable runs briefly without opening a window. It serves as an application-start trigger for SignalRGB. The setup only writes the trigger files and runs without administrator privileges.

In **SignalRGB → Macros**, create and enable the two macros below. Turn on **Macros Enabled** at the top of the page.

| When | Target EXE name | Then | Mode |
| --- | --- | --- | --- |
| Application Started | `SignalRgbSimpleOn.exe` | Play/Pause Canvas | Play |
| Application Started | `SignalRgbSimpleOff.exe` | Play/Pause Canvas | Pause |

In **HASS.Agent .NET10 → Capabilities → Custom commands**, add two commands. Use type **Program**, leave **Arguments** empty, and check **Active** and **Tray app**.

| Name in HA | Command or script |
| --- | --- |
| SignalRGB Simple On | Full path to `SignalRgbSimpleOn.exe` printed by the setup |
| SignalRGB Simple Off | Full path to `SignalRgbSimpleOff.exe` printed by the setup |

Use **Browse** if convenient. Click **OK** on each command and **Save** in HASS.Agent. Verify both command buttons appear on the PC's HASS.Agent device in Home Assistant. Test Off, wait for the keyboard or PC LEDs to go dark, then test On. SignalRGB should resume the current effect without opening its window.

## 2. Install in Home Assistant

[Open the repository in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=rezaadrianh&repository=signalrgb-simple-integration&category=integration), or add it manually as follows.

1. Open **HACS → ⋮ → Custom repositories**.
2. Add `https://github.com/rezaadrianh/signalrgb-simple-integration` with type **Integration**.
3. Download **SignalRGB Simple Integration** and restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration → SignalRGB Simple Integration**.
5. Select your Windows PC and the two HASS.Agent custom commands for it. Commands named **SignalRGB Simple On** and **SignalRGB Simple Off** are suggested automatically.
6. Open the new SignalRGB device and test **PC RGB Off** and **PC RGB On**. Add them to a dashboard as needed.

Repeat steps 4–6 for each additional PC. Use **Reconfigure** on an entry to change its command mapping. You can hide the original HASS.Agent buttons from dashboards. Keep those entities enabled so the new integration can use them.

## Automations

In the action editor, choose **SignalRGB Simple Integration: Turn off PC RGB** or **Turn on PC RGB**, then select the device created by this integration.

```yaml
action: signalrgb_simple.turn_off
data:
  device_id: YOUR_SIGNALRGB_DEVICE_ID
```

You can also call `button.press` on the integration's own On and Off entities. A button press indicates that a command was requested. SignalRGB Free does not report the physical LED state through this setup.

## Troubleshooting

- **The PC or commands are missing.** Confirm the Windows client is connected, the source commands are active in its tray app, and the corresponding entities are enabled in Home Assistant. The HASS.Agent Local HTTP API connection supports notifications only. Use HA API (WebSocket) or MQTT for commands.
- **The source button runs but the LEDs stay the same.** Open SignalRGB and confirm both macros are enabled. Check the EXE names and select **Play** and **Pause** explicitly. Allow a few seconds for SignalRGB to pick up each launch.
- **The PC is offline.** Wake it and make sure HASS.Agent and SignalRGB are running in the signed-in user's session.

SignalRGB Simple Integration is an independent project. It uses the connected HASS.Agent custom button entities and the built-in SignalRGB macro system. It does not require the SignalRGB Pro Local API.

## Development

Run the tests in an isolated Linux environment using Python 3.14.2 or newer.

```sh
python -m pip install -r requirements-test.txt
python -m pytest -q
```

The tests use Home Assistant Core with a simulated HASS.Agent integration. They cover PC selection, button and action dispatch, entity renames, offline commands, and reconfiguration.
