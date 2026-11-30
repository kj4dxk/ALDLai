import unittest
from g2500_aldl.map_colors import PALETTE,SCALES,cell_colors,contrast_text


class MapColorTests(unittest.TestCase):
    def test_dynamic_scale_handles_narrow_negative_equal_and_empty_ranges(self):
        from g2500_aldl.map_colors import displayed_range
        bounds=displayed_range([None,-18,-12,-5,float('nan')])
        self.assertEqual(bounds,(-18,-5))
        self.assertEqual(cell_colors('BLM',-18,bounds=bounds)[0],PALETTE[0])
        self.assertEqual(cell_colors('BLM',-5,bounds=bounds)[0],PALETTE[-1])
        self.assertEqual(cell_colors('BLM',-12,bounds=(-12,-12))[0],PALETTE[3])
        self.assertEqual(displayed_range([]),(0,0))
    def test_exact_lovelace_palette_and_fixed_scale(self):
        self.assertEqual(PALETTE,('#2c7bb6','#00bcd4','#4caf50','#ffeb3b','#ff9800','#f44336','#9c27b0'))
        for metric,(low,high,unit) in SCALES.items():
            for i,color in enumerate(PALETTE):
                value=low+(i+.5)*(high-low)/7
                self.assertEqual(cell_colors(metric,value)[0],color)
            self.assertEqual(cell_colors(metric,low-100)[0],PALETTE[0])
            self.assertEqual(cell_colors(metric,high+100)[0],PALETTE[-1])

    def test_zero_trim_center_and_update_reverses_same_colors(self):
        self.assertEqual(cell_colors('BLM',0)[0],'#ffeb3b')
        for metric,value in (('BLM',-12.5),('INT',9.4),('O2',.1),('Samples',50)):
            self.assertEqual(cell_colors(metric,value,True),tuple(reversed(cell_colors(metric,value))))
        self.assertEqual(contrast_text('#000000'),'#ffffff')
        self.assertEqual(contrast_text('#ffffff'),'#000000')

    def test_empty_cells_have_no_heatmap_or_update_flash(self):
        self.assertEqual(cell_colors('INT',None),('#050909','#39ff14'))
        self.assertEqual(cell_colors('INT',None,True),('#050909','#39ff14'))
