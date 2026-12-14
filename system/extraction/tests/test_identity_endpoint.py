from types import SimpleNamespace
from unittest.mock import patch
from django.test import RequestFactory, SimpleTestCase
from extraction.views.layout_views import api_run_layout_extraction


class IdentityEndpointTests(SimpleTestCase):
    def setUp(self):
        self.request=RequestFactory().post('/api/ai/contracts/1/layout-extract/')
        self.request.user=SimpleNamespace(is_authenticated=True)

    def test_fresh_extraction_options_reach_the_real_service(self):
        request=RequestFactory().post('/api/ai/contracts/1/layout-extract/',
            data='{"force_ocr":true,"defer_colpali":true}',content_type='application/json')
        request.user=self.request.user
        with patch('extraction.services.layout_service.extract',return_value=dict(success=True)) as extract:
            self.assertEqual(api_run_layout_extraction(request,1).status_code,200)
            extract.assert_called_once_with(request.user,1,force_ocr=True,defer_colpali=True)

    def test_string_flag_cannot_silently_enable_fresh_extraction(self):
        request=RequestFactory().post('/api/ai/contracts/1/layout-extract/',
            data='{"force_ocr":"false"}',content_type='application/json')
        request.user=self.request.user
        with patch('extraction.services.layout_service.extract') as extract:
            self.assertEqual(api_run_layout_extraction(request,1).status_code,400)
            extract.assert_not_called()

    def test_busy_workflow_is_an_explicit_retryable_api_response(self):
        from extraction.services.contract_pipeline_service import WorkflowBusyError
        with patch('extraction.services.layout_service.extract',side_effect=WorkflowBusyError('Resource busy')):
            response=api_run_layout_extraction(self.request,1)
        self.assertEqual(response.status_code,409)
        self.assertEqual(response['Retry-After'],'5')
