import json, tempfile, unittest
from pathlib import Path
from pptx import Presentation
from slideforge.pptx_builder import build_pptx, inspect_pptx
from slideforge.pptx_builder.motion import apply_transition, apply_simple_entrance
from slideforge.pptx_builder.interaction import enforce_click_to_advance, inspect_interaction_policy
from pptx.util import Inches, Pt
from pptx.oxml.ns import qn

ROOT=Path(__file__).resolve().parents[1]
PLAN=ROOT/'output/unified_design_plan_8_slides.json'

class PptxBuilderTests(unittest.TestCase):
    def test_build_eight_slide_deck(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'sample.pptx'
            result=build_pptx(PLAN,out)
            self.assertTrue(out.exists()); self.assertEqual(result['slide_count'],8)
            prs=Presentation(out); self.assertEqual(len(prs.slides),8)
            self.assertAlmostEqual(prs.slide_width/prs.slide_height,16/9,places=3)
    def test_qc_reopens_file(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'sample.pptx'; build_pptx(PLAN,out)
            qc=inspect_pptx(out); self.assertTrue(qc['valid']); self.assertEqual(qc['slide_count'],8)
    def test_all_twelve_layout_ids_render(self):
        plan=json.loads(PLAN.read_text())
        base=plan['slide_structure'][0]
        plan['slide_structure']=[{**base,'slide_number':i,'slide_id':f'layout-{i:02d}','title':f'Layout L-{i:02d}'} for i in range(1,13)]
        plan['project_metadata']['slide_count']=12
        plan['layout_map']['slide_layout_map']=[{'slide_number':i,'layout_id':f'L-{i:02d}'} for i in range(1,13)]
        plan['layout_variations']=[]
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'plan.json'; src.write_text(json.dumps(plan),encoding='utf-8')
            out=Path(d)/'all_layouts.pptx'; build_pptx(src,out)
            self.assertEqual(len(Presentation(out).slides),12)

    def test_morph_uses_powerpoint_alternate_content_with_fade_fallback(self):
        prs=Presentation(); slide=prs.slides.add_slide(prs.slide_layouts[6])
        result=apply_transition(slide,{'effect':'morph'},morph_eligible=True)
        xml=slide._element.xml
        self.assertTrue(result['declared']); self.assertIn('AlternateContent',xml)
        self.assertIn('morph',xml); self.assertIn('fade',xml)

    def test_morph_falls_back_when_identity_is_not_eligible(self):
        prs=Presentation(); slide=prs.slides.add_slide(prs.slide_layouts[6])
        result=apply_transition(slide,{'effect':'morph'},morph_eligible=False)
        self.assertEqual(result['effect'],'fade'); self.assertIn('fade',slide._element.xml)

    def test_sequential_fade_animation_xml_is_emitted(self):
        prs=Presentation(); slide=prs.slides.add_slide(prs.slide_layouts[6])
        box=slide.shapes.add_textbox(Inches(1),Inches(1),Inches(4),Inches(1)); box.text='A meaningful headline'
        for run in box.text_frame.paragraphs[0].runs: run.font.size=Pt(24)
        result=apply_simple_entrance(slide,enabled=True)
        self.assertTrue(result['declared']); self.assertIn('animEffect',slide._element.xml)


    def test_visual_quality_twelve_slide_sample_integrates_assets_chart_morph_and_animations(self):
        sample=ROOT/'output/visual_quality_12_slides_plan.json'
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'visual.pptx'; result=build_pptx(sample,out)
            prs=Presentation(out); self.assertEqual(len(prs.slides),12)
            self.assertEqual(result['qc']['image_count'],5)
            self.assertEqual(result['qc']['native_chart_count'],1)
            self.assertTrue(any(m.get('effect')=='morph' for m in result['motion']))
            self.assertTrue(all(m.get('animation',{}).get('declared') for m in result['motion']))

    def test_click_to_advance_removes_timed_advance_and_sets_click(self):
        prs=Presentation(); slide=prs.slides.add_slide(prs.slide_layouts[6])
        result=apply_transition(slide,{'effect':'fade'})
        enforce_click_to_advance(prs)
        xml=slide._element.xml
        self.assertIn('advClick="1"',xml)
        self.assertNotIn('advTm=',xml)
        self.assertEqual(result['effect'],'fade')

    def test_entrance_animation_has_on_next_click_trigger_and_no_stagger_autoplay(self):
        prs=Presentation(); slide=prs.slides.add_slide(prs.slide_layouts[6])
        for i in range(3):
            box=slide.shapes.add_textbox(Inches(1),Inches(1+i),Inches(4),Inches(.5)); box.text=f'Editable reveal {i+1}'
            for run in box.text_frame.paragraphs[0].runs: run.font.size=Pt(24)
        result=apply_simple_entrance(slide,enabled=True,max_targets=3,stagger_ms=0)
        xml=slide._element.xml
        self.assertTrue(result['declared'])
        self.assertIn('evt="onNext"',xml)
        self.assertNotIn('delay="110"',xml)
        self.assertEqual(result['trigger_policy'],'one presenter click per reveal; no timed autoplay')

    def test_built_deck_interaction_policy_xml_is_valid(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'sample.pptx'; build_pptx(PLAN,out)
            policy=inspect_interaction_policy(out)
            self.assertTrue(policy['valid'],policy['issues'])
            self.assertEqual(len(policy['slides']),8)
            self.assertTrue(all(not x['timed_advance'] for x in policy['slides']))

    def test_missing_plan_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.json'; p.write_text('{}')
            with self.assertRaises(ValueError): build_pptx(p,Path(d)/'x.pptx')
    def test_missing_chart_data_rejected(self):
        from slideforge.pptx_builder.assets import add_chart
        from pptx import Presentation
        from pptx.util import Inches, Pt
        prs=Presentation(); slide=prs.slides.add_slide(prs.slide_layouts[6])
        with self.assertRaises(ValueError): add_chart(slide,{},Inches(1),Inches(1),Inches(2),Inches(2),['0D1E39','2264AA'])

if __name__=='__main__': unittest.main()

class AdvancedMotionTests(unittest.TestCase):
    def _slide(self):
        prs=Presentation(); slide=prs.slides.add_slide(prs.slide_layouts[6])
        ids=[]
        for i in range(5):
            sh=slide.shapes.add_textbox(Inches(1), Inches(1+i*.7), Inches(4), Inches(.5))
            sh.text=f'Editable target {i+1}'; ids.append(sh.shape_id)
        return prs,slide,ids

    def test_click_sequence_supports_entrance_emphasis_and_exit(self):
        from slideforge.pptx_builder.motion import apply_click_animation_sequence
        prs,slide,ids=self._slide()
        events=[{'shape_id':ids[0],'kind':'entrance','effect':'fly_in'},
                {'shape_id':ids[1],'kind':'entrance','effect':'wipe'},
                {'shape_id':ids[2],'kind':'entrance','effect':'zoom'},
                {'shape_id':ids[3],'kind':'emphasis','effect':'flash'},
                {'shape_id':ids[4],'kind':'exit','effect':'fade'}]
        result=apply_click_animation_sequence(slide,events)
        xml=slide._element.xml
        self.assertEqual(result['event_count'],5)
        self.assertIn('fly(fromLeft)',xml); self.assertIn('wipe(left)',xml)
        self.assertIn('zoom(in)',xml); self.assertIn('flash',xml)
        self.assertIn('transition="out"',xml)
        self.assertIn('evt="onNext"',xml); self.assertIn('evt="onPrev"',xml)

    def test_each_animation_is_click_stepped_not_timed(self):
        from slideforge.pptx_builder.motion import apply_click_animation_sequence
        prs,slide,ids=self._slide()
        result=apply_click_animation_sequence(slide,[{'shape_id':x,'kind':'entrance','effect':'fade'} for x in ids])
        xml=slide._element.xml
        self.assertEqual(result['event_count'],5)
        self.assertNotIn('evt="onBegin"',xml)
        self.assertNotIn('nodeType="afterEffect"',xml)
        self.assertNotIn('delay="110"',xml)
        self.assertIn('evt="onNext"',xml)

    def test_unsupported_motion_path_is_reported_not_fabricated(self):
        from slideforge.pptx_builder.motion import apply_click_animation_sequence
        prs,slide,ids=self._slide()
        result=apply_click_animation_sequence(slide,[{'shape_id':ids[0],'kind':'motion_path','effect':'custom_path'}])
        self.assertFalse(result['declared'])
        self.assertEqual(result['skipped'][0]['reason'],'unsupported_effect')
        self.assertNotIn('p:timing',slide._element.xml)

    def test_unknown_shape_target_is_skipped_safely(self):
        from slideforge.pptx_builder.motion import apply_click_animation_sequence
        prs,slide,ids=self._slide()
        result=apply_click_animation_sequence(slide,[{'shape_id':9999,'kind':'entrance','effect':'fade'}])
        self.assertFalse(result['declared'])
        self.assertEqual(result['skipped'][0]['reason'],'unknown_shape_id')

    def test_event_duration_is_bounded(self):
        from slideforge.pptx_builder.motion import apply_click_animation_sequence
        prs,slide,ids=self._slide()
        result=apply_click_animation_sequence(slide,[{'shape_id':ids[0],'kind':'entrance','effect':'fade','duration_ms':9000}])
        self.assertEqual(result['events'][0]['duration_ms'],3000)

    def test_click_policy_inspector_rejects_timed_advance(self):
        from slideforge.pptx_builder.interaction import inspect_interaction_policy
        from zipfile import ZipFile, ZIP_DEFLATED
        prs,slide,ids=self._slide()
        apply_transition(slide,{'effect':'fade'})
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'timed.pptx'; prs.save(path)
            with ZipFile(path,'a',ZIP_DEFLATED) as z:
                name='ppt/slides/slide1.xml'; raw=z.read(name).decode()
                raw=raw.replace('advClick="1"','advClick="1" advTm="5000"')
                z.writestr(name,raw)
            report=inspect_interaction_policy(path)
            self.assertFalse(report['valid'])
            self.assertTrue(any(x['code']=='TIMED_SLIDE_ADVANCE' for x in report['issues']))
