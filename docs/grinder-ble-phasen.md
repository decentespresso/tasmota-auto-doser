# Grind by Weight: BLE und optionales WLAN

Referenz: Tasmota Auto Doser v2.0.0 (`79cbc2d9d`), HDS v3.1.18.
Zuerst BLE untersuchen. TCP als Alternative am Plug ist ein späterer Schritt,
kein automatischer Wechsel während einer Dosis.

## 1. BLE messen und optimieren

- 7,5 ms als Standardkandidat anfordern, auch im normalen BLE-Build.
  Die Zentrale entscheidet; bei Ablehnung mit dem Ist-Intervall weiterarbeiten.
  15 und 30 ms nur bei Stabilitätsproblemen untersuchen.
  Pro Versuch Soll und tatsächlich ausgehandeltes Intervall festhalten.
- Athom V3 und NOUS A6T getrennt prüfen. Jeweils Decaid verbunden/getrennt
  und Plug-WLAN verbunden/aus vergleichen. Ein fehlender AP ist nicht WLAN aus.
- Abschaltzeit bis zum physischen Ausgang, HDS-Bestätigungszeit und lokale
  Plug-Verarbeitung getrennt messen. Median, p95, Maximum, Streuung,
  fehlende Antworten und Verbindungsabbrüche festhalten.
- Heartbeat, Linkverlust und Wiederverbindung prüfen. Nur bei reproduzierbarer
  Verbesserung ohne Stabilitaetsverlust den Standard ändern.

### Ausgangslage und Ablauf des Vergleichs

Die [HDS 3.1.18](https://github.com/decentespresso/openscale/blob/v3.1.18/include/grinder_ble_transport.h#L271)
übergibt beim Verbindungsaufbau keine eigenen Parameter. Der
[NimBLE-Standard](https://github.com/espressif/esp-nimble/blob/685675c0128deafdd201c9eb82e61d227364646c/nimble/host/include/host/ble_gap.h#L112)
des zugehörigen ESP-IDF 5.5.5 beginnt mit 30 bis 50 ms. Das tatsächlich
gewählte Intervall kann abweichen. Bei gleichverteiltem Sendezeitpunkt
ohne verpasstes Funkfenster beträgt die mittlere Wartezeit bis zum nächsten
Fenster ein halbes Intervall. Das ist keine Messung der Abschaltlatenz.

| Tasmota-Konsole (nur Messbuild) | Anforderung | Rechnerische mittlere Wartezeit |
| --- | --- | --- |
| `GrinderInterval 0` | keine, Referenz | 15 bis 25 ms bei 30 bis 50 ms |
| `GrinderInterval 6` | 7,5 ms | 3,75 ms |
| `GrinderInterval 12` | 15 ms | 7,5 ms |
| `GrinderInterval 24` | 30 ms | 15 ms |

1. Modell, Firmwarestände, WLAN, Decaid und Grenzwerte festhalten. Zuerst
   ohne Mühle testen. Für physische Zeiten einen geeigneten externen
   Ausgangsmonitor und eine gemeinsame Zeitbasis mit dem HDS-Cutoff verwenden.
   Keine serielle Direktverbindung zu einer netzbetriebenen Steckdose.
2. GBW an der HDS deaktivieren und OFF prüfen. In der Tasmota-Konsole den
   gewünschten Befehl ausführen. Setzen leert die Stichprobe und gilt bis zum
   nächsten Setzen oder Neustart. Keine Änderung der gespeicherten Kalibrierung.
3. HDS wieder verbinden. Nur für die steuernde Waage fordert der Plug
   das gewählte Intervall an, nicht für einen zweiten Client. Nach dem ersten
   manuellen Tare weitere Zyklen durch Entfernen und Zurückstellen des Gefäßes.
   Pro Block 30 Abschaltungen anstreben. Fehler und fehlende Abschaltungen
   separat erfassen. WLAN nur bei verifiziertem Rückweg abschalten.
4. GBW trennen und vor Neustart mit `GrinderInterval` **ohne Argument**
   auslesen. `Last` ist das Intervall beim letzten gültigen Befehl;
   `FastOff` enthält für die ersten 32 `!` jeweils
   `[Request-ID, Ist-Intervall in 1,25-ms-Einheiten, lokale Zeit in µs]`.
   `Total` zählt alle verarbeiteten `!`, auch wenn das Relais schon aus war.
   Bei Abweichung von der geplanten Zahl den Lauf prüfen.
5. Die JSON-Antwort ohne Konsolenpräfix mit
   `python tools/grinder_ble_timing.py messung.json` auswerten. Das Skript
   verwirft übervolle, gemischte oder nicht wie angefordert ausgehandelte
   Messreihen. Es berechnet Median, p95, Maximum und Standardabweichung
   **nur** vom BLE-Schreibcallback bis zur Rückkehr aus dem OFF-Aufruf.
   Weder Funkweg noch mechanische Relaiszeit oder HDS-Quittung sind darin enthalten.
6. Zusätzlich AP-Ausfall, fehlende Heartbeats, expliziten Disconnect und
   HDS-Stromverlust getrennt prüfen. OFF am Ausgang beobachten, kein
   automatischer Neustart. Für die Auswahl die physischen Zeiten und
   Fehlversuche je Profil vergleichen, nicht nur die lokale Bearbeitungszeit.

### Messbuild und Prüfstand

Basis: separater Branch `odev/grinder-ble-phase1` ab v2.0.0. Die Option
`GRINDER_BLE_BENCH` gehört nur in lokale Messbuilds. In einer lokalen Kopie
von `platformio_override_sample.ini` als `platformio_override.ini` ergänzen:

```ini
[env:bench-athom-v3]
extends = env:tasmota32c3-athom-v3-grinder
build_flags = ${env:tasmota32c3-athom-v3-grinder.build_flags} -DGRINDER_BLE_BENCH

[env:bench-nous-a6t]
extends = env:tasmota32-nous-a6t-grinder
build_flags = ${env:tasmota32-nous-a6t-grinder.build_flags} -DGRINDER_BLE_BENCH
```

Mit dem passenden isolierten PlatformIO-Core:
`pio run -e bench-athom-v3 -e bench-nous-a6t`. Hostprüfungen:
`tools/test_grinder_ble_bench.py`, die BLE-Tests für Setup, Watchdog,
Web-Polling und WLAN sowie `tools/grinder_ble_protocol_test.cpp`.

**Stand:** Sechs Hostprüfungen mit simulierten Eingaben bestanden. Beide
Messbuilds kompiliert, Chip-ID, Messbefehl und ESP-Image-Prüfsumme geprüft.
Die lokalen OTA-Dateien liegen im BLE-Worktree:

| Modell | Datei unter `build_output/firmware/` | SHA-256 |
| --- | --- | --- |
| Athom V3 (ESP32-C3) | `bench-athom-v3.bin` | `43917148fdfa95b36e8199d2d01453716865dc67b8806fdd1d5499df37aa769f` |
| NOUS A6T (ESP32) | `bench-nous-a6t.bin` | `68f8e8b6d134bdbb2b4419fe45c8914de9168ef4fee866bae2eaf0d9134026d8` |

**Prüfstand 12.12.2026:** Athom V3 ohne Last mit dem Messbuild geflasht.
Nach Neustart: Relaisstatus OFF, Template und drei Kalibrierwerte unverändert,
`GrinderInterval` meldet `Request=0`, `Last=0`, `Total=0` (noch keine Messung).
Der Windows-Bluetooth-Adapter empfängt die passende Service-UUID und Plug-MAC.
Die HDS hat im aktiven Slot bereits FW 3.1.18 (lokaler Build) mit allen drei
GBW-BLE-UUIDs. Flash gesichert, HDS nicht überschrieben. NOUS nicht geflasht.

**Erster Probelauf, Athom V3 ohne Last:** Standardprofil, ein Fast-OFF.
`{"GrinderInterval":{"Request":0,"Last":40,"Total":1,"FastOff":[[125,40,6186]]}}`
Das sind 50 ms ausgehandeltes Intervall und 6,186 ms lokale Verarbeitung.
Abschalten beim Erhöhen des Gewichts beobachtet, nach Deaktivieren des
GBW-Modus POWER OFF bestätigt. Keine zeitlich vermessene Ausgangsflanke.
Die Stichprobe reicht nicht für eine Aussage über Jitter oder Gesamtzeit.

**Zweiter Probelauf, Athom V3, 7,5 ms angefordert:**
`{"GrinderInterval":{"Request":6,"Last":6,"Total":2,"FastOff":[[37,6,4236],[53,6,4221]]}}`
Bei beiden Fast-OFF-Befehlen waren 7,5 ms aktiv. Lokale Verarbeitung
4,236 und 4,221 ms. POWER OFF nach Disconnect. Zwei Befehle belegen
nicht zwei Mahlzyklen. Keine Messung der gesamten Abschaltzeit.

**Dritter Probelauf, Athom V3, Decaid vorab verbunden:**
`{"GrinderInterval":{"Request":6,"Last":6,"Total":4,"FastOff":[[92,6,4259],[125,6,4578],[148,6,4341],[163,6,4653]]}}`
Alle vier Fast-OFF-Befehle bei 7,5 ms. Lokale Verarbeitung 4,259 bis
4,653 ms, Median 4,4595 ms. Danach POWER OFF. Decaid Bench hat vorab
Gewichtsdaten per BLE empfangen, lief bei der Nachprüfung aber nicht mehr.
Keine synchronen Zeitstempel im Plug-Datensatz, daher kein Nachweis eines
durchgängigen Decaid-Streams während der Abschaltungen.

**Vierter Probelauf, Athom V3, Decaid Bench neu verbunden:** Drei neue
Fast-OFFs aus dem kumulativen Puffer (Einträge 5 bis 7):
`[[53,6,4618],[136,6,4377],[157,6,4774]]`. Je 7,5 ms, Median lokal
4,618 ms, danach POWER OFF. Eine HDS-Quittung mit 49 ms im USB-Log.
Um 17:08:59 meldet Decaid 5 s ohne BLE-Daten. Um 17:09:14 leitet die
App die Trennung ein. App läuft weiter. Verdacht: Menü pausiert Gewichts-
meldungen. Gegenprobe: bei bereits deaktiviertem GBW nur das Menü öffnen,
30 s warten, keine Einstellung ändern und BLE-Stream beobachten.

### WLAN-Vergleich bei 7,5 ms

Nur im Messbuild: Mit GBW aus und Relais OFF vor jedem Block
`GrinderInterval 6` setzen. A: WLAN bleibt verbunden. B: zusätzlich
`GrinderPause 1` senden. Nach 1,5 s stoppt der Plug den WLAN-Treiber,
sofern er noch frei ist. Erst danach BLE verbinden. Nach Trennung und OFF
oder ohne Client nach 90 s startet WLAN wieder. Keine Änderung der
gespeicherten Netzwerkeinstellungen. Bei Bedarf ohne Last neu starten.
`GrinderInterval` vor dem nächsten Block auslesen: `WifiRun=stopped`
bezeichnet den erfolgreichen Treiberstopp, keine Messung der Funkleistung.
Die Messung beginnt erst beim erfolgreichen Stopp. Beim WLAN-Neustart bleibt
der Messblock eingefroren, auch nach erneutem BLE-Verbindungsaufbau. Mit
`GrinderInterval 6` oder `GrinderPause 1` einen neuen Block starten. Wartung,
OTA und Neustart verwerfen einen noch ausstehenden WLAN-Stopp.

**Athom V3, 12.12.2026, Messbuild 18:14:15, Windows USB-BLE statt HDS.**
ABBA ohne Last, je Block fünf PINGs im Abstand von 650 ms, dann 24 Fast-OFF
bei bereits ausgeschaltetem Relais und 6 mit vorherigem ON. Alle 120 Antworten
bei 7,5 ms, keine fehlende Quittung. Vorlauf ausgeschlossen (erste Probe
noch 15 ms). Zeiten in ms, jeweils Median / p95 / Maximum / Standardabweichung.

| Zustand | n | PC bis vollständige OFF-Antwort | Plug lokal |
| --- | ---: | --- | --- |
| A verbunden, ON zu OFF | 12 | 34,22 / 87,11 / 87,11 / 22,84 | 4,96 / 48,61 / 48,61 / 15,28 |
| B gestoppt, ON zu OFF | 12 | 17,19 / 89,34 / 89,34 / 20,39 | 4,86 / 66,87 / 66,87 / 17,07 |
| A verbunden, bereits OFF | 48 | 16,99 / 48,05 / 52,80 / 11,72 | 0,55 / 2,19 / 4,06 / 0,68 |
| B gestoppt, bereits OFF | 48 | 16,45 / 24,29 / 25,84 / 3,60 | 0,79 / 3,24 / 3,70 / 0,86 |

Beim Schalten niedrigerer ACK-Median ohne WLAN, aber kein besserer
Maximalwert. Bei n=12 ist p95 nach Nearest Rank das Maximum. Lokale
Ausreißer auch ohne WLAN. Keine Aussage über die physische Ausgangsflanke.
WLAN im normalen Build unverändert lassen. Nächster Schritt: Wartezeit
bis zur Befehlsverarbeitung und Dauer des OFF-Aufrufs getrennt erfassen.

Ausstehend: Funkstabilität, physisches Abschalten und Gerätevergleich mit
und ohne Decaid. Noch keine Serienfreigabe.

## 2. Betriebszustände und Weboberfläche

Kein neues `ARM` oder `DISARM`. Nach einer neuen Verbindung schaltet der
erste manuelle Tare die HDS scharf. Nach Entnahme und Rückkehr des leeren,
stabilen Gefäßes tariert die HDS automatisch und startet die nächste Dosis.
Die Waage entscheidet. Der Plug kennt den lokalen Tare-Zustand nicht.

| Zustand am Plug | WebUI | Wartung | Relais |
| --- | --- | --- | --- |
| Frei | erreichbar | exklusiv möglich | OFF |
| Verbunden, wartet auf Tare oder Gefäß | erreichbar | exklusiv möglich | OFF |
| ON angenommen, Mahlen, Abschalten | pausiert | gesperrt | nur mit gültiger Session |
| OFF abgeschlossen | erreichbar | exklusiv möglich | OFF |
| Wartungsmodus | erreichbar | exklusiv | OFF |

Ohne neues Signal beginnt die Sperre am Plug vor dem Schalten bei akzeptiertem
`ON`, nicht schon beim lokalen Tare. Webanfragen im Leerlauf dürfen weder
Endlosschleifen noch blockierende Wartezeiten in den Mahlpfad tragen.
Bei Abbruch oder unbestätigtem OFF nicht einfach in den Leerlauf wechseln.
v2.0.0 sperrt bisher die WebUI für die gesamte BLE-Verbindung.

## 3. Hintergrundarbeit begrenzen

- Abschalten und Watchdog haben Vorrang. Beim Mahlen Webzugriffe, Scans,
  NTP und nicht notwendige Schreibvorgänge verschieben. Bei BLE auch
  WLAN-Reconnects verschieben, bei TCP die Verbindung weiter bedienen.
- Erst messen, dann ggf. Funkkoexistenz anpassen. Taskpriorität allein
  reserviert keine Funkzeit. Keine pauschale Absenkung des WLAN-Treibers.

## 4. BLE und TCP am Plug

- Im Leerlauf beide anbieten. Die erste Verbindung reserviert die Session
  mit begrenzter HELLO-Frist. Die andere Schnittstelle darf nicht steuern.
- Bei TCP-Besitz BLE-Funkaktivität stoppen, bei BLE-Besitz den TCP-Grinder-
  Dienst sperren. WebUI davon getrennt behandeln.
- OFF beendet nur die Dosis. Bei Disconnect zuerst OFF und alte Befehle
  verwerfen, dann beide Schnittstellen freigeben. Kein automatischer Wechsel
  oder Neustart einer unterbrochenen Dosis. HDS bleibt zunächst BLE-only.

## 5. Wartung und Sicherheit

- Wartung und ON gegenseitig ausschließen. Gewinnt die Wartung im Leerlauf,
  zuerst Session sperren, OFF sicherstellen und Verbindung trennen. Bis zum
  Ende keine automatische Übernahme durch die HDS. Gewinnt ON, Wartung
  ablehnen, nicht für später puffern. Auch bereits laufende Requests testen.
- Bei Linkverlust OFF, bei ausbleibenden gültigen Befehlen unverändert
  2-s-Watchdog. Ein später Heartbeat darf keine Session wiederbeleben.
  Die erste Verbindung ist kein Authentifizierungsnachweis.

## 6. Hardwarefreigabe

Beide Plug-Modelle mit realer HDS prüfen: gleichzeitige Verbindungsversuche,
Tare und automatische Folgezyklen, WebUI/Update direkt vor ON, Abbruch,
Funkverlust, AP-Wechsel und Wartungsende. Zuerst ohne Mühle mit geeignetem
externem Ausgangsmonitor. Grenzen vorab festlegen, Überschreitungen und
Fehlversuche protokollieren. Erst danach Tests mit leerer Mühle.
