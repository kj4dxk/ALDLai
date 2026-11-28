# ALDLai

Private source repository for a 1992 GMC G2500 5.7L TBI ALDL reader.
Current version: **0.3.0**. Active hardware scope: **FT232R direct USB through FTDI D2XX**. The existing COM reader is retained without further development.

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

This repository is private. No new redistribution license is asserted for WinALDL-derived material.
