# ALDLai

Source repository for a 1992 GMC G2500 5.7L TBI ALDL reader.
Current version: **2026.11.28.2053**. Active hardware scope: **FT232R direct USB through FTDI D2XX**. The existing COM reader is retained without further development.

## Releases

Download the source ZIP and checksum from [GitHub Releases](https://github.com/kj4dxk/ALDLai/releases/latest).
Versions follow APRSIS64 / APRSERJ64: **YYYY.MM.DD.HHmm**, Eastern time.
See [versioning](docs/Versioning.md) and [release notes](CHANGELOG.md).
Releases contain Python source, not a compiled executable. Install Python 3.10+
and the FTDI D2XX driver, then run `python -m pip install ".[mqtt]"` followed
by `pythonw van_display.py`. Set your cable serial and MQTT settings in your own
Documents/ALDLai/config.toml using the examples in `config/`.

```powershell
python -m unittest discover -s tests -v
python -m g2500_aldl ftdi-devices
python -m g2500_aldl ftdi-capture --serial FTVMY5QN --seconds 60 --uart drive.uart --jsonl drive.jsonl
```

Windows, Python 3.10+, and the installed FTDI D2XX driver are required for direct USB. No COM-port name or pySerial is required for the FT232R path.

See [README.txt](README.txt) for detailed operation and [the tab legend](docs/WinALDL-Legend.txt) for sample names and acronyms. Extraction evidence is in `research/`.

## Source and test data

Raw van recordings, installers, DLLs, distributions and Ghidra databases remain local/on Synology and are ignored by Git. Synthetic and derived machine-code test fixtures are included. Five tests requiring private recordings explicitly skip in a clean clone; copy the local files into `captures/` to run all 29 tests.

Earlier versions remain in the existing Synology archives. Git history begins with the current 0.3.0 source snapshot; earlier commit history has not been fabricated. Future source changes will be committed here.

This repository is public. No new redistribution license is asserted for WinALDL-derived material; existing provenance and attribution remain in the source.

## Display-only van dashboard

Run `pythonw van_display.py` from the repository folder. It automatically connects to FT232R FTVMY5QN through D2XX at 4800 baud, opens on the right half of the primary screen at full usable height, and shows 16 decoded sensor values, 24 individual status flags and diagnostic-code status. Newest readings appear at the left of the history columns. There are no tabs, settings or input fields. Closing the window releases the USB handle. Logging starts automatically; no ECM commands are transmitted.

The display shows only decoded data: 16 sensor rows, all 24 individual operating flags, and set trouble codes. Full-name labels use a font 25% smaller than the numeric font. Units appear only in the newest reading column.

Status flags are displayed as filled green circles for 1 and red rings with black centers for 0, across all history columns. Labels use spaces instead of underscores.


## Default WinALDL-compatible logging

The dashboard automatically logs into the Windows personal Documents folder under `WinALDL`, using `YYYYMMDD_HHMMSS_LOG.txt` and the original tab-separated RAW/SENSOR/flag/error schema (US units). Filename collisions advance the filename timestamp to the next unused second; existing files are never overwritten. Each complete valid frame is flushed and fsynced. An independent writer thread keeps file errors off the display/USB thread; unconfirmed rows stay queued for retry and partial rows are rolled back. The footer shows the file, save count, queue, and errors.

Closing the window stops USB reception, drains the log queue, closes the file and releases the USB handle. If Documents remains unavailable during shutdown, pending rows are written to `ALDLai-recovery` under the local temporary directory. The queue is bounded at 10,000 pending frames; overflow and unrecoverable storage failures are explicitly reported, not silently treated as saved. Abrupt process termination, total storage failure or a permanently hung OS I/O call cannot guarantee recovery. Raw records remain local and are not committed to GitHub.

The top-right **Clear Faults** button displays the manual ECM memory-power reset procedure. No verified electronic erase command is available for this 160-baud connection; the button does not transmit, hide codes or claim to reset the ECM. Code status continues to reflect received frames. The procedure is based on the adjacent-year G-van factory manual: https://charm.li/GMC/1991/G%201500%201%2F2%20Ton%20Van%20V8-350%205.7L/Repair%20and%20Diagnosis/Powertrain%20Management/Computers%20and%20Control%20Systems/Testing%20and%20Inspection/Reading%20and%20Clearing%20Diagnostic%20Trouble%20Codes/Accessing%20and%20Reading%20Diagnostic%20Trouble%20Codes/


### Home Assistant MQTT

Run `launch_display.pyw` to use the project-local `.venv` Python environment.
Install dependencies there with `.venv\Scripts\python.exe -m pip install -e ".[mqtt]"`.
The separate `g2500_aldl/mqtt.py` module accepts decoded core `Snapshot` objects
through `submit()`. The dashboard feeds the same stream used for display/logging;
it never opens a second FTDI connection. Broker failures do not stop the van display
or logging. The display shows MQTT connection/publish status.

Credentials are read from the plaintext Windows Documents file `ALDLai-mqtt.json`.
It contains host `pdeffenb.homeip.net`, port `1883`, username, password, discovery
prefix, HA birth topic/payload, and optional TLS. The actual credential file stays
outside this repository and must never be committed. `docs/mqtt.example.json`
is a placeholder-only example. No IP fallback or DNS override is used.

Retained discovery: `homeassistant/<sensor|binary_sensor>/aldlai_g2500/<key>/config`.
JSON snapshots: `aldlai/g2500/state` (non-retained, one packet per received sample).
Availability: `aldlai/g2500/availability` (retained, with an offline last will).
The device is ALDLai GMC G2500: 16 sensor readings, 24 status bits, 24 stored DTC
bits, stored fault-code list and count (67 entities including the Close Program button). Unused DTC bits are disabled
by default. Fault descriptions are attributes of the fault-code sensor. Stored
DTCs are not represented as a claim that the fault is currently active.

Discovery is sent on broker connect and HA's `homeassistant/status` online message.
No telemetry is replayed after a long outage: the publisher holds only the latest
sample, marks the van offline after 5 seconds without frames, and each entity also
expires after 10 seconds without a state packet. Closing the display disconnects
MQTT and publishes offline. The only command topic is the application Close Program button; no ECM commands are provided.

The exact 1992 G2500 factory fuse-block diagram identifies 10 A ECM B as battery
feed and 10 A ECM I as ignition feed. Clear Faults help now specifies ECM B, key
OFF, at least 30 seconds. Source:
https://charm.li/GMC/1992/G%202500%203%2F4%20Ton%20Van%20V8-350%205.7L/Repair%20and%20Diagnosis/Locations/Fuse%20and%20Fusible%20Link%20Locations/Fuse%20Block%20Details/


### Closing without screen control

Publish payload `PRESS` to `aldlai/g2500/command/close` with retain=false
(QoS 1), or press the discovered Home Assistant **Close Program** button.
The MQTT callback queues a normal application close on the Tk UI thread,
which stops FTDI, drains/closes logging and disconnects MQTT. Retained close
messages are ignored. The button follows application availability, independent
of whether van data is fresh. Sensors require both application-online and
fresh-stream availability. The app's last will marks the application offline.
An older running version requires one manual restart to load this handler.


### ALDLai TOML configuration (format version 1)

The active application config is now `Documents/ALDLai/config.toml`, with shared
`[transport]` FT232R settings and `[mqtt]` credentials. `active_profile` selects a
relative vehicle profile. Current selection remains `profiles/16146299.toml`
for Paul. The application reads the selected vehicle identity, decoder TPS
calibration, cable serial and baud rate from these TOML files. MQTT now reads
the same TOML; the old `Documents/ALDLai-mqtt.json` is no longer the default.
Its contents remain untouched as a legacy copy. Credentials stay local.

`config/config.example.toml` is a placeholder-only source template. The two
profiles in `config/profiles/` are also installed under Documents/ALDLai/profiles.
`16146299.toml` is Paul's active 1992 G2500 profile (WinALDL decoder 16144288).
`1227747.toml` records Michael's 1991 GMC C1500 2WD 5.7L TBI and reported
transmission 700R4 (confirmed by Paul, matching his van). Michael's ECM is provisional pending label/PROM confirmation;
his profile is inactive, with decoder implementation explicitly disabled.
Selecting it fails clearly rather than silently applying Paul's data layout.
See `docs/Vehicles.txt`. Python 3.11 uses standard-library tomllib; Python 3.10
uses the conditional tomli dependency. Restart the app to apply config edits.

### A179 reference specification

The unchanged [A179.DS](research/A179.DS) reference is copied from [rchipka/Arduino-ALDL-160-baud on GitHub](https://github.com/rchipka/Arduino-ALDL-160-baud/blob/master/datastreams/A179.DS). Retrieval and source details are in [A179-SOURCE.txt](research/A179-SOURCE.txt).


### A179 application-specific decoding

The active van profile selects `data_standard = "a179"`. Published A179 voltage,
rescaled-TPS and interpolated coolant-table conversions now feed the display,
MQTT and new logs. The library's `DecoderConfig()` default remains legacy
WinALDL numeric behavior for compatibility; use
`DecoderConfig(data_standard="a179")` explicitly in other callers. Application
flag labels and reserved DTC meanings follow A179. In particular, MW2 bit6 means
**regular idle when 1, first-time idle when 0**; MCU2IO bit2 is the governor
overspeed light, and bit6 is unused. See [A179-Audit.txt](docs/A179-Audit.txt).

New live logs use application-specific flag/DTC headers in the same 88-column
TSV structure and have a `.meta.toml` sidecar recording the decoding standard
and TPS endpoints. Keep the sidecar with its log. The parser reads it
automatically; old logs without a sidecar retain legacy interpretation.
