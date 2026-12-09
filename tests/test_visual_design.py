import unittest
from slideforge.visual_design import VisualDesignEngine

class VisualDesignTests(unittest.TestCase):
    def test_theme_selection_is_topic_aware(self):
        engine=VisualDesignEngine()
        self.assertEqual(engine.choose_theme('Du lịch Việt Nam').background,'071A22')
        self.assertEqual(engine.choose_theme('Finance and business').background,'0B1730')
    def test_typography_adapts_to_long_titles(self):
        engine=VisualDesignEngine()
        short=engine.typography({'title':'A short title'})
        long=engine.typography({'title':'A much longer headline that needs more room to breathe on the slide'})
        self.assertGreater(short,long)
    def test_image_crop_preserves_target_aspect(self):
        crop=VisualDesignEngine.image_crop((1920,1080),1.0)
        self.assertEqual(len(crop),4); self.assertGreater(crop[2]-crop[0],0)
    def test_density_analysis(self):
        result=VisualDesignEngine.layout_density({'text':'one two three','cards':[1,2,3]})
        self.assertEqual(result['density'],'low'); self.assertEqual(result['item_count'],3)

if __name__=='__main__': unittest.main()
