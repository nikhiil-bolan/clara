from unittest.mock import AsyncMock, patch

from django.test import TestCase, override_settings
from rest_framework.test import APIClient


@override_settings(REST_FRAMEWORK={
    "DEFAULT_AUTHENTICATION_CLASSES": ["accounts.authentication.CLARAJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_THROTTLE_RATES": {"guest_ai": "100/hour"},
})
class GuestProcessingTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = "/api/v1/processing/jobs/guest"
        self.payload = {
            "feature": "ai_remover",
            "input_text": "A short piece of text for a guest operation.",
        }

    @patch("processing.views.run_feature", new_callable=AsyncMock)
    def test_guest_humanizer_returns_real_pipeline_result(self, run_feature):
        run_feature.return_value = (
            "A clearer version of the supplied text.",
            {"provider": "anthropic", "feature": "ai_remover"},
        )
        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "completed")
        self.assertEqual(response.data["output_text"], "A clearer version of the supplied text.")
        run_feature.assert_awaited_once_with("ai_remover", self.payload["input_text"])

    @patch("processing.views.run_feature", new_callable=AsyncMock)
    def test_guest_detector_returns_assessment_metadata(self, run_feature):
        run_feature.return_value = (
            None,
            {"label": "uncertain", "confidence": "low", "interpretation": "Not proof of authorship."},
        )
        response = self.client.post(
            self.url,
            {"feature": "ai_detector", "input_text": "A sample paragraph."},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["output_text"])
        self.assertEqual(response.data["result_metadata"]["label"], "uncertain")

    @patch("processing.views.run_feature", new_callable=AsyncMock)
    def test_guest_limit_rejects_251_words_before_inference(self, run_feature):
        payload = {"feature": "ai_remover", "input_text": " ".join(["word"] * 251)}
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, 400)
        run_feature.assert_not_awaited()

    @patch("processing.views.run_feature", new_callable=AsyncMock)
    def test_guest_limit_allows_exactly_250_words(self, run_feature):
        run_feature.return_value = ("ok", {"provider": "anthropic"})
        payload = {"feature": "ai_remover", "input_text": " ".join(["word"] * 250)}
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["word_count"], 250)

    @patch("processing.views.run_feature", new_callable=AsyncMock)
    def test_invalid_feature_is_rejected(self, run_feature):
        response = self.client.post(
            self.url,
            {"feature": "unknown", "input_text": "Hello world"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        run_feature.assert_not_awaited()

    @patch("processing.views.run_feature", new_callable=AsyncMock)
    def test_provider_not_configured_returns_service_unavailable(self, run_feature):
        from services.model_gateway import ModelNotConfigured
        run_feature.side_effect = ModelNotConfigured("missing")
        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, 503)
