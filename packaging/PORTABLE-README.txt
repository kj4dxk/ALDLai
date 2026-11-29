ALDLai - portable Windows x64 application

Download ALDLai.exe and double-click it. No Python installation, pip commands,
application installer, administrator access, or extraction step is required.
The single EXE contains Python, Tk, MQTT support, profiles, and specifications.
It extracts its runtime to your Windows temporary folder while running.

Connect a compatible FT232R ALDL cable. Its FTDI Windows USB driver is required;
Windows normally obtains it automatically. If the driver is missing, use the
official driver from https://ftdichip.com/drivers/d2xx-drivers/ . The EXE does not
install drivers, change your COM configuration, or require a COM-port setting.

First run creates Documents/ALDLai/config.toml and vehicle profiles if absent.
It selects the 1992 GMC G2500 Vandura 5.7L TBI / 700R4 profile and automatically
uses the one available FT232R. Multiple cables require an explicit USB serial
in config.toml. Existing settings and profiles are never overwritten.
The dashboard automatically selects between the known 23-byte A179 G2500 and
20-byte A058 C1500 profiles after three consecutive frames of matching length
and PROM ID. Profile changes start separate logs and matching MQTT topics.
This assumes only these two applications; it does not identify the physical ECU.
Confirm the installed ECM/PROM and stream. Set [transport] auto_profile = false
to keep the saved active_profile fixed. The saved profile also controls the
recorded-data view at startup and is never changed automatically.

MQTT is optional and disabled in fresh configurations. To enable it, add your
own [mqtt] section to config.toml. No account credentials are embedded.
Logs are created in Documents/WinALDL. The latest compatible recording is
displayed at startup until fresh vehicle data arrives. Close normally to flush
the log and release USB. Do not run another reader against the same cable.

Windows 10/11 x64 is the target. The executable is not digitally signed, so
Windows may display a download/security prompt. No security settings need to
be changed by the application. GitHub releases provide SHA-256 checksums.

Original portions owned by kj4dxk: CC BY-SA 3.0 Unported, with third-party
terms preserved; see LICENSING.md and LICENSE-ORIGINAL-CC-BY-SA-3.0.txt.
Bundled third-party notices are in third_party_licenses inside the executable
and alongside it in the optional portable ZIP. Python/Tk retain their notices;
Paho MQTT retains its Eclipse licenses. PyInstaller's bootloader is distributed
under its license exception. The FTDI driver is not bundled or relicensed.
