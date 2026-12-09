import copy, json, unittest
from pathlib import Path
from slideforge.layout_registry import (DEFAULT_REGISTRY, LayoutRegistry, LayoutValidationError,
    LayoutSelectionEngine, LayoutSelectionError, LayoutVariationEngine, LayoutVariationError)

class LayoutRegistryTests(unittest.TestCase):
    def setUp(self):
        self.brief={'design_decision':{'primary_style':{'style_id':'SF-02','name':'Academic Cards'}},'slide_plan':[]}
    def test_all_12_builtin_layouts(self):
        ids=[x['layout_id'] for x in DEFAULT_REGISTRY.list_layouts()]
        self.assertEqual(len(ids),12); self.assertEqual(ids,[f'L-{i:02d}' for i in range(1,13)])
    def test_registry_lookup_and_json_export(self):
        self.assertEqual(DEFAULT_REGISTRY.get('L-06')['name'],'Data visualization')
        payload=json.loads(DEFAULT_REGISTRY.to_json())
        self.assertEqual(payload['layout_count'],12)
    def test_registry_rejects_invalid_zone(self):
        item=DEFAULT_REGISTRY.get('L-01'); item['zones']['zone_1']['x']=1.2
        with self.assertRaises(LayoutValidationError): LayoutRegistry([item])
    def test_registry_extension(self):
        r=LayoutRegistry([]); item=DEFAULT_REGISTRY.get('L-01'); item['layout_id']='X-01'; r.register(item)
        self.assertEqual(r.get('X-01')['name'],'Hero slide')
    def test_selection_maps_intent(self):
        slides=[{'intent':'definition','key_message':'Meaning','content_type':'definition'},
                {'intent':'comparison','key_message':'Compare two options','content_type':'comparison'},
                {'intent':'summary','key_message':'Three takeaways','content_type':'summary'}]
        result=LayoutSelectionEngine().select(self.brief,slides)
        self.assertEqual([x['layout_id'] for x in result['slide_layout_map']],['L-02','L-08','L-12'])
    def test_consecutive_repetition_avoided(self):
        slides=[{'intent':'classification','content_type':'classification'}, {'intent':'classification','content_type':'classification'}]
        result=LayoutSelectionEngine().select(self.brief,slides)
        ids=[x['layout_id'] for x in result['slide_layout_map']]
        self.assertNotEqual(ids[0],ids[1]); self.assertEqual(result['repetition_audit']['consecutive_duplicate_count'],0)
        self.assertTrue(result['slide_layout_map'][1]['repetition_avoided'])
    def test_explicit_layout_is_preserved(self):
        result=LayoutSelectionEngine().select(self.brief,[{'intent':'definition','preferred_layout':'L-07'}])
        self.assertEqual(result['slide_layout_map'][0]['layout_id'],'L-07')
    def test_variation_changes_image_position(self):
        engine=LayoutVariationEngine()
        left=engine.create('L-02',variant='image_left',has_image=True)
        right=engine.create('L-02',variant='image_right',has_image=True)
        self.assertNotEqual(left['zones']['zone_3']['x'],right['zones']['zone_3']['x'])
    def test_variation_adapts_to_text_density(self):
        engine=LayoutVariationEngine()
        low=engine.create('L-02',text_words=20)
        high=engine.create('L-02',text_words=180)
        self.assertEqual(low['content_density'],'low'); self.assertEqual(high['content_density'],'high')
        self.assertGreater(high['zones']['zone_1']['w'],low['zones']['zone_1']['w'])
    def test_variation_rejects_unknown_variant(self):
        with self.assertRaises(LayoutVariationError): LayoutVariationEngine().create('L-01',variant='random')
    def test_selection_requires_dde_brief(self):
        with self.assertRaises(LayoutSelectionError): LayoutSelectionEngine().select({},[{'intent':'opening'}])

if __name__=='__main__': unittest.main()
