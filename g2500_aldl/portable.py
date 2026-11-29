"""Exercise the packaged app on a fresh configuration without touching USB/MQTT."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time


def smoke_test(output):
    report={'frozen':bool(getattr(sys,'frozen',False)), 'ok':False}
    try:
        import tkinter as tk
        from . import __version__, decode_frame
        from .configuration import ensure_user_configuration, AppConfig, read_toml
        from .ftdi import D2XXAPI
        from .logs import read_winaldl_log
        from .mqtt import MQTTConfig, discovery_messages
        from van_display import VanDisplay
        import paho.mqtt.client as mqtt
        with TemporaryDirectory(prefix='ALDLai-portable-test-') as directory:
            folder=Path(directory)
            config_path=ensure_user_configuration(folder/'ALDLai'/'config.toml')
            settings=AppConfig.load(config_path)
            assert settings.serial_number=='auto'
            assert 'mqtt' not in read_toml(config_path)
            assert hasattr(mqtt,'CallbackAPIVersion')
            assert len(discovery_messages(MQTTConfig('localhost','test','test')))==67
            resources=Path(__file__).resolve().parents[1]
            if report['frozen']:
                report['build']=json.loads((resources/'build-info.json').read_text(encoding='utf-8'))
                assert (resources/'python311.dll').is_file()
            for name in ('research/A179.DS','research/A058.DS',
                         'LICENSING.md','LICENSE-ORIGINAL-CC-BY-SA-3.0.txt'):
                assert (resources/name).is_file(), name
            root=tk.Tk()
            ui=VanDisplay(root,settings=settings,offline=True,log_directory=folder/'WinALDL')
            raw=bytearray(23);raw[1:3]=bytes([22,229]);raw[4]=100;raw[7]=30
            raw[9]=128;raw[15]=135;raw[18]=128
            snapshot=decode_frame(raw,settings.decoder)
            received=time.monotonic()
            ui.logger.submit(snapshot,received)
            ui.messages.put(('frame',('12:00:00',snapshot,received)))
            def finish():
                report['gui_visible']=bool(root.winfo_ismapped())
                report['frames_displayed']=ui.frame_count
                ui.close()
            root.after(1500,finish)
            root.mainloop()
            assert report['gui_visible'] and report['frames_displayed']==1
            log=Path(ui.logger.status()['path'])
            rows=list(read_winaldl_log(log))
            assert len(rows)==1 and rows[0].snapshot.rpm==750
            assert ui.logger.done.is_set()
            report.update(version=__version__,first_run_config=True,mqtt_bundled=True,
                          log_round_trip=True,graceful_close=True)
            try:
                devices=D2XXAPI().list_devices()
                report['driver_available']=True
                report['ft232r_count']=sum(device.device_type==5 for device in devices)
            except OSError:
                report['driver_available']=False
            report['ok']=True
    except Exception as exc:
        import traceback
        report['error']=str(exc)
        report['traceback']=traceback.format_exc()
    Path(output).write_text(json.dumps(report,indent=2),encoding='utf-8')
    if not report['ok']:raise SystemExit(1)
