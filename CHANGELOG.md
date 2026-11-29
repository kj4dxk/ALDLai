# Release notes

## 2026.11.28.2211

- License kj4dxk-owned original code and documentation under CC BY-SA 3.0 Unported.
- Include full license text and repository-wide scope, preserving all third-party terms and previous grants.
- Include licensing files in Python package distributions.

Licensing and documentation update; runtime behavior unchanged.

## 2026.11.28.2205

- Identify the 1992 GMC G2500 Vandura, 5.7L TBI, 700R4 by vehicle specifications throughout source, profiles, and documentation.
- Keep the G2500 profile selected and preserve decoder behavior.

Validation: 62 tests run; 57 passed, 5 private-capture tests skipped.

## 2026.11.28.2204

- Make versioning documentation self-contained and remove references to unrelated projects.
- Retain the YYYY.MM.DD.HHmm version format in Eastern time.

Documentation-only update; decoder behavior unchanged.

## 2026.11.28.2203

- Identify the 1991 GMC C1500 2WD, 5.7L TBI, 700R4 by vehicle specifications throughout source, profiles, and documentation.
- Preserve decoder behavior, provisional ECM identification, and the active G2500 profile.

Validation: 62 tests run; 57 passed, 5 private-capture tests skipped.

## 2026.11.28.2146

- Restore the newest compatible nonempty recording at dashboard startup.
- Display the latest 60 complete samples with their recorded time and filename.
- Skip empty/corrupt/incompatible logs and preserve complete rows before an incomplete tail.
- Let live data replace historical data without publishing or logging old samples.

Validation: 62 tests run; 57 passed, 5 private-capture tests skipped.

## 2026.11.28.2143

- Implement A058 / 1227747 20-byte decoding for the provisional 1991 GMC C1500 2WD 5.7L TBI / 700R4 profile.
- Reuse the existing conversion, snapshot, framing, logging, display and MQTT paths.
- Preserve an explicit WinALDL 1227747 compatibility mode and document conflicts with published A058.
- Hide unavailable sensors, keep metadata with logs, and separate C1500 MQTT discovery and close topics.
- Keep the active 1992 GMC G2500 Vandura 5.7L TBI / 700R4 A179 configuration unchanged.

Validation: 58 tests run; 53 passed, 5 private-capture tests skipped. Numeric compatibility
checked against 1,895 frames emulated through WinALDL's original 1227747 x86 decoder.
No capture from the 1991 GMC C1500 2WD 5.7L TBI / 700R4 is available yet. Source-only release.

## 2026.11.28.2053

First public source release with date-based versioning.

- A179 decoding for the 1992 GMC G2500 5.7L TBI application, with the GM stream specification included for reference.
- FT232R direct USB communication through FTDI D2XX, using the working 4800-baud sampling mode.
- Dark dashboard with decoded sensors, individual status indicators, fault codes, history, nominal values, and reference-pulse sampling percentage.
- Green and red circle symbols, special oxygen-sensor colors, and gray indicators for irrelevant states.
- Automatic WinALDL-compatible logging with decoder metadata and graceful shutdown.
- Optional Home Assistant MQTT discovery and a remote Close Program button.
- TOML vehicle profiles; the second vehicle profile is provisional and its decoder is not implemented.

Validation: 51 unit tests run; 46 passed and 5 private-capture tests skipped.
Source-only release; no executable or driver binaries are included.
