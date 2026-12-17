"""Exercise production stage options with the installed Groq adapter and a mocked SDK."""
import json
import os
from unittest.mock import Mock, call, patch

from django.test import TestCase
from django.urls import reverse

from .ai_provider import create_llm, groq_stage_temperature
from .caseConstraints import GROQ_MODEL
from .models import Case
from .mystery_fixture import approval, complete, configuration, response
from .test_mystery_pipeline import rejection
from .test_rate_limit import failure
from .tests import create_test_case_data


STAGES = ("generation", "verification", "correction", "reverification")
DEFAULTS = [0.8, 0.2, 0.3, 0.2]


def sdk_reply(value):
    message = {"role": "assistant", "content": json.dumps(value)}
    return {"choices": [{"message": message, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70}}


class StageTemperatureTests(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, AI_VERIFICATION_MAX_TOKENS="1500",
                                    AI_MAX_RETRY_WAIT_SECONDS="65", AI_MAX_TOTAL_WAIT_SECONDS="120",
                                    AI_REQUEST_TIMEOUT_SECONDS="420"))
        for stage in STAGES:
            os.environ.pop(f"AI_{stage.upper()}_TEMPERATURE", None)
        self.enterContext(patch("detective.generation.pipeline.configure", return_value=configuration()))
        self.provider = self.enterContext(patch("detective.views.get_provider_name", return_value="groq"))
        self.factory = self.enterContext(patch("detective.views.create_llm"))
        self.sleep = self.enterContext(patch("detective.generation.pipeline.sleep"))
        self.case = complete(create_test_case_data())
        self.replies = [self.case, rejection("suspects.0.profile"),
                        {"suspects.0.profile": "A former clerk."}, approval()]

    def groq_sdk(self):
        with patch.dict(os.environ, GROQ_API_KEY="offline-test-only"):
            self.model = create_llm("groq")
        self.factory.return_value = self.model
        return self.enterContext(patch.object(self.model.client, "create"))

    def request_case(self, status=201):
        with self.assertLogs("detective.views", level="INFO") as logs:
            result = self.client.post(reverse("generate_case"), {}, content_type="application/json")
        self.assertEqual(result.status_code, status)
        self.assertEqual(Case.objects.count(), int(status == 201))
        self.factory.assert_called_once_with(self.provider.return_value)
        for marker in ("offline-test-only", "Private reconstruction", "My recollection",
                       "private-provider-payload", "private-review-marker"):
            self.assertNotIn(marker, str(logs.output) + result.content.decode())
        return logs.records[-1].args

    def test_default_temperatures_at_groq_sdk_and_in_metrics(self):
        sdk = self.groq_sdk()
        sdk.side_effect = [sdk_reply(item) for item in self.replies]
        metrics = self.request_case()
        requests = [c.kwargs for c in sdk.call_args_list]
        self.assertEqual([p["temperature"] for p in requests], DEFAULTS)
        self.assertEqual([p["max_tokens"] for p in requests], [12000, 1500, 12000, 1500])
        self.assertEqual([metrics[s]["temperature"] for s in STAGES], DEFAULTS)
        for stage, params in zip(STAGES, requests):
            self.assertEqual(params["model"], GROQ_MODEL)
            self.assertEqual(params["reasoning_effort"], "low")
            self.assertEqual(params["response_format"], {"type": "json_object"})
            self.assertEqual(params["timeout"], 180)
            self.assertEqual(metrics[stage]["output_token_budget"], params["max_tokens"])
            self.assertEqual(metrics[stage]["total_tokens"], 70)
            self.assertEqual(metrics[stage]["finish_reason"], "stop")
        self.assertEqual(metrics["calls"], 4)
        self.assertEqual(metrics["provider_attempts"], 4)
        self.assertEqual(metrics["reverification"]["verdict"], "PASS")
        self.assertTrue(metrics["accepted"])
        self.assertEqual(self.model.temperature, 0.2)
        self.assertEqual(self.model.max_tokens, 12000)
        self.sleep.assert_not_called()

    def test_overrides_include_zero_and_upper_bound_without_mutating_client(self):
        os.environ.update(AI_GENERATION_TEMPERATURE="2.0", AI_VERIFICATION_TEMPERATURE="0",
                          AI_CORRECTION_TEMPERATURE="0.55", AI_REVERIFICATION_TEMPERATURE="1")
        sdk = self.groq_sdk()
        sdk.side_effect = [sdk_reply(item) for item in self.replies]
        metrics = self.request_case()
        expected = [2.0, 0.0, 0.55, 0.0]
        self.assertEqual([c.kwargs["temperature"] for c in sdk.call_args_list], expected)
        self.assertEqual([metrics[s]["temperature"] for s in STAGES], expected)
        self.assertEqual(self.model.temperature, 0.2)

    def test_bad_values_fall_back_to_each_stage_default(self):
        for value in ("", " ", "invalid", "NaN", "inf", "-Infinity", "1e999", "-0.01", "2.01"):
            with self.subTest(value=value):
                for stage in STAGES[:3]:
                    os.environ[f"AI_{stage.upper()}_TEMPERATURE"] = value
                self.assertEqual([groq_stage_temperature(s) for s in STAGES], DEFAULTS)

    def test_retries_reuse_original_temperature_and_budget(self):
        sdk = self.groq_sdk()
        sdk.side_effect = [item for reply in self.replies for item in (failure("2"), sdk_reply(reply))]
        self.sleep.side_effect = lambda _: os.environ.update(AI_GENERATION_TEMPERATURE="1.7")
        metrics = self.request_case()
        self.assertEqual(self.sleep.call_args_list, [call(2)] * 4)
        self.assertEqual([c.kwargs["temperature"] for c in sdk.call_args_list],
                         [t for t in DEFAULTS for _ in range(2)])
        self.assertEqual([c.kwargs["max_tokens"] for c in sdk.call_args_list],
                         [12000, 12000, 1500, 1500, 12000, 12000, 1500, 1500])
        self.assertEqual(metrics["calls"], 4)
        self.assertEqual(metrics["provider_attempts"], 8)
        self.assertEqual(metrics["rate_limit_retries"], 4)
        self.assertEqual(metrics["wait_seconds"], 8)

    def test_gemini_ignores_groq_temperature_overrides(self):
        self.provider.return_value = "gemini"
        os.environ.update(AI_GENERATION_TEMPERATURE="1", AI_VERIFICATION_TEMPERATURE="0",
                          AI_CORRECTION_TEMPERATURE="2")
        client = self.factory.return_value = Mock(temperature=0.2)
        client.invoke.side_effect = [response(item) for item in self.replies]
        metrics = self.request_case()
        self.assertEqual([metrics[s]["temperature"] for s in STAGES], [0.2] * 4)
        self.assertEqual(client.invoke.call_count, 4)
        for stage, invocation in zip(STAGES, client.invoke.call_args_list):
            expected = {"timeout": 180, "max_retries": 1}
            if stage in ("verification", "reverification"):
                expected["max_output_tokens"] = 1500
            self.assertEqual(invocation.kwargs, expected)

    def test_failed_mandatory_review_never_persists(self):
        sdk = self.groq_sdk()
        sdk.side_effect = [sdk_reply(self.case), sdk_reply(dict(approval(), support="No citations."))]
        metrics = self.request_case(502)
        self.assertEqual(metrics["stage"], "verification")
        self.assertEqual(metrics["calls"], 2)
        self.assertEqual([c.kwargs["temperature"] for c in sdk.call_args_list], [0.8, 0.2])
        self.assertNotIn("accepted", metrics)
