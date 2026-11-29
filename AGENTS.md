# ALDLai project instructions

- This repository is public under kj4dxk/ALDLai at the owner's explicit request. Keep credentials and raw captures out of Git. Do not add collaborators without explicit user instructions.
- Commit source changes here; use version tags for concrete releases. Do not invent historical commits.
- Supported connections are FT232R through FTDI D2XX and compatible WinALDL sampling cables through Windows COM, explicitly authorized by the owner. Keep both reconnecting automatically; never scan ports by opening them or silently switch physical adapters.
- Raw vehicle/USB captures remain local or on Synology in the ignored captures folder. Do not commit credentials, driver DLLs, executables, build outputs or Ghidra databases.
- Run `python -m unittest discover -s tests -v` for relevant changes. Recording-dependent tests may skip when local captures are unavailable; report those skips.

- Do not use screen/UI automation to close the dashboard. Publish non-retained PRESS to aldlai/g2500/command/close (QoS 1), or use the Home Assistant Close Program button. If the running version predates the handler, ask for one manual close; never force-kill it and risk the log.
