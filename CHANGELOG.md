# Release notes

## 2026.11.28.2053

First public source release with APRSIS64 / APRSERJ64 date-based versioning.

- A179 decoding for the 1992 GMC G2500 5.7L TBI application, with the GM stream specification included for reference.
- FT232R direct USB communication through FTDI D2XX, using the working 4800-baud sampling mode.
- Dark dashboard with decoded sensors, individual status indicators, fault codes, history, nominal values, and reference-pulse sampling percentage.
- Green and red circle symbols, special oxygen-sensor colors, and gray indicators for irrelevant states.
- Automatic WinALDL-compatible logging with decoder metadata and graceful shutdown.
- Optional Home Assistant MQTT discovery and a remote Close Program button.
- TOML vehicle profiles; the second vehicle profile is provisional and its decoder is not implemented.

Validation: 51 unit tests run; 46 passed and 5 private-capture tests skipped.
Source-only release; no executable or driver binaries are included.
