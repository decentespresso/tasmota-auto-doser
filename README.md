# Tasmota Grind by Weight Firmware

Decent Espresso firmware for controlling a grinder from an HDS scale. The three grinder builds in this checkout accept Bluetooth Low Energy (BLE) or legacy TCP over Wi-Fi, one connection at a time.

This is not a general Tasmota distribution. Official Tasmota binaries do not include the grinder driver.

Build from this checkout for dual control. The published [v2.0.1 firmware](https://github.com/decentespresso/tasmota-auto-doser/releases/tag/v2.0.1) is BLE-only; [v1.1.0](https://github.com/decentespresso/tasmota-auto-doser/releases/tag/v1.1.0) is TCP-only. License: [GPL-3.0-only](LICENSE.txt).

## Quick Install

For a new NOUS A6T, the [step-by-step setup guide with screenshots](docs/plug-setup.md) covers Wi-Fi setup, configuration backup, and firmware upload. Use the [dual-transport checks](docs/grinder-ble.md#verification) after uploading.

Build the firmware below for your plug model.

Use:

- `tasmota32-nous-a6t-grinder.bin` for the NOUS A6T plug.
- `tasmota32-grinder.bin` for validated classic ESP32 plugs with exactly one normal `Relay1`.
- `tasmota32c3-athom-v3-grinder.bin` for the Athom Tasmota ESP32-C3 Plug V3 (EU, UK and US variants), pending hardware validation.

Before flashing, disconnect the grinder. Back up the current Tasmota configuration, then upload the `.bin` file through the Tasmota web UI firmware upgrade page.

Do not use official Tasmota OTA binaries for grinder control. They do not contain the grinder driver.

Use HDS firmware with Grind by Weight. BLE scales do not require a shared network. For a TCP-only scale, use the [legacy setup](docs/grinder-tcp.md#hds-scale-setup) on the same trusted LAN. The scale chooses when to start and stop by weight. This does not add TCP to a BLE-only scale.

## Supported Devices

Device-specific builds:

- NOUS A6T, hardware-verified with the original TCP build. The BLE build still needs commissioning.
- Athom Tasmota ESP32-C3 Plug V3 (EU, UK and US variants, 4 MB flash), with the `tasmota32c3-athom-v3-grinder` build. A dry run on one Athom does not qualify other variants or establish physical cutoff timing. Keep the factory Tasmota GPIO template and calibration settings when upgrading.

Expected candidates:

- Classic ESP32 Tasmota plugs/modules with exactly one normal `Relay1`.
- The Tasmota template must not use `Relay2`, `Relay_b`, dimmer, shutter, Tuya MCU, serial relay, or other custom actuator drivers.

Not supported by the current builds:

- ESP8266.
- Other ESP32-C3 devices, ESP32-S2, ESP32-S3, ESP32-C6.
- Multi-relay, bistable relay, dimmer, shutter, and vendor-MCU relay devices.

See [the TCP hardware table](docs/grinder-tcp.md#hardware-support) for evidence from the previous firmware.

## How It Works

When idle the plug advertises BLE and, on a connected Wi-Fi station with IPv4, TCP port 31980. The first accepted connection reserves control before `HELLO`. A BLE owner closes the TCP listener; a TCP owner stops BLE advertising. Neither transport can take over a dose. After disconnect the plug turns OFF and discards queued commands before accepting a new session. A new `HELLO` and explicit `ON` are required.

The relay defaults to OFF. The firmware commands `Power1 OFF` on boot, owner disconnect, missing heartbeat, invalid input, `BYE`, `OFF` or `!`, maintenance, and unsupported relay layout.

Only the active owner can turn `Power1 ON`. The web UI, HTTP API, MQTT, buttons, rules, timers, and retained state cannot arm the grinder.

For Wi-Fi setup or web updates, disable grinder mode on the scale to disconnect it. The plug defers maintenance for the entire owner connection, even between doses when the relay is OFF.

On the HDS side, grinder mode starts only after the empty cup is stable, stops at cutoff, waits for cup removal before rearming, learns adaptive safety from valid shots, and keeps weighing responsive when the plug is offline.

**Neither transport authenticates the controller.** A device within BLE range or with network access to TCP port 31980 can claim an idle plug. Use only in a trusted area on an isolated, trusted LAN. Never forward the port. Use the BLE-only release if network control is not acceptable.

## HDS Scale Setup

First safe dry run:

1. Flash the plug and leave the grinder disconnected.
2. Confirm the Tasmota web UI shows `Power1 OFF`.
3. Place the HDS near the plug. No shared Wi-Fi network is needed for grinding.
4. Open the HDS setup menu and enter `Grinder Plug`.
5. Enable grinder mode.
6. Use `Select Plug` and choose the plug MAC shown by discovery.
7. Set `Target g` , `Safety g`, and `Zero Range`.
8. Complete [empty-grinder commissioning](docs/grinder-tcp.md#empty-grinder-commissioning) with no beans before dosing coffee (`Target g - Safety g` is the cutoff).

The HDS stores the selected plug by its factory Wi-Fi station MAC, which is advertised over BLE and verified in `HELLO` replies. The same MAC is visible on the Tasmota web UI status pages.

Check the target, safety, zero range, and zero hold values on your installed HDS before the dry test. Use the [versioned source defaults](docs/grinder-tcp.md#hds-settings) as a reference; saved settings and adaptive safety can differ.

See the [BLE protocol and checks](docs/grinder-ble.md). The older commissioning guide uses TCP commands; exercise the equivalent checks over BLE.

## Versioning

Public project releases use semantic versions, starting with `v1.0.0`.

The firmware reports the upstream Tasmota base version plus the image name. Look for `nous-a6t-grinder-dual`, `athom-v3-grinder-dual` or `grinder-dual32` to distinguish these builds from the older BLE-only images. The public release version is the GitHub release tag.

## Build From Source

```powershell
$env:PLATFORMIO_CORE_DIR = Join-Path $PWD '.pio-core-isolated'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
pio run -e tasmota32-nous-a6t-grinder
pio run -e tasmota32-grinder
pio run -e tasmota32c3-athom-v3-grinder
```

The generated OTA files are written under `build_output/firmware`.

## Release Workflow

Maintainer releases are created from tags named like:

```text
v1.0.0
```

Pull requests run the host tests and build all three grinder images with read-only permissions. Tag builds also attach the web-upload OTA `.bin` files and `SHA256SUMS.txt` to the GitHub Release.

See [docs/releasing.md](docs/releasing.md).

## Upstream Tasmota

This project is based on [arendst/Tasmota](https://github.com/arendst/Tasmota). For general Tasmota documentation, templates, commands, and migration notes, use the upstream docs:

- [Tasmota documentation](https://tasmota.github.io/docs)
- [Tasmota device templates](https://templates.blakadder.com)

## License

GPL-3.0-only. See [LICENSE.txt](LICENSE.txt).
