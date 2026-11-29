import unittest
from g2500_aldl import decode_frame
from van_display import FLAG_ROWS, flag_relevance


class ApplicabilityTests(unittest.TestCase):
    def flags(self, raw):
        return {(r,b):v for (r,b,*_),v in zip(FLAG_ROWS,flag_relevance(decode_frame(raw)))}

    def test_idle_only_conditions_follow_each_sample(self):
        raw=bytearray(23);raw[7]=30;raw[0]=128
        idle=self.flags(raw)
        raw[0]=0
        driving=self.flags(raw)
        for key in [('MW2',1),('MWAF1',5)]:
            self.assertTrue(idle[key]);self.assertFalse(driving[key])
        self.assertTrue(driving[('MWAF1',7)])
        self.assertTrue(driving[('MWAF1',6)])

    def test_unexpected_assertions_stay_visible(self):
        raw=bytearray(23);raw[7]=30;raw[16]=144
        self.assertFalse(self.flags(raw)[('MCU2IO',3)])
        self.assertFalse(self.flags(raw)[('MCU2IO',2)])
        raw[16]|=12
        self.assertTrue(self.flags(raw)[('MCU2IO',3)])
        self.assertTrue(self.flags(raw)[('MCU2IO',2)])
        self.assertTrue(self.flags(raw)[('MWAF1',2)])

    def test_engine_off_rich_is_gray_but_fault_related_bits_remain(self):
        flags=self.flags(bytes(23))
        self.assertFalse(flags[('MWAF1',6)])
        self.assertTrue(flags[('MWAF1',2)])
        self.assertTrue(flags[('MW2',4)])
