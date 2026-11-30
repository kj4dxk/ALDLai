import gc
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from g2500_aldl.intake import IntakeTracker,reference_kpa,MODEL_VERSION
from g2500_aldl.maps import ObservedMaps,INTAKE_AXES,cell_value


def sample(rpm=2000,pressure=75,tps=2,voltage=13,prom=5861):
    return SimpleNamespace(data_standard='a179',prom_id=prom,rpm=rpm,map_kpa=pressure,
        tps_voltage=tps,battery_voltage=voltage,coolant_f=170,speed_mph=20,
        integrator=128,block_learn=128,oxygen_voltage=.5,tps_percent=40)


def reference(tracker):
    for t in (0,1.4,2.8):tracker.feed(sample(0,100,.667),t)


class IntakeMapTests(unittest.TestCase):
    def tearDown(self):gc.collect()

    def test_model_physical_direction_and_worked_example(self):
        p=reference_kpa(3025,4.4117646,99.653137,.6666667)
        self.assertAlmostEqual(p,96.95555,places=4)
        self.assertLess(reference_kpa(4200,4.4,100,.667),reference_kpa(3000,4.4,100,.667))
        self.assertGreater(reference_kpa(3000,4.4,100,.667),reference_kpa(3000,2,100,.667))
        with self.assertRaises(ValueError):reference_kpa(3000,4.4,0,.667)

    def test_own_reference_and_two_quiet_intervals_after_shift(self):
        tracker=IntakeTracker();self.assertIsNone(tracker.feed(sample(),0))
        self.assertIsNone(tracker.reference)
        tracker=IntakeTracker();reference(tracker)
        self.assertEqual(tracker.reference['kpa'],100)
        self.assertIsNone(tracker.feed(sample(0,96,.667,9.4),4.2))
        self.assertEqual(tracker.reference['kpa'],100) # Cranking did not overwrite it.
        for t in (5.6,7):self.assertIsNone(tracker.feed(sample(3000,95,4.4),t))
        point=tracker.feed(sample(3000,95,4.4),8.4)
        self.assertEqual(point['Intake_Depression'],-5)
        self.assertLess(point['Intake_Residual'],0)
        self.assertIsNone(tracker.feed(sample(4225,92,4.1),9.8))
        self.assertIsNone(tracker.feed(sample(3050,94,4.3),11.2))
        self.assertIsNone(tracker.feed(sample(3025,94.5,4.4),12.6))
        self.assertIsNotNone(tracker.feed(sample(3025,94.5,4.4),14))

    def test_unstable_reference_stale_reference_and_other_prom_excluded(self):
        tracker=IntakeTracker()
        for t,p in ((0,100),(1.4,95),(2.8,100)):tracker.feed(sample(0,p,.667),t)
        self.assertIsNone(tracker.reference)
        reference(tracker)
        self.assertIsNone(tracker.feed(sample(),1900))
        self.assertIn('older than',tracker.reason)
        self.assertIsNone(tracker.feed(sample(prom=999),1901.4))
        self.assertIsNone(tracker.reference)

    def test_saved_maps_reload_and_no_reference_carried_into_next_session(self):
        with TemporaryDirectory() as folder:
            store=ObservedMaps(folder,'a179')
            try:
                for t in (0,1.4,2.8):store.observe(sample(0,100,.667),t)
                for t in (4.2,5.6,7):store.observe_intake(sample(),t)
                for metric in INTAKE_AXES:
                    cells=store.view(metric)[1];self.assertEqual(len(cells),1)
                    self.assertEqual(next(iter(cells.values()))['count'],1)
                store.begin_intake_session('next log')
                self.assertFalse(store.observe_intake(sample(),0))
            finally:store.request_close();self.assertTrue(store.done.wait(4))
            for path in Path(folder).glob('*-intake_*.json'):
                data=json.loads(path.read_text());self.assertEqual(data['model_version'],MODEL_VERSION)
                self.assertEqual(data['unit'],'kPa');ObservedMaps.validate(data)
            loaded=ObservedMaps(folder,'a179')
            try:
                self.assertFalse(loaded.load_errors)
                self.assertEqual(len(loaded.view('Intake_Depression')[1]),1)
                self.assertIsNone(loaded.intake_status()['reference'])
            finally:loaded.request_close();self.assertTrue(loaded.done.wait(4))

    def test_backfill_deduplicates_and_does_not_borrow_reference_between_files(self):
        from g2500_aldl.intake_import import backfill
        with TemporaryDirectory() as folder:
            root=Path(folder);a=root/'a_LOG.txt';b=root/'b_LOG.txt';copy=root/'c_LOG.txt'
            a.write_text('reference recording');b.write_text('no reference');copy.write_bytes(a.read_bytes())
            def read(path,config):
                rows=([*(SimpleNamespace(snapshot=sample(0,100,.667),time_seconds=t) for t in (0,1.4,2.8)),
                       *(SimpleNamespace(snapshot=sample(),time_seconds=t) for t in (4.2,5.6,7))] if path==a else
                      [SimpleNamespace(snapshot=sample(),time_seconds=t) for t in (0,1.4,2.8,4.2,5.6,7)])
                return iter(rows)
            with patch('g2500_aldl.intake_import.read_winaldl_log',side_effect=read):result=backfill([a,b,copy],root/'stage')
            self.assertEqual(result['accepted'],1)
            self.assertEqual(result['files'][1]['accepted'],0)
            self.assertTrue(result['files'][2]['duplicate'])
            self.assertEqual(len(result['maps']),2)

    def test_intake_tab_has_two_side_by_side_panels_and_wrapped_buttons(self):
        import tkinter as tk
        from g2500_aldl.map_view import MapView
        with TemporaryDirectory() as folder:
            root=tk.Tk();root.geometry('500x1000');store=ObservedMaps(folder,'a179')
            try:
                view=MapView(root,store);view.pack(fill='both',expand=True);root.update()
                view.buttons['Intake'].invoke();root.update();view.refresh()
                self.assertEqual([p.metric for p in view.intake_view.panels],list(INTAKE_AXES))
                self.assertTrue(all(p.pack_info()['side']=='left' for p in view.intake_view.panels))
                self.assertTrue(all(p.unit=='kPa' for p in view.intake_view.panels))
                self.assertLessEqual(abs(view.intake_view.panels[0].winfo_width()-view.intake_view.panels[1].winfo_width()),1)
                self.assertGreater(view.buttons['Intake'].grid_info()['row'],0)
                self.assertTrue(view.buttons['Intake'].winfo_ismapped())
                view.buttons['BLM'].invoke();root.update()
                self.assertFalse(view.intake_view.winfo_manager());self.assertTrue(view.area.winfo_manager())
            finally:root.destroy();store.request_close();self.assertTrue(store.done.wait(4))
