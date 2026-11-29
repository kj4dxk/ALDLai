from pathlib import Path
import shutil
import tempfile
import unittest

from g2500_aldl.configuration import AppConfig
from g2500_aldl.mqtt import MQTTConfig


class ConfigurationTests(unittest.TestCase):
    def test_toml_selects_g2500_and_reads_shared_mqtt(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            source=Path(__file__).resolve().parents[1]/'config'
            shutil.copytree(source/'profiles',folder/'profiles')
            path=folder/'config.toml'
            shutil.copyfile(source/'config.example.toml',path)
            active=AppConfig.load(path)
            self.assertEqual(active.vehicle['model'],'G2500 Vandura')
            self.assertEqual(active.ecu['service_number'],'16146299')
            self.assertEqual(active.decoder.tps_min_voltage,0.54)
            self.assertEqual(active.baudrate,4800)
            self.assertEqual(MQTTConfig.load(path).host,'192.168.0.240')
            text=path.read_text()
            path.write_text(text.replace('profiles/16146299.toml','profiles/1227747.toml'))
            c1500=AppConfig.load(path)
            self.assertEqual(c1500.decoder.profile,'1227747')
            self.assertEqual(c1500.decoder.frame_length,20)
            self.assertEqual(c1500.decoder.data_standard,'a058')
            self.assertFalse(c1500.ecu['physically_verified'])
            path.write_text(text.replace('format_version = 1','format_version = 99'))
            with self.assertRaisesRegex(ValueError,'configuration version'):
                AppConfig.load(path)
