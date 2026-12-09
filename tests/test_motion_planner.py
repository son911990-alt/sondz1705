import json, unittest
from pathlib import Path
from slideforge.motion_planner import MotionPlanner, MotionValidationError, MorphPlanner, MotionValidator
from slideforge.layout_registry import DEFAULT_REGISTRY

class MotionPlannerTests(unittest.TestCase):
    def setUp(self):
        self.s1={"slide_id":"s1","layout_id":"L-01","objects":[
            {"object_id":"title","object_type":"text","role":"title","bounds":{"x":.1,"y":.1,"w":.5,"h":.2},"state":{"text":"A"}},
            {"object_id":"hero","object_type":"image","role":"visual","bounds":{"x":.6,"y":.2,"w":.3,"h":.5}}]}
        self.s2={"slide_id":"s2","layout_id":"L-02","objects":[
            {"object_id":"title","object_type":"text","role":"title","bounds":{"x":.1,"y":.1,"w":.7,"h":.2},"state":{"text":"B"}},
            {"object_id":"hero","object_type":"image","role":"visual","bounds":{"x":.5,"y":.2,"w":.4,"h":.6}}]}
    def test_morph_requires_stable_id_and_type(self):
        p=MorphPlanner().plan_pair(self.s1,self.s2)
        self.assertTrue(p['eligible']); self.assertEqual(len(p['object_transforms']),2)
    def test_no_morph_without_persistent_objects(self):
        s2={**self.s2,"objects":[{"object_id":"new","object_type":"shape","bounds":{"x":0,"y":0,"w":.2,"h":.2}}]}
        self.assertFalse(MorphPlanner().plan_pair(self.s1,s2)['eligible'])
    def test_same_id_different_type_rejected(self):
        s2={**self.s2,"objects":[{"object_id":"title","object_type":"shape","bounds":{"x":0,"y":0,"w":.2,"h":.2}}]}
        p=MorphPlanner().plan_pair(self.s1,s2); self.assertFalse(p['eligible']); self.assertEqual(p['rejected_matches'][0]['reason'],'object_type_changed')
    def test_transition_fallback_when_morph_not_eligible(self):
        s2={**self.s2,"transition_preference":"morph","objects":[]}
        m=MotionPlanner().build([self.s1,s2]); self.assertEqual(m['slides'][1]['incoming_transition']['effect'],'fade')
    def test_transition_push_direction(self):
        s2={**self.s2,"transition_preference":"push","transition_direction":"right"}
        m=MotionPlanner().build([self.s1,s2]); self.assertEqual(m['slides'][1]['incoming_transition']['direction'],'right')
    def test_animation_events_are_sequenced(self):
        m=MotionPlanner().build([self.s1]); ev=m['slides'][0]['animations']['events']
        self.assertEqual([x['order'] for x in ev],[1,2]); self.assertLess(ev[0]['start_seconds'],ev[1]['start_seconds'])
    def test_reject_invalid_bounds(self):
        bad={**self.s1,"objects":[{"object_id":"x","object_type":"shape","bounds":{"x":.9,"y":0,"w":.5,"h":.2}}]}
        with self.assertRaises(MotionValidationError): MotionPlanner().build([bad])
    def test_reject_unknown_animation_object(self):
        bad={**self.s1,"animations":[{"object_id":"ghost","kind":"entrance"}]}
        with self.assertRaises(MotionValidationError): MotionPlanner().build([bad])
    def test_design_brief_and_layout_registry_integration(self):
        brief=json.loads(Path('output/sample_design_brief.json').read_text())
        self.s1['layout_id']='L-01'; self.s2['layout_id']='L-02'
        m=MotionPlanner().build([self.s1,self.s2],design_brief=brief,layout_registry=DEFAULT_REGISTRY)
        self.assertEqual(m['design_style'],brief['design_decision']['primary_style']['style_id'])
        self.assertTrue(m['validation']['valid'])
    def test_verification_is_never_self_promoted(self):
        m=MotionPlanner().build([self.s1]); self.assertEqual(m['verification_level'],'V0'); self.assertEqual(m['runtime_status'],'not_tested')
        forged={**m,'verification_level':'V3'}
        self.assertTrue(MotionValidator().validate(forged)['warnings'])
    def test_duplicate_slide_ids_rejected(self):
        with self.assertRaises(MotionValidationError): MotionPlanner().build([self.s1,{**self.s2,'slide_id':'s1'}])

if __name__=='__main__': unittest.main()
