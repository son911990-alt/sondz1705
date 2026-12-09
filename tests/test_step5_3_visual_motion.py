import json, re, unittest
from pathlib import Path
from zipfile import ZipFile
from lxml import etree
from pptx import Presentation
from slideforge.pptx_builder.interaction import inspect_interaction_policy

ROOT=Path(__file__).resolve().parents[1]
DEMO=ROOT/'output/SLIDEFORGE_STEP5_3_VISUAL_MOTION_TRUE_MORPH_DEMO.pptx'

def slide_parts(z):
    return sorted((n for n in z.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml',n)),key=lambda x:int(re.search(r'(\d+)',x).group(1)))

class Step53VisualMotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not DEMO.exists():
            import subprocess,sys
            subprocess.run([sys.executable,str(ROOT/'STEP5_3_BUILD.py')],check=True)
        cls.prs=Presentation(DEMO)
        cls.z=ZipFile(DEMO)
        cls.parts=slide_parts(cls.z)
        cls.roots=[etree.fromstring(cls.z.read(p)) for p in cls.parts]

    @classmethod
    def tearDownClass(cls): cls.z.close()

    def test_demo_has_twelve_editable_slides(self):
        self.assertEqual(len(self.prs.slides),12)
        self.assertGreater(sum(len(s.shapes) for s in self.prs.slides),100)

    def test_three_morph_pairs_have_matching_persistent_object_ids(self):
        pairs=[(3,4,['!!morph-ha-long-photo','!!morph-ha-long-caption']),
               (5,6,['!!infographic-hub','!!infographic-node-0','!!infographic-node-3']),
               (7,8,['!!chart-bar-0','!!chart-bar-2','!!chart-insight'])]
        for a,b,names in pairs:
            an=set(self.roots[a-1].xpath('.//*[local-name()="cNvPr"]/@name'))
            bn=set(self.roots[b-1].xpath('.//*[local-name()="cNvPr"]/@name'))
            for name in names: self.assertIn(name,an); self.assertIn(name,bn)

    def test_morph_transition_is_explicit_and_has_fallback(self):
        count=0
        for root in self.roots:
            morph=root.xpath('.//*[local-name()="morph"]')
            count+=len(morph)
            if morph:
                self.assertTrue(root.xpath('.//*[local-name()="AlternateContent"]//*[local-name()="Fallback"]//*[local-name()="fade"]'))
        self.assertGreaterEqual(count,3)

    def test_images_infographic_and_chart_shapes_are_animated_or_morphed(self):
        xml=''.join(etree.tostring(r,encoding='unicode') for r in self.roots)
        self.assertIn('!!hero-photo',xml); self.assertIn('!!culture-photo',xml)
        self.assertIn('!!infographic-node-0',xml); self.assertIn('!!chart-bar-0',xml)
        self.assertGreaterEqual(xml.count('animEffect'),20)

    def test_click_only_no_timed_advance_or_autoplay_media(self):
        report=inspect_interaction_policy(DEMO)
        self.assertTrue(report['valid'],report['issues'])
        self.assertEqual(len(report['slides']),12)
        self.assertTrue(all(not row['timed_advance'] and row['click_advance'] for row in report['slides']))
        xml=''.join(etree.tostring(r,encoding='unicode') for r in self.roots)
        self.assertNotIn('advTm=',xml)
        self.assertIn('evt="onNext"',xml)

    def test_pptx_reopens_and_all_slide_xml_is_well_formed(self):
        self.assertEqual(len(Presentation(DEMO).slides),12)
        for root in self.roots: etree.fromstring(etree.tostring(root))


    def test_animation_consistency_audit_targets_visual_objects_on_intended_slides(self):
        # Slides 1,2,3,5,7,9,11,12 contain deliberate staged reveals.
        # Slides 4,6,8,10 are Morph destinations and intentionally rely on Morph.
        expected = {
            1: ['!!hero-photo','!!hero-rule','!!hero-title','!!hero-subtitle','!!hero-tag'],
            2: ['!!intro-lead','!!intro-card-0','!!intro-card-1','!!intro-card-2'],
            3: ['!!morph-ha-long-photo','!!morph-ha-long-caption','!!morph-ha-long-note'],
            5: ['!!infographic-hub','!!infographic-node-0','!!infographic-node-1','!!infographic-node-2','!!infographic-node-3'],
            7: ['!!chart-bar-0','!!chart-bar-1','!!chart-bar-2','!!chart-bar-3'],
            9: ['!!culture-photo'],
            11: ['!!takeaway-0','!!takeaway-1','!!takeaway-2'],
            12: ['!!closing-photo','!!closing-title','!!closing-line'],
        }
        for slide_no, required_names in expected.items():
            root = self.roots[slide_no-1]
            targets = set(root.xpath('.//p:spTgt/@spid', namespaces={'p':'http://schemas.openxmlformats.org/presentationml/2006/main'}))
            id_by_name = {sh.name:str(sh.shape_id) for sh in self.prs.slides[slide_no-1].shapes}
            for name in required_names:
                self.assertIn(id_by_name[name], targets, f"Slide {slide_no} missing animation target {name}")

    def test_morph_destination_slides_are_intentionally_transition_only(self):
        for slide_no in (4,6,8,10):
            root=self.roots[slide_no-1]
            self.assertTrue(root.xpath('.//*[local-name()="morph"]'), f"Slide {slide_no} lost Morph")
            self.assertEqual(root.xpath('.//p:spTgt/@spid', namespaces={'p':'http://schemas.openxmlformats.org/presentationml/2006/main'}), [])

    def test_slide_two_and_infographic_reveals_are_not_truncated(self):
        for slide_no, required in ((2,'!!intro-card-0'),(5,'!!infographic-body-3')):
            root=self.roots[slide_no-1]
            names={str(sh.shape_id):sh.name for sh in self.prs.slides[slide_no-1].shapes}
            targets=root.xpath('.//p:spTgt/@spid',namespaces={'p':'http://schemas.openxmlformats.org/presentationml/2006/main'})
            self.assertIn(required,[names.get(t) for t in targets])

if __name__=='__main__': unittest.main()
