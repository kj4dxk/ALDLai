import unittest
from g2500_aldl.decoder import DecoderConfig,decode_frame
from g2500_aldl.idle_tracking import target_rpm_color


class IdleTrackingTests(unittest.TestCase):
    def sample(self,rpm=550,idle=True,speed=0,target=550):
        raw=bytearray(23);raw[0]=128 if idle else 0;raw[5]=speed;raw[7]=rpm//25;raw[21]=round(target/12.5)
        return decode_frame(raw,DecoderConfig(data_standard='a179'))

    def test_bands_both_above_and_below_target(self):
        for rpm,color in ((550,'#39ff14'),(575,'#39ff14'),(525,'#39ff14'),(600,'#ffff00'),(500,'#ffff00'),(650,'#ff9900'),(450,'#ff9900'),(675,'#ff3030'),(425,'#ff3030')):
            self.assertEqual(target_rpm_color(self.sample(rpm)),color)

    def test_not_idling_and_invalid_target_are_not_bad_tracking(self):
        for changes in (dict(rpm=0),dict(speed=5),dict(idle=False),dict(target=0)):
            self.assertEqual(target_rpm_color(self.sample(**changes)),'#cccccc')
