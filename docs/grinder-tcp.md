# Grinder TCP Firmware

This guide describes the legacy TCP-only firmware. The [dual-transport builds](grinder-ble.md) retain the TCP protocol, port, discovery records and scale setup described here, but stop the listener while BLE owns the plug. Their image labels, console commands and maintenance behavior differ. Do not use the legacy HTTP smoke scripts to qualify a dual build.

This project adds a native Tasmota driver for grinder control from an HDS scale over a local TCP connection. It is meant for trusted LAN use only. The plug MAC is an identity label, not authentication.

## Supported Firmware Builds

| Build env | Image label | Target |
| --- | --- | --- |
| `tasmota32-nous-a6t-grinder` | `nous-a6t-grinder` | Tested NOUS A6T compatibility build |
| `tasmota32-grinder` | `grinder-tcp32` | Generic classic ESP32 single-relay build |
| `tasmota32c3-athom-v3-grinder` | `athom-v3-grinder` | Athom ESP32-C3 Plug V3 (EU, UK and US variants); pending hardware validation |

All three builds enable `USE_GRINDER_TCP`, listen on TCP port `31980`, advertise `_grinderplug._tcp.local`, and keep Web UI file upload updates available. The Athom build retains model `ATHOM_EU_V3` for compatibility with existing clients and uses the same protocol and safety defaults as the classic ESP32 builds.

The `v1.1.0` Athom release still reports image label `athom-eu-v3-grinder`; only its download filename was renamed, not the binary contents.

The generic build is for classic ESP32 Tasmota devices only. It is not for ESP8266, ESP32-C3, ESP32-S2, ESP32-S3, ESP32-C6, dimmers, shutters, multi-relay devices, or bistable relay devices. Those chips need their own Tasmota binary families, and unsupported relay layouts are rejected at runtime.

Use the dedicated C3 image only for the Athom Tasmota ESP32-C3 Plug V3 (EU, UK and US variants). Do not upload either classic ESP32 image to this plug. Other C3 devices and Athom V2 or C5 models remain outside the supported device list.

## Hardware Support

The driver starts only when Tasmota reports:

- exactly one device relay: `TasmotaGlobal.devices_present == 1`
- one normal `GPIO_REL1`
- no second `GPIO_REL1`
- no bistable relay mode

This keeps templates out of the firmware. Configure the correct Tasmota template for the plug model, then the runtime guard decides whether the grinder TCP service may start.

The generic image supports classic ESP32 single normal-`Relay1` templates. Devices that need Tuya MCU, dimmer, shutter, bistable, serial, or vendor-specific relay drivers are outside this firmware's safety contract until validated separately.

Current support status:

| Device | Status | Notes |
| --- | --- | --- |
| NOUS A6T | Tested target | Classic ESP32, Tasmota pre-installed, `Relay 1` on GPIO13 |
| Athom Plug V3 (EU, UK and US variants) | Dedicated build; not hardware-tested here | ESP32-C3, 4 MB flash, normal `Relay 1` on GPIO5; preserve factory template and calibration |
| NOUS A8T | Expected candidate | Same single-relay ESP32 layout class as A6T; not hardware-tested here |
| Shelly Plus Plug S | Expected candidate | Classic ESP32 with one `Relay 1`; some stock firmware versions cannot OTA-flash to Tasmota |
| Sonoff POWR316 / POWR316D | Expected candidate | Classic ESP32 with one `Relay 1`; usually serial flashing, inline module form factor |
| Sonoff POWR320D | Not supported | Uses bistable `Relay_b` outputs; rejected by the guard |

Before buying or flashing another device, verify its Tasmota template shows one normal `Relay 1` and no `Relay 2`, `Relay_b`, dimmer, shutter, or special actuator output.

References:

- [Tasmota ESP32 docs](https://tasmota.github.io/docs/ESP32/)
- [Blakadder ESP32 device list](https://templates.blakadder.com/esp32.html)
- [NOUS A6T template](https://templates.blakadder.com/nous_A6T.html)
- [Athom EU Plug V3 hardware and template](https://de.athom.tech/blank-1/tasmota-esp32-c3-eu-plug-v3)
- [NOUS A8T template](https://templates.blakadder.com/nous_A8T.html)
- [Shelly Plus Plug S template](https://templates.blakadder.com/shelly_plus_plug_S.html)
- [Sonoff POWR316 template](https://templates.blakadder.com/sonoff_POWR316.html)
- [Sonoff POWR316D template](https://templates.blakadder.com/sonoff_POWR316D.html)
- [Sonoff POWR320D template](https://templates.blakadder.com/sonoff_POWR320D.html)

## Safety Behavior

On boot and while running, the firmware keeps `Power1` off unless the active TCP client has explicitly authorized it with `ON`.

The driver forces `Power1 OFF` on:

- boot/init
- Wi-Fi down
- TCP client disconnect
- heartbeat timeout
- invalid protocol input
- `BYE`
- `OFF`
- duplicate `OFF`
- unsupported relay layout

There is no fixed maximum `Power1 ON` duration. `ON` means the grinder has power available; it does not prove that the motor is running. The client must send `OFF`, `!`, or `BYE` when power is no longer needed, while disconnect and heartbeat timeout remain fail-safe shutdown paths.

It also blocks or immediately cancels non-TCP `Power1 ON` attempts from Web UI, HTTP API, MQTT, buttons, rules, timers, device groups, or retained state. External `OFF` clears TCP ownership.

At startup and before each TCP `ON`, the firmware clears `PowerLock1`, `PulseTime1`, and the power-on delay so retained Tasmota settings cannot block startup or stop a dose early. Responses are queued and sent with nonblocking socket writes. If an active-client response cannot be sent within 250 ms, the connection is closed and `Power1` is forced off.

The firmware applies quiet defaults for grinder use: MQTT publish/control, Home Assistant discovery, timers, rules, emulation, device groups, MI32 BLE, Matter, Wizmote, and Berry autoexec are disabled. mDNS is enabled. These are persistent Tasmota settings, so do not flash this profile onto a plug that should still be a general automation device.

Grinder builds also enforce mains-powered network behavior:

- `DeepSleepTime 0`: deep-sleep support is excluded from the build and any persisted deep-sleep interval is cleared.
- `SetOption127 1`: Wi-Fi power saving is disabled.
- `SetOption57 0`: the periodic 44-minute alternate-AP rescan is disabled.

An authenticated TCP client keeps the main loop awake even while `Power1` is off. Existing installations are migrated once when a persisted value differs; the main loop does not write these settings repeatedly.

## Empty-Grinder Commissioning

Test with the grinder and no beans. `Power1 OFF`, `Relay.On=0`, and TCP `state=OFF` report software relay state. The firmware has no contact feedback and cannot detect welded contacts or prove that the outlet is disconnected from mains.

1. Check the plug, socket, and grinder manufacturers' electrical limits, including motor starting/inrush current. A firmware-compatible GPIO template does not establish electrical suitability for a grinder.
2. Empty the grinder and check that its manufacturer permits running it without beans. Keep each test brief and within its empty-running and duty-cycle limits. Keep an independent mains disconnection within reach, such as an accessible wall switch or plug. Do not open the housing or use exposed mains probes.
3. Pair the HDS with the grinder disconnected. Disconnect mains power before connecting the empty grinder, prepare its own switch for operation according to its instructions, then restore power. Observe the motor after boot; it must stay stopped before an HDS `ON` command.
4. Run an HDS dry cycle: confirm the motor starts when the scale sends `ON`, operating the grinder's own switch if needed. Gradually add test material to the dosing cup over several seconds to simulate grounds until the scale reaches `target - safety`. Keep that material out of the grinder. Confirm the motor stops at cutoff; an empty grinder alone adds no weight and will not trigger cutoff. Observe the motor itself, not only the web UI or a relay click.
5. Check connection loss during a brief dry cycle: the motor must stop and stay stopped until a new HDS `ON` command. Repeat the stopped-motor observation after restarting the plug.
6. If the motor keeps running after OFF or any check fails, disconnect mains power and stop. Resolve the fault before adding beans or using the grinder.

Keep the independent mains disconnection accessible during use. Disconnect mains power before cleaning or servicing; a software OFF command is not electrical isolation.

## TCP Protocol

Clients connect to port `31980`. Commands are ASCII lines ending in `\n` or `\r\n`.

Commands:

```text
HELLO <scale_mac>
PING
ON
OFF
!
STATE
BYE
```

`!` is a one-byte fast-off command. It has the same relay behavior as `OFF`.

Responses:

```text
OK <plug_mac> state=OFF
OK <plug_mac> state=ON
BUSY <plug_mac>
ERR <plug_mac> reason=<token>
```

MAC strings must be uppercase colon-separated hex, for example `1C:69:20:0B:54:20`.

Only one pending or active TCP client is allowed. A second client receives `BUSY <plug_mac>` and is closed without changing the relay. Commands before `HELLO`, duplicate `HELLO`, extra arguments, bad MACs, invalid characters, embedded carriage returns, and line overflow return `ERR` where possible, then close fail-safe with the relay off.

The scale must verify the returned `plug_mac` against its selected plug MAC before using the plug.

## HDS Scale Setup

Before setup, flash the plug, leave the grinder disconnected, and confirm the Tasmota web UI shows `Power1 OFF`.

The HDS grinder mode lets the scale switch the grinder plug on and off. The grinder itself still needs to be ready to run. This feature controls plug power, not the physical grinder switch.

The scale:

- starts the plug only after the empty cup is stable
- stops the plug when the dose reaches the cutoff
- waits for cup removal before preparing the next dose
- learns a better safety value from normal shots over time
- keeps normal weighing responsive when the plug is offline
- enters a fail-safe error if the plug connection is lost while grinding

On the HDS scale:

1. Flash HDS firmware with grinder support.
2. Put the scale and plug on the same Wi-Fi network.
3. Open the HDS OLED menu.
4. Open `Grinder Plug`.
5. Select `Grinder On`.
6. Select `Select Plug`.
7. Choose the plug by MAC address, for example `1C:69:20:0B:54:20`.
8. Set `Target g`, `Safety g`, and `Zero Range`.
9. Leave the menu with `Back`.
10. Complete [empty-grinder commissioning](#empty-grinder-commissioning) with no beans before dosing coffee.

The scale stores the selected plug MAC, not the IP address. mDNS, hostname, and the cached IP address are only used to find the plug again.

`Grinder On` forces Wi-Fi on boot. From the normal weight view, hold both buttons for 500 ms to open the `Grinder Plug` menu when grinder mode is on. Use `Target g` there for quick dose changes.

### HDS Settings

HDS custom builds from [openScale v3.1.15 source](https://github.com/decentespresso/openscale/blob/22219ec71349a809a5f6fbf0a5ff43c4ec7e2c0b/include/grinder_runtime.h#L38-L49) with the `Grind by weight` feature included define these source defaults. A standard HDS release image can omit grinder support.

```text
Grinder: Off
Target: 15.0 g
Safety: 2.0 g
Zero range: -1.0 g to 1.0 g
Zero hold: 1000 ms
Target tolerance: 0.5 g
```

Read the values on your installed HDS before the dry test. Saved settings and adaptive safety can differ from these source defaults; other HDS versions can also differ. The plug firmware does not select these values or enforce a weight cutoff.

The HDS cutoff threshold is:

```text
target grams - safety grams
```

The current HDS firmware does not use latency compensation. Adaptive safety is the early-stop compensation.

Normal use:

1. Turn grinder mode on and select a plug.
2. Put the empty dosing cup on the scale.
3. Tare the scale.
4. Wait until the cup is stable inside the zero range.
5. The scale sends `ON` to the plug.
6. Start the grinder physically if needed.
7. The scale sends fast OFF (`!`) when cutoff is reached.
8. Remove the filled cup.
9. Put the empty cup back.
10. The scale rearms after the zero hold time.

Cutoff is blocked until all of these are true:

- tare is not pending
- weight has left zero range
- 1500 ms passed since leaving zero range
- a real grind pattern was confirmed
- weight is at or above `target - safety`
- the selected plug connection is still valid

If a cup or setup mass is placed on the scale before tare, the scale shows `tare cup` and blocks cutoff until the user tares or the weight returns to zero range.

After a valid grind, the scale compares final weight to target and adjusts safety for later shots. The adaptive value averages the last three valid recommendations and saves before deep sleep instead of on every loop.

Safety learning is skipped when the shot does not look like a normal grind: final weight never stabilizes, the cup is removed too early, weight drops after OFF, the grind stalls below target, average grind rate is too high, or the final result is too far from target.

During dosing, the scale keeps one TCP connection open, sends heartbeat `PING` messages, sends `ON` only while armed, and sends `OFF` or `!` at cutoff. If the TCP connection is lost while grinding, the scale enters an error state and the plug firmware fails safe to `Power1 OFF`.

## Discovery

The scale stores and shows the plug MAC address as the human-readable plug name, for example `1C:69:20:0B:54:20`. You can view the plug MAC on the Tasmota web UI main page or status pages before selecting it on the scale.

The plug advertises:

```text
_grinderplug._tcp.local
```

TXT fields:

```text
mac=<plug_mac>
name=<hostname>
model=<build_model>
proto=1
```

Multiple plugs share the service type. Their mDNS instance names are unique through the Tasmota hostname, and the scale must select by MAC.

## Network Recovery

The driver treats connection state, local IPv4 address, and BSSID as one network identity. A Wi-Fi reconnect, IP change, or BSSID change increments the network generation and invalidates the active client, listener, and mDNS service. This includes a roam where the DHCP address remains unchanged.

Every controlled listener restart forces `Power1 OFF`, revokes TCP ownership, closes active and pending `BUSY` clients, stops the old socket, removes the mDNS service, recreates port `31980`, restores `TCP_NODELAY`, and advertises protocol version `1` again. The `server_started` state is local driver bookkeeping; it does not prove remote HDS reachability or prevent recreation after a network generation changes.

Wi-Fi callbacks queue events for Tasmota to process on the main thread. The grinder driver observes the resulting network generation and also checks IP/BSSID identity at five-second intervals. Recovery timing includes main-loop and network-stack scheduling; callbacks do not rebuild listeners themselves.

The driver attempts mDNS registration when the listener starts. It retries a missing advertisement at five-second intervals while the relay is off and no HELLO-completed client is active. There is no periodic 60-second refresh. Listener restarts and responder recovery can cause a new registration attempt.

`GrinderRestart` runs the same fail-safe TCP and mDNS recreation path without rebooting the plug. It is intended for field diagnosis when the Web UI works but port `31980` does not.

### GrinderStatus

`GrinderStatus` returns one JSON object with these groups and fields:

| Group | Contents |
| --- | --- |
| `Net` | `Up`, `WL`, `IP`, `BSSID`, `RSSI`, `Gen`, `Link`, `Reason`, `RecoveryMs` |
| `TCP` | `Listen`, `Gen`, `Client`, `Hello`, `Closing`, `PeerIP`, `PeerPort`, `RxAge` |
| `mDNS` | `Ad`, `Up`, `MaxMs` |
| `Relay` | TCP ownership and software relay state |
| `Heap` | `Free`, `Min` |
| `Loop` | `MaxGapMs` |
| `Last` | `Event`, `Age`, `Net` |
| `Count` | `NetUp`, `NetDn`, `Link`, `WiFiDn`, `LostIP`, `GotIP`, `Restart`, `MdnsFail` |

`GrinderStatus.TCP.Listen` reports the driver's local startup state. It does not prove TCP reachability from the HDS. `GrinderStatus.mDNS.Ad` records successful local service/TXT registration, not discovery from another device. Confirm remote TCP communication through an HDS `HELLO`/`PING` exchange with the expected MAC, and confirm discovery from the same local network.

`GrinderStatus.Net.Up` reports a connected Wi-Fi station with IPv4. `GrinderStatus.Net.RecoveryMs` measures the captured Wi-Fi outage through the got-IP event; it is not a TCP or discovery recovery measurement. `GrinderStatus.Loop.MaxGapMs` and `GrinderStatus.mDNS.MaxMs` help identify main-loop or mDNS operation delays.

### GrinderDiag

`GrinderDiag` supplies the detailed counters and close/OFF reasons:

| Group | Contents |
| --- | --- |
| `Change` | `IP`, `BSSID` |
| `TCP` | `Start`, `Stop`, `Accept`, `Busy`, `Close`, `HelloTO`, `HeartbeatTO`, `Protocol` |
| `mDNS` | `Try`, `Ok`, `Fail`, `Down`, `SvcFail`, `TxtFail` |
| `Last` | `Close`, `Off` |

For a same-IP failure, compare `GrinderStatus.Net.BSSID`, `GrinderStatus.Net.Gen`, `GrinderStatus.Last.Net`, `GrinderStatus.Count.Restart`, `GrinderStatus.TCP.Gen`, and `GrinderDiag.Change.BSSID`. A detected BSSID change with the same IP should still advance the network and server generations. Use `GrinderDiag.Last.Close` and `GrinderDiag.Last.Off` for shutdown reasons, and `GrinderDiag.TCP.HelloTO`, `GrinderDiag.TCP.HeartbeatTO`, and `GrinderDiag.TCP.Protocol` for timeout/protocol counts.

## HDS Troubleshooting

If `Select Plug` finds nothing, check mDNS from another machine:

```powershell
dns-sd -B _grinderplug._tcp local
dns-sd -L "INSTANCE NAME HERE" _grinderplug._tcp local
```

Resolve the service's SRV record for the hostname and port. Its SRV port is `31980`; the port is not a TXT key.

Expected TXT data:

```text
mac=<plug_mac>
name=<hostname>
model=<build_model>
proto=1
```

If `_http._tcp` appears but `_grinderplug._tcp` does not, check the grinder advertisement flags and counters above, then check multicast delivery from that client. The HTTP advertisement alone does not establish that grinder discovery works.

If the scale shows `plug wait`, the selected plug cannot be reached. Check that the plug is powered, on the same WLAN, listening on port `31980`, and still using the saved hostname or cached IP. If the IP changed and hostname lookup does not recover it, run `Select Plug` again.

If the scale shows `busy`, another scale or client is already connected. Disconnect that client or restart the plug.

If the scale shows `wrong mac`, the TCP server answered with a MAC different from the selected plug MAC. The cached IP probably points to another device. Run `Select Plug` again.

If the scale shows `grinder error`, it entered fail-safe mode. Common causes are lost plug connection while grinding, malformed TCP response, wrong plug MAC, plug `ERR`, `ON` timeout, or `OFF` timeout. The plug should turn `Power1 OFF` when the active TCP connection drops.

If weighing must stay responsive while the plug is offline, do not run full discovery in the background. Runtime lookup should use only the saved IP and saved hostname with short timeouts. Full mDNS discovery belongs in manual `Select Plug`.

If the scale does not rearm, remove the filled cup, return the empty cup, and wait until weight is stable inside zero range for your configured zero hold time.

USB serial grinder logs use these prefixes:

```text
[grinder] connect
[grinder] tx HELLO
[grinder] rx OK
[grinder] cutoff
[grinder] safety learn
[grinder] error
```

## Build

For TCP control, download your plug's image from the [v1.1.0 TCP release](https://github.com/decentespresso/tasmota-auto-doser/releases/tag/v1.1.0). Use `tasmota32-nous-a6t-grinder.bin` for NOUS A6T and `tasmota32-grinder.bin` for validated generic classic ESP32 single-relay plugs.

For the Athom Tasmota ESP32-C3 Plug V3 (EU, UK and US variants), use `tasmota32c3-athom-v3-grinder.bin`. Back up its Tasmota configuration before the Web UI upload. This build uses the plug's saved GPIO template and calibration, not an embedded Athom template. After a factory reset, restore the correct template and calibration before use; the grinder service will not start without a supported relay layout.

```powershell
$env:PLATFORMIO_CORE_DIR = Join-Path $PWD '.pio-core-isolated'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
pio run -e tasmota32-nous-a6t-grinder
pio run -e tasmota32-grinder
pio run -e tasmota32c3-athom-v3-grinder
```

Use the generated OTA `.bin` from `build_output/firmware` for web upload. Factory images are not published in normal releases; maintainers can build them from source for serial recovery.

## Smoke Tests

With no grinder connected:

```powershell
python tools/grinder_mdns_probe.py --expected-mac 1C:69:20:0B:54:20 --expected-model NOUS_A6T --target-ip 192.168.178.30
powershell -ExecutionPolicy Bypass -File tools/grinder_plug_smoke_test.ps1 -Ip 192.168.178.30 -ExpectedMac 1C:69:20:0B:54:20
```

Expected coverage:

- relay starts and stays off
- HTTP `Power1 ON` does not keep the relay on
- bad `HELLO` is rejected safe
- first TCP client wins and second receives `BUSY`
- `ON`, `OFF`, `!`, `STATE`, duplicate `OFF`, and `BYE` return expected responses
- dropped client and missed heartbeat force `Power1 OFF`
- 100 sequential `HELLO`, `PING`, and `BYE` sessions recover cleanly
- silent pre-HELLO and missed-heartbeat clients release the active slot
- repeated second clients receive `BUSY` without exhausting closing slots
- `GrinderRestart` recreates the service while keeping the relay off
- `GrinderStatus` exposes the required schema and counters

Run the automated smoke test with the grinder disconnected. Use [empty-grinder commissioning](#empty-grinder-commissioning) for the brief motor checks. Repeat the mDNS probe after `GrinderRestart` and after each controlled Wi-Fi or AP transition.

### Athom V3 Hardware Validation

Keep the grinder disconnected for steps 1 to 4. Use the empty grinder for the brief motor checks in step 5. Build availability does not establish hardware-tested status.

1. Before upgrading, back up the Tasmota configuration and record the Wi-Fi settings, active template, and energy calibration. Confirm one normal `Relay 1` on GPIO5, the button on GPIO3, inverted link LED on GPIO6, and `CSE7766 Rx` for the HLW8032 meter on GPIO20 against Athom's published template.
2. Upload the dedicated Athom OTA `.bin` through the Tasmota Web UI without resetting settings. Confirm the image label `athom-v3-grinder` (`athom-eu-v3-grinder` on `v1.1.0`), retained Wi-Fi/template/calibration, and `Power1 OFF` after boot and a power cycle.
3. Check the button and link LED; button or Web/HTTP `Power1 ON` attempts must not energize the relay. Confirm voltage, current, power, and energy readings remain available.
4. Run the mDNS probe with `--expected-model ATHOM_EU_V3`, the Athom plug's MAC, and its IP address. Run the existing smoke test against that IP and MAC to exercise TCP commands, second-client `BUSY`, disconnect, heartbeat timeout, and service recovery.
5. Complete [empty-grinder commissioning](#empty-grinder-commissioning), including the connection-loss and restart checks. Confirm current, power, and energy readings respond during the brief motor run, and discovery and TCP recover after reconnection. Record the hardware and firmware versions and results before marking this target hardware-tested.

## Soak Test

Run the logger for 8 to 12 hours with the grinder disconnected:

```powershell
powershell -ExecutionPolicy Bypass -File tools/grinder_soak_test.ps1 -Ip 192.168.178.30 -ExpectedMac 1C:69:20:0B:54:20 -DurationHours 12 -Output grinder-soak.csv
```

The logger performs repeated TCP sessions, runs periodic mDNS discovery, and records IP, BSSID, RSSI, network and server generations, restart and mDNS failure counters, TCP/HTTP/discovery probe latency, maximum loop/mDNS operation delays, relay state, free heap, and minimum free heap. During the run, perform at least one controlled AP disconnect, reboot, or roam. Acceptance requires continuous `Power1 OFF` outside authenticated `ON`, TCP recovery within five seconds after usable Wi-Fi returns, mDNS recovery within the five-second retry window, no permanent `BUSY`, and no declining free-heap trend.
