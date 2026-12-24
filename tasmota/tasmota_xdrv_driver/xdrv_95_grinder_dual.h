#pragma once

// GAP callbacks and TCP accept share one reservation. Never call the network,
// BLE stack or power driver while holding the mailbox lock.
static GrinderTransport GrinderCurrentTransport() {
  portENTER_CRITICAL(&GrinderBleMux);
  const auto transport = GrinderBleInput.transport;
  portEXIT_CRITICAL(&GrinderBleMux);
  return transport;
}

static bool GrinderTcpLinkReady() {
  // The legacy protocol has no authentication. Never serve a setup hotspot.
  return WiFi.getMode() == WIFI_STA && GrinderTcpNetworkUsable() && !WifiGrinderLinkChanged();
}

static bool GrinderOwnsRelayLink() {
  if (GrinderCurrentTransport() == GrinderTransport::Tcp) {
    return GrinderTcpLinkReady();
  }
  return GrinderBleOwnsRelayLink();
}

static bool GrinderTryClaimTcp() {
  if (!GrinderTcpLinkReady()) { return false; }
  portENTER_CRITICAL(&GrinderBleMux);
  const bool claimed = GrinderBleInput.transport == GrinderTransport::Idle;
  if (claimed) { GrinderBleInput.transport = GrinderTransport::Tcp; }
  portEXIT_CRITICAL(&GrinderBleMux);
  return claimed && (!GrinderBle.advertising || GrinderBle.advertising->stop());
}

static void GrinderReleaseTransport() {
  if (GrinderTcp.client_open || GrinderTcpRelayStateOn()) { return; }
  portENTER_CRITICAL(&GrinderBleMux);
  const bool released = GrinderBleInput.release();
  portEXIT_CRITICAL(&GrinderBleMux);
  if (released) { GrinderTcpDiag.identity_check_at = millis(); }
}

static void GrinderPollTcp() {
  if (GrinderTcpLinkReady()) {
    GrinderTcpLoop();
  } else if (GrinderTcp.server_started) {
    GrinderTcpNetworkDown();
  }
  if (GrinderCurrentTransport() == GrinderTransport::Tcp && !GrinderTcp.client_open) {
    // Drop the listen backlog too: a socket queued during a dose must never
    // become the next owner just because the previous client disappeared.
    if (GrinderTcp.server_started) { GrinderTcpStop("tcp_released"); }
    GrinderReleaseTransport();
  }
}

static void GrinderDualLoop() {
#ifdef GRINDER_BLE_BENCH
  GrinderBenchPollWifi();
#endif
  if (GrinderTcp.suspended || TasmotaGlobal.restart_flag || TasmotaGlobal.ota_state_flag ||
      !GrinderTcpRelayHardwareSupported()) {
    if (GrinderBle.active || GrinderTcp.server_started || GrinderTcpRelayStateOn()) {
      GrinderStopAll("maintenance_or_layout");
    }
    return;
  }
  const auto transport = GrinderCurrentTransport();
  if (transport == GrinderTransport::Tcp) {
    GrinderPollTcp();
    return;
  }
  if (transport == GrinderTransport::Idle) { GrinderTcpEnforceRelayOwnership(); }
  if (!GrinderBle.active && GrinderBleConfigure()) {
    portENTER_CRITICAL(&GrinderBleMux);
    GrinderBleInput.enabled = true;
    portEXIT_CRITICAL(&GrinderBleMux);
    GrinderBle.active = true;
  }
  if (GrinderCurrentTransport() == GrinderTransport::Ble) {
    if (GrinderTcp.server_started) { GrinderTcpStop("ble_claimed"); }
    GrinderBlePoll();
    GrinderReleaseTransport();
  } else {
#ifndef GRINDER_BLE_BENCH
    GrinderPollTcp();
#endif
  }
  if (!GrinderBle.active || GrinderCurrentTransport() == GrinderTransport::Tcp) { return; }
  portENTER_CRITICAL(&GrinderBleMux);
  const bool space = !GrinderBleInput.contender.connected();
  portEXIT_CRITICAL(&GrinderBleMux);
  const uint32_t now = millis();
  if (space && !GrinderBle.advertising->isAdvertising() &&
      now - GrinderBle.advertisingAttemptAt >= GrinderBleAdvertisingRetry) {
    GrinderBle.advertisingAttemptAt = now;
    GrinderBle.advertising->start();
  }
}
