"""Exercise the bench command, real BLE callbacks and queued OFF path without hardware."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

from grinder_ble_timing import summarize
from test_wifi_config_scan import ROOT, function_source


def main():
    directory = ROOT / "tasmota/tasmota_xdrv_driver"
    ble = (directory / "xdrv_95_grinder_ble.h").read_text(encoding="utf-8")
    callbacks = ble[ble.index("class GrinderBleServerCallbacks"):ble.index("static GrinderBleServerCallbacks")]
    source = r"""
#include <cassert>
#include <cstdlib>
#include <string>
#include <vector>
#ifndef TEST_PRODUCTION
#define GRINDER_BLE_BENCH
#endif
#define portENTER_CRITICAL(mux) ((void)0)
#define portEXIT_CRITICAL(mux) ((void)0)
#define PSTR(x) x
#define PROGMEM
#include "xdrv_95_grinder_ble_mailbox.h"
GrinderBleMailbox GrinderBleInput{};
bool relayOn;
bool GrinderTcpRelayStateOn() { return relayOn; }
uint32_t now;
uint32_t millis() { return now; }
struct { uint32_t last_rx; bool greeted, suspended; char plug_mac[18]; } GrinderTcp{};
#ifdef GRINDER_BLE_BENCH
struct { bool restart_flag, ota_state_flag; } TasmotaGlobal{};
struct { size_t data_len; const char *data; } XdrvMailbox;
std::string response;
void ResponseCmndChar(const char *s) { response = s; }
template<typename... Args> void ResponseAppend_P(const char *fmt, Args... args) {
  char text[120];
  snprintf(text, sizeof(text), fmt, args...);
  response += text;
}
template<typename... Args> void Response_P(const char *fmt, Args... args) {
  response.clear();
  ResponseAppend_P(fmt, args...);
}
constexpr int ESP_OK = 0, WL_CONNECTED = 3;
struct { int status() { return WL_CONNECTED; } } WiFi;
bool running = true;
int esp_wifi_stop() { assert(!GrinderBleInput.enabled && !relayOn); running = false; return ESP_OK; }
int esp_wifi_start() { assert(!GrinderBleInput.enabled && !relayOn); running = true; return ESP_OK; }
void esp_wifi_connect() { assert(running); }
#include "xdrv_95_grinder_ble_bench.h"
#endif
struct NimBLEConnInfo {
  uint16_t handle, interval;
  uint16_t getConnHandle() { return handle; }
  uint16_t getConnInterval() { return interval; }
  uint16_t getConnTimeout() { return 256; }
};
struct NimBLEServer {
  unsigned requests = 0;
  void updateConnParams(uint16_t h, uint16_t lo, uint16_t hi, uint16_t latency, uint16_t timeout) {
    assert(h == 1 && lo == hi && latency == 0 && timeout == 256);
#ifdef GRINDER_BLE_BENCH
    assert(lo == GrinderBench.request);
#else
    assert(lo == 6);
#endif
    requests++;
  }
  void disconnect(uint16_t) { assert(false); }
};
using NimBLEAttValue = std::vector<uint8_t>;
struct NimBLECharacteristic {
  NimBLEAttValue getValue() { return {7, '!'}; }
};
struct NimBLEServerCallbacks {
  virtual void onConnect(NimBLEServer *, NimBLEConnInfo &) = 0;
  virtual void onDisconnect(NimBLEServer *, NimBLEConnInfo &, int) = 0;
};
struct NimBLECharacteristicCallbacks {
  virtual void onWrite(NimBLECharacteristic *, NimBLEConnInfo &) = 0;
  virtual void onSubscribe(NimBLECharacteristic *, NimBLEConnInfo &, uint16_t) = 0;
};
uint32_t clockUs;
uint32_t micros() { return clockUs; }
void GrinderBleReject(const GrinderBlePeer &, uint8_t, GrinderTcpReason) { assert(false); }
void GrinderBleCloseOwner(const GrinderBlePeer &, const char *) { assert(false); }
bool GrinderBleOwnsRelayLink() { return true; }
void GrinderTcpRelayOnCommand() { assert(false); }
void GrinderTcpRelayOff() { relayOn = false; clockUs += 5; }
bool GrinderBleNotify(const GrinderBlePeer &, bool, uint8_t, const char *) {
  assert(!relayOn);
  clockUs += 1000;
  return true;
}
""" + callbacks + function_source(ble, "static void GrinderBleProcessCommand(") + r"""
#ifdef TEST_PRODUCTION
int main() {
  GrinderBleInput.enabled = true;
  GrinderBleServerCallbacks serverCb;
  NimBLEServerCallbacks &links = serverCb;
  NimBLEServer server;
  NimBLEConnInfo owner{1, 40}, other{2, 40};
  links.onConnect(&server, owner);
  links.onConnect(&server, other);
  assert(server.requests == 1);
  links.onDisconnect(&server, owner, 0);
  links.onDisconnect(&server, other, 0);
  assert(GrinderBleInput.release());
  owner.interval = 6;
  links.onConnect(&server, owner);
  assert(server.requests == 1);
  relayOn = true;
  GrinderBleProcessCommand(GrinderBleInput.owner, {1, false, GrinderTcpParseLine("!", true)}, {});
  assert(!relayOn);
}
#else
void command(const char *data) {
  XdrvMailbox = {strlen(data), data};
  GrinderBenchCommands[0]();
}
void fastOff(uint16_t interval) {
  GrinderBlePacket packet{};
  packet.length = 2;
  packet.data[0] = 7;
  packet.data[1] = '!';
  packet.interval = interval;
  relayOn = true;
  GrinderBleProcessCommand(GrinderBleInput.owner, {7, false, GrinderTcpParseLine("!", true)}, packet);
  assert(!relayOn);
}
int main(int argc, char **) {
  GrinderBleInput.enabled = true;
  assert(GrinderBench.request == 6);
  XdrvMailbox = {1, "1"};
  if (argc > 1) {
    for (bool *flag : {&GrinderTcp.suspended, &TasmotaGlobal.restart_flag,
                       &TasmotaGlobal.ota_state_flag, &GrinderBleInput.enabled}) {
      CmndGrinderPause();
      assert(GrinderBench.pending);
      *flag = !*flag;
      GrinderBenchPollWifi();
      *flag = !*flag;
      now += 1500;
      GrinderBenchPollWifi();
      assert(running && !GrinderBench.pending && !strcmp(GrinderBench.run, "cancelled"));
    }
    return 0;
  }
  CmndGrinderPause();
  GrinderBenchPollWifi();
  assert(running);
  command("12");
  assert(response == "Busy");
  GrinderBleInput.connect(1, now);
  fastOff(12);
  GrinderBleInput.disconnect(1);
  assert(GrinderBleInput.release());
  assert(GrinderBench.total == 0);
  now += 1500;
  GrinderBenchPollWifi();
  assert(!running && GrinderBleInput.enabled);
  command("12");
  assert(response == "Busy");
  GrinderBleInput.connect(1, now);
  now += 91000;
  GrinderBenchPollWifi();
  assert(!running);
  fastOff(6);
  assert(GrinderBench.total == 1);
  GrinderBleInput.disconnect(1);
  relayOn = true;
  GrinderBenchPollWifi();
  assert(!running);
  relayOn = false;
  assert(GrinderBleInput.release());
  GrinderBenchPollWifi();
  assert(running);
  command("");
  const std::string stopped = response;
  assert(stopped.find("\"WifiRun\":\"stopped\"") != std::string::npos);
  GrinderBleInput.connect(1, now);
  fastOff(12);
  GrinderBleInput.disconnect(1);
  assert(GrinderBleInput.release());
  command("");
  assert(response == stopped);
  XdrvMailbox = {1, "1"};
  CmndGrinderPause();
  now += 1500;
  GrinderBenchPollWifi();
  assert(!running && !GrinderBench.total);
  now += 90000;
  GrinderBenchPollWifi();
  assert(running);
  fastOff(6);
  assert(GrinderBench.total == 0);
  command("6");
  fastOff(6);
  assert(GrinderBench.total == 1);
  XdrvMailbox = {1, "1"};
  CmndGrinderPause();
  GrinderBleInput.connect(1, now);
  now += 1500;
  GrinderBenchPollWifi();
  assert(running && !GrinderBench.pending);
  GrinderBleInput.disconnect(1);
  assert(GrinderBleInput.release());
  fastOff(6);
  assert(GrinderBench.total == 0);
  GrinderBleServerCallbacks serverCb;
  GrinderBleCharacteristicCallbacks writeCb;
  NimBLEServerCallbacks &links = serverCb;
  NimBLECharacteristicCallbacks &writes = writeCb;
  NimBLEConnInfo owner{1, 40}, other{2, 40};
  NimBLECharacteristic characteristic;
  for (const char *setting : {"0", "6", "12", "24"}) {
    command(setting);
    assert(GrinderBench.request == atoi(setting) && !GrinderBench.total);
    NimBLEServer server;
    links.onConnect(&server, owner);
    links.onConnect(&server, other);
    assert(server.requests == (GrinderBench.request ? 1u : 0u));
    command("12");
    assert(response == "Busy");
    writes.onSubscribe(&characteristic, owner, 1);
    relayOn = true;
    clockUs = UINT32_MAX - 9;
    writes.onWrite(&characteristic, owner);
    writes.onWrite(&characteristic, other);
    GrinderBlePacket packet{};
    assert(GrinderBleInput.take(GrinderBleInput.owner.generation, packet));
    GrinderBleLine line{};
    const auto off = GrinderBleRead(line, packet.data, packet.length, true);
    clockUs = 10;
    GrinderBleProcessCommand(GrinderBleInput.owner, off, packet);
    // The central retained 50 ms. Never report the request as a measurement.
    assert(!relayOn && GrinderBench.total == 1);
    links.onDisconnect(&server, owner, 0);
    links.onDisconnect(&server, other, 0);
    assert(GrinderBleInput.release());
    command("");
    puts(response.c_str());
    assert(response.find("\"Last\":40,\"Total\":1,\"FastOff\":[[7,40,25]]") != std::string::npos);
    for (unsigned i = 0; i < 40; ++i) GrinderBench.record(packet, i);
    assert(GrinderBench.total == 41 && GrinderBench.samples[0].elapsedUs == 25);
    command("");
    puts(response.c_str());
  }
  command("6ms");
  assert(GrinderBench.request == 24);
  relayOn = true;
  command("0");
  assert(response == "Busy" && GrinderBench.request == 24);
}
#endif
"""
    with tempfile.TemporaryDirectory() as temp:
        binary = Path(temp) / "bench.exe"
        compile_args = [os.environ.get("CXX", "g++"), "-std=c++17", "-Wall", "-Wextra", "-Werror",
                        "-I", str(directory), "-x", "c++", "-", "-o", str(binary)]
        subprocess.run(compile_args + ["-DTEST_PRODUCTION"], input=source, text=True, check=True)
        subprocess.run([str(binary)], timeout=5, check=True)
        subprocess.run(compile_args, input=source, text=True, check=True)
        subprocess.run([str(binary), "maintenance"], timeout=5, check=True)
        lines = subprocess.check_output([str(binary)], text=True, timeout=5).splitlines()
    assert len(lines) == 8
    result = summarize(json.loads(lines[0]))
    assert result["observed_ms"] == 50 and result["plug_processing_us"]["median"] == 25
    for line in lines[1:]:
        try:
            summarize(json.loads(line))
        except ValueError:
            continue
        raise AssertionError("overflow or unfulfilled request not detected")
    for units in (6, 12, 24):
        samples = [[i, units, i] for i in range(1, 21)]
        result = summarize({"GrinderInterval": {"Request": units, "Total": 20, "FastOff": samples}})
        assert result["observed_ms"] == units * 1.25
        assert result["plug_processing_us"] == {"median": 10.5, "p95": 19, "max": 20, "stddev": 5.77}


if __name__ == "__main__":
    main()
