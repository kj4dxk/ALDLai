# ALDLai project instructions

- Keep this repository private under kj4dxk/ALDLai. Do not add collaborators or change visibility without explicit user instructions.
- Commit source changes here; use version tags for concrete releases. Do not invent historical commits.
- Active hardware work is FT232R through FTDI D2XX. Leave the existing COM reader unchanged unless requested.
- Raw vehicle/USB captures remain local or on Synology in the ignored captures folder. Do not commit credentials, driver DLLs, executables, build outputs or Ghidra databases.
- Run `python -m unittest discover -s tests -v` for relevant changes. Recording-dependent tests may skip when local captures are unavailable; report those skips.
