import copy, json, unittest
from pathlib import Path
from slideforge.orchestrator.engine import PipelineOrchestrator, PipelineInputError, PipelineStageError, run_pipeline_file

ROOT=Path(__file__).resolve().parents[1]
SAMPLE=json.loads((ROOT/'examples/pipeline_input_8_slides.json').read_text(encoding='utf-8'))

class OrchestratorTests(unittest.TestCase):
    def test_eight_slide_end_to_end(self):
        plan=PipelineOrchestrator().run(copy.deepcopy(SAMPLE))
        self.assertEqual(plan['project_metadata']['slide_count'],8)
        self.assertEqual(len(plan['layout_map']['slide_layout_map']),8)
        self.assertEqual(len(plan['layout_variations']),8)
        self.assertEqual(plan['motion_map']['slide_count'],8)
        self.assertTrue(plan['validation']['valid'])
        self.assertEqual([x['stage'] for x in plan['execution']['stage_log']],['input_manager','dde_engine','layout_selection','layout_variation','motion_planner'])
        self.assertEqual(plan['motion_map']['verification_level'],'V0')
        self.assertEqual(plan['motion_map']['runtime_status'],'not_tested')

    def test_missing_title_rejected(self):
        data=copy.deepcopy(SAMPLE); data['slides'][0]['title']='  '
        with self.assertRaises(PipelineStageError) as ctx:
            PipelineOrchestrator().run(data)
        self.assertIn('slides[0].title', str(ctx.exception))

    def test_missing_project_and_topic_rejected(self):
        data=copy.deepcopy(SAMPLE); data['project']['title']=''; data['dde']['topic']=''
        with self.assertRaises(PipelineStageError) as ctx:
            PipelineOrchestrator().run(data)
        self.assertIn('Missing project title', str(ctx.exception))

    def test_variation_fallback_is_auditable(self):
        data=copy.deepcopy(SAMPLE); data['slides'][0]['layout_variant']='not-a-variant'
        plan=PipelineOrchestrator().run(data)
        self.assertTrue(plan['layout_variations'][0]['fallback_used'])
        self.assertEqual(plan['layout_variations'][0]['variation']['variant'],'balanced')
        self.assertEqual(plan['layout_variations'][0]['requested_variant'],'not-a-variant')

    def test_fallback_can_be_disabled(self):
        data=copy.deepcopy(SAMPLE); data['slides'][0]['layout_variant']='bad'; data['pipeline']['enable_fallbacks']=False
        with self.assertRaises(PipelineStageError) as ctx:
            PipelineOrchestrator().run(data)
        self.assertEqual(ctx.exception.stage,'layout_variation')
        self.assertIn('design_brief',ctx.exception.partial)

    def test_repeatable_module_decisions(self):
        first=PipelineOrchestrator().run(copy.deepcopy(SAMPLE))
        second=PipelineOrchestrator().run(copy.deepcopy(SAMPLE))
        self.assertEqual(first['selected_style'],second['selected_style'])
        self.assertEqual(first['layout_map']['slide_layout_map'],second['layout_map']['slide_layout_map'])
        self.assertEqual(first['layout_variations'],second['layout_variations'])
        self.assertEqual([x['incoming_transition'] for x in first['motion_map']['slides']], [x['incoming_transition'] for x in second['motion_map']['slides']])

    def test_bad_dde_payload_identifies_stage_and_preserves_partial(self):
        data=copy.deepcopy(SAMPLE); del data['dde']['style_scores']
        with self.assertRaises(PipelineStageError) as ctx:
            PipelineOrchestrator().run(data)
        self.assertEqual(ctx.exception.stage,'dde_engine')
        self.assertIn('normalized_input',ctx.exception.partial)


    def test_cli_file_runner_persists_partial_results_on_failure(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'bad.json'; out=Path(tmp)/'plan.json'; log=Path(tmp)/'log.json'
            data=copy.deepcopy(SAMPLE); del data['dde']['style_scores']
            src.write_text(json.dumps(data),encoding='utf-8')
            with self.assertRaises(PipelineStageError) as ctx:
                run_pipeline_file(src,out,log_path=log)
            partial=Path(ctx.exception.partial_output_path)
            payload=json.loads(partial.read_text(encoding='utf-8'))
            self.assertEqual(payload['failed_stage'],'dde_engine')
            self.assertIn('normalized_input',payload['partial_results'])
            self.assertTrue(log.exists())

    def test_input_defaults_slide_identity(self):
        data=copy.deepcopy(SAMPLE); data['slides'][0].pop('slide_id'); data['slides'][0].pop('slide_number')
        plan=PipelineOrchestrator().run(data)
        self.assertEqual(plan['slide_structure'][0]['slide_id'],'slide-01')
        self.assertEqual(plan['slide_structure'][0]['slide_number'],1)

if __name__=='__main__': unittest.main()
