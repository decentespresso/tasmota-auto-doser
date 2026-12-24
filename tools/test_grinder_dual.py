"""Run the production transport loops together with simulated sockets, GAP and GPIO."""
import os
from pathlib import Path
import subprocess
import tempfile

from test_wifi_config_scan import ROOT, function_source


def main():
    directory = ROOT / "tasmota/tasmota_xdrv_driver"

    def read(name):
        return (directory / f"xdrv_95_grinder_{name}").read_text(encoding="utf-8")

    tcp = read("tcp.ino")
    ble = read("ble.h")
    diagnostics = read("tcp_diagnostics.h")
    recovery = read("tcp_recovery.h")
    wifi = (ROOT / "tasmota/tasmota_support/support_wifi.ino").read_text(encoding="utf-8")
    harness = Path(__file__).with_name("grinder_dual_test.cpp.in").read_text(encoding="utf-8")
    sections = [
        tcp[tcp.index("#ifndef GRINDER_TCP_PORT"):tcp.index('#include "tasmota_xdrv_driver/xdrv_95_grinder_tcp_diagnostics.h"')],
        diagnostics[:diagnostics.index("void GrinderTcpFormatBssid(")],
        function_source(wifi, "bool WifiGrinderLinkChanged("),
        tcp[tcp.index("bool GrinderTcpRelayStateOn("):tcp.index("bool GrinderTcpRelayHardwareSupported(")],
        tcp[tcp.index("void GrinderTcpRelayOff("):tcp.index('#include "tasmota_xdrv_driver/xdrv_95_grinder_tcp_recovery.h"')],
        function_source(recovery, "bool GrinderTcpNetworkUsable("),
        function_source(recovery, "void GrinderTcpMarkNetworkDown("),
        recovery[recovery.index("void GrinderTcpCheckNetwork("):],
        ble[ble.index("static constexpr uint32_t GrinderBleHelloTimeout"):ble.index("class GrinderBleServerCallbacks")],
        ble[ble.index("bool GrinderBleControlActive("):ble.index("static bool GrinderBleCreateService(")],
        ble[ble.index("static void GrinderBleStop("):],
        tcp[tcp.index("void GrinderTcpStart(void) {"):tcp.index("void GrinderTcpPreInit(")],
        function_source(tcp, "bool GrinderTcpSetDevicePowerGuard("),
        function_source(tcp, "bool Xdrv95("),
    ]
    source = harness.replace("__DRIVER__", "\n".join(sections))
    with tempfile.TemporaryDirectory() as temp:
        binary = Path(temp) / "dual.exe"
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++17", "-Wall", "-Wextra", "-Werror",
                        "-I", str(ROOT / "tasmota"), "-I", str(directory), "-x", "c++", "-", "-o", str(binary)],
                       input=source, text=True, check=True)
        subprocess.run([str(binary)], timeout=5, check=True)


if __name__ == "__main__":
    main()
