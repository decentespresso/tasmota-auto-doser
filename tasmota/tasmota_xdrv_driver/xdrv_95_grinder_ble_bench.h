#pragma once

// Bench builds only. Request is read by the BLE callback under GrinderBleMux.
// Samples stay on the main loop, with no logging or allocation on the OFF path.
struct GrinderBleBench {
  struct Sample {
    uint32_t elapsedUs;
    uint16_t interval;
    uint8_t id;
  };
  static constexpr uint8_t capacity = 32;
  Sample samples[capacity]{};
  uint32_t total = 0;
  uint16_t request = GrinderBlePreferredInterval;
  uint32_t changedAt = 0;
  bool pending = false;
  bool paused = false;
  bool hadOwner = false;
  const char *run = "normal";
  uint16_t lastInterval = 0;

  void record(const GrinderBlePacket &packet, uint32_t nowUs) {
    if (total < capacity) {
      samples[total] = {nowUs - packet.receivedUs, packet.interval, packet.data[0]};
    }
    total++;
  }
};

static GrinderBleBench GrinderBench;

// Let HTTP finish first. Never stop/start the station under an active owner.
static void GrinderBenchPollWifi() {
  auto &b = GrinderBench;
  if (!b.pending && !b.paused) { return; }
  const uint32_t elapsed = millis() - b.changedAt;
  if (b.pending && elapsed < 1500) { return; }
  portENTER_CRITICAL(&GrinderBleMux);
  const bool connected = GrinderBleInput.owner.connected();
  const bool busy = connected || GrinderBleInput.contender.connected() || GrinderTcpRelayStateOn();
  b.hadOwner |= connected;
  const bool change = !busy && (b.pending || b.hadOwner || elapsed >= 90000);
  const bool enabled = GrinderBleInput.enabled;
  if (change) { GrinderBleInput.enabled = false; }
  portEXIT_CRITICAL(&GrinderBleMux);
  if (!change) {
    if (b.pending) { b.pending = false; b.run = "cancelled"; }
    return;
  }
  if (b.pending) {
    b.pending = false;
    b.paused = esp_wifi_stop() == ESP_OK;
    b.run = b.paused ? "stopped" : "failed";
    b.changedAt = millis();
  } else {
    if (esp_wifi_start() == ESP_OK) {
      esp_wifi_connect();
      b.paused = false;
      if (!b.hadOwner) { b.run = "expired"; }
    } else {
      b.hadOwner = false;
      b.changedAt = millis() - 85000;
      b.run = "restart_failed";
    }
  }
  portENTER_CRITICAL(&GrinderBleMux);
  GrinderBleInput.enabled = enabled;
  portEXIT_CRITICAL(&GrinderBleMux);
}

static void CmndGrinderPause() {
  if (strcmp(XdrvMailbox.data, "1") || GrinderBench.pending || GrinderBench.paused ||
      GrinderTcpRelayStateOn() || WiFi.status() != WL_CONNECTED) {
    ResponseCmndChar("Not ready");
    return;
  }
  portENTER_CRITICAL(&GrinderBleMux);
  const bool idle = GrinderBleInput.enabled && !GrinderBleInput.owner.connected() &&
                    !GrinderBleInput.contender.connected();
  portEXIT_CRITICAL(&GrinderBleMux);
  if (idle) {
    GrinderBench.pending = true;
    GrinderBench.hadOwner = false;
    GrinderBench.changedAt = millis();
    GrinderBench.total = 0;
    GrinderBench.lastInterval = 0;
    GrinderBench.run = "pending";
  }
  ResponseCmndChar(idle ? "Scheduled" : "Busy");
}

static void CmndGrinderInterval(void) {
  if (XdrvMailbox.data_len) {
    // Exact 1.25 ms units. Zero leaves the central's connection parameters alone.
    const char *data = XdrvMailbox.data;
    if (strcmp(data, "0") && strcmp(data, "6") && strcmp(data, "12") && strcmp(data, "24")) {
      ResponseCmndChar("Expected 0, 6, 12 or 24");
      return;
    }
    const uint16_t requested = atoi(data);
    portENTER_CRITICAL(&GrinderBleMux);
    const bool busy = GrinderBleInput.owner.connected() || GrinderBleInput.contender.connected() ||
                      GrinderTcpRelayStateOn();
    if (!busy) {
      GrinderBench.request = requested;
      GrinderBench.run = "normal";
      GrinderBench.lastInterval = 0;
      GrinderBench.total = 0;
    }
    portEXIT_CRITICAL(&GrinderBleMux);
    if (busy) {
      ResponseCmndChar("Busy");
      return;
    }
  }

  Response_P(PSTR("{\"GrinderInterval\":{\"Request\":%u,\"Last\":%u,\"Total\":%u,\"FastOff\":["),
             GrinderBench.request, GrinderBench.lastInterval, GrinderBench.total);
  for (uint8_t i = 0; i < GrinderBench.capacity && i < GrinderBench.total; i++) {
    const auto &sample = GrinderBench.samples[i];
    ResponseAppend_P(PSTR("%s[%u,%u,%u]"), i ? "," : "", sample.id, sample.interval, sample.elapsedUs);
  }
  ResponseAppend_P(PSTR("],\"WifiRun\":\"%s\"}}"), GrinderBench.run);
}

const char kGrinderBenchCommands[] PROGMEM = "Grinder|Interval|Pause";
void (* const GrinderBenchCommands[])(void) PROGMEM = { &CmndGrinderInterval, &CmndGrinderPause };
