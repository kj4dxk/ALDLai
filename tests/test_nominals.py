import gc,tempfile,unittest
from pathlib import Path
from dataclasses import replace
from types import SimpleNamespace
import tkinter as tk
from g2500_aldl.decoder import DecoderConfig
from g2500_aldl.nominals import sensor_references,flag_reference,is_reference_pulse
from g2500_aldl.configuration import AppConfig,ensure_user_configuration
from g2500_aldl.vehicle_catalog import APPLICATIONS
from van_display import VanDisplay

class NominalTests(unittest.TestCase):
    def tearDown(self):gc.collect()

    def test_all_catalog_choices_and_calibration_exceptions(self):
        for application in APPLICATIONS:
            with self.subTest(application=application):
                cfg=DecoderConfig(data_standard=application.standard)
                refs=sensor_references(cfg,dict(year=application.year,engine=application.engine,model=application.description))
                self.assertEqual(refs['SPEED'],'0 MPH')
                self.assertEqual(refs.get('O2',refs.get('O2AVG')),'0.450 V')
                self.assertEqual(refs['PROMID'],'')
                if 'BLM' in refs:self.assertEqual(refs['BLM'],'128 counts')
        self.assertEqual(sensor_references(DecoderConfig(data_standard='legacy_4'),{})['Coolant Temp'],'')
        self.assertEqual(sensor_references(DecoderConfig(data_standard='legacy_1'),{})['BPW'],'')
        self.assertEqual(sensor_references(DecoderConfig(data_standard='legacy_3'),{})['BPW'],'')
        self.assertEqual(sensor_references(DecoderConfig(data_standard='legacy_8'),{})['RPM'],'825-975 RPM')
        self.assertEqual(sensor_references(DecoderConfig(data_standard='a058'),dict(year=1991,model='GMC C1500 TBI',engine='5.7L TBI'))['RPM'],'525 RPM')
        self.assertEqual(sensor_references(DecoderConfig(data_standard='a179'),dict(model='G2500',engine='5.7L TBI'))['IAC'],'5-30 steps')
        refs=sensor_references(DecoderConfig(data_standard='legacy_13'),{},SimpleNamespace(sensors={'Idle RPM':637.5}))
        self.assertEqual(refs['RPM'],'637.5 RPM')
        self.assertEqual(flag_reference('Not used'),'')
        self.assertEqual(flag_reference('Clear Flood'),'0')
        self.assertEqual(flag_reference('Park/Neutral'),'1')
        self.assertTrue(is_reference_pulse('Distributor Reference Pulse Occurred'))
        self.assertFalse(is_reference_pulse('Mixture Control Solenoid'))

    def test_every_family_renders_nominal_on_both_pages(self):
        root=tk.Tk();root.withdraw()
        with tempfile.TemporaryDirectory() as folder:
            settings=AppConfig.load(ensure_user_configuration(Path(folder)/'config.toml'))
            ui=VanDisplay(root,settings=settings,offline=True,log_directory=Path(folder)/'logs')
            try:
                root.deiconify();root.update()
                for family in range(14):
                    ui.settings=replace(settings,decoder=DecoderConfig(data_standard=f'legacy_{family}'),vehicle=dict(year='Not listed',make='GM',model='Manual ECM',engine='Not listed'))
                    for page in ('Dashboard','Focused'):
                        ui.show_page(page);root.update_idletasks();ui.paint()
                        labels=[ui.canvas.itemcget(item,'text') for item in ui.canvas.find_all() if ui.canvas.type(item)=='text']
                        self.assertIn('NOMINAL',labels,(family,page))
                        self.assertIn('0.450 V',labels,(family,page))
                        self.assertIn('0 MPH',labels,(family,page))
            finally:ui.close();root.mainloop()

if __name__=='__main__':unittest.main()
