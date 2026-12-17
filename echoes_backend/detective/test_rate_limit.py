"""Offline provider and endpoint tests with a simulated monotonic clock."""
from datetime import datetime, timezone
from os import environ
from types import SimpleNamespace
from unittest.mock import call, patch

from django.test import TestCase
from django.urls import reverse

from .models import Case
from .mystery_fixture import approval, complete, configuration, response
from .test_mystery_pipeline import rejection
from .tests import create_test_case_data


def failure(delay=None, status=429, message=""):
    error = RuntimeError("private-provider-payload " + message)
    headers = {} if delay is None else {"rEtRy-AfTeR": delay}
    error.response = SimpleNamespace(status_code=status, headers=headers)
    return error


class RateLimitTests(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(environ, AI_MAX_RETRY_WAIT_SECONDS="65",
                                    AI_MAX_TOTAL_WAIT_SECONDS="120", AI_REQUEST_TIMEOUT_SECONDS="420"))
        self.provider = self.enterContext(patch("detective.views.get_provider_name", return_value="groq"))
        self.configure = self.enterContext(patch("detective.generation.pipeline.configure",
                                                 return_value=configuration()))
        self.invoke = self.enterContext(patch("detective.views.create_llm")).return_value.invoke
        self.now = 1000
        self.enterContext(patch("detective.views.perf_counter", lambda: self.now))
        self.enterContext(patch("detective.generation.pipeline.perf_counter", lambda: self.now))
        self.sleep = self.enterContext(patch("detective.generation.pipeline.sleep", side_effect=self.advance))
        self.case = complete(create_test_case_data())

    def advance(self, seconds):
        self.now += seconds

    def request(self, replies, expected=201):
        pending = iter(replies)

        def scripted(prompt, **kwargs):
            self.advance(1)
            item = next(pending)
            if isinstance(item, Exception):
                raise item
            result = response(item)
            result.usage_metadata = {"total_tokens": 123}
            return result

        self.invoke.reset_mock()
        self.sleep.reset_mock()
        self.invoke.side_effect = scripted
        before = Case.objects.count()
        with self.assertLogs("detective.views", level="INFO") as logs:
            result = self.client.post(reverse("generate_case"))
        self.assertEqual(result.status_code, expected)
        self.assertEqual(Case.objects.count(), before + (expected == 201))
        self.assertEqual(self.invoke.call_count, len(replies))
        for secret in ("private-provider-payload", "Private reconstruction", "My recollection",
                       "private-review-marker"):
            self.assertNotIn(secret, str(logs.output) + result.content.decode())
        if expected == 502:
            self.assertEqual(result.json(), {"error": "AI invocation failed. Check the Django terminal."})
        metrics = logs.records[-1].args
        self.assertEqual(metrics["provider_attempts"], len(replies))
        self.assertEqual(metrics["provider_seconds"], len(replies))
        self.assertEqual(metrics["total_seconds"], len(replies) + metrics["wait_seconds"])
        self.assertEqual(metrics["rate_limit_retries"], len(replies) - metrics["calls"])
        return metrics

    def test_no_wait_on_success(self):
        metrics = self.request([self.case, approval()])
        self.sleep.assert_not_called()
        self.assertEqual(metrics["calls"], 2)
        self.assertEqual(metrics["wait_seconds"], 0)
        self.assertEqual(metrics["verification"]["total_tokens"], 123)

    def test_verification_reuses_same_case(self):
        metrics = self.request([self.case, failure(" 7 "), approval()])
        self.configure.assert_called_once()
        self.sleep.assert_called_once_with(7)
        self.assertEqual(metrics["calls"], 2)
        self.assertEqual(metrics["verification"]["wait_seconds"], 7)
        self.assertEqual(metrics["verification"]["seconds"], 2)
        self.assertEqual(metrics["verification"]["status_code"], 429)
        self.assertEqual(self.invoke.call_args_list[1].args, self.invoke.call_args_list[2].args)
        self.assertEqual(Case.objects.get().solution, self.case["solution"])

    def test_http_date(self):
        with patch("detective.generation.rate_limit.datetime") as clock:
            clock.now.return_value = datetime(2026, 1, 1, tzinfo=timezone.utc)
            self.request([failure("Thu, 01 Jan 2026 00:00:12 GMT"), self.case, approval()])
        self.sleep.assert_called_once_with(12)

    def test_fallback_and_fractional_delay(self):
        for header, delay in ((None, 60), ("invalid", 60), ("-1", 60), ("1.25", 2)):
            with self.subTest(header=header):
                self.request([failure(header), self.case, approval()])
                self.sleep.assert_called_once_with(delay)

    def test_retry_once_per_stage_including_correction_and_reverification(self):
        change = {"solution.people.suspect_1.rounds.0.0.answer": "I was reading alone."}
        replies = [x for stage in (self.case, rejection(), change, approval())
                   for x in (failure("3"), stage)]
        metrics = self.request(replies)
        self.assertEqual(metrics["calls"], 4)
        self.assertEqual(metrics["rate_limit_retries"], 4)
        self.assertEqual(self.sleep.call_args_list, [call(3)] * 4)
        self.assertEqual(metrics["wait_seconds"], 12)
        for i, stage in enumerate(("generation", "verification", "correction", "reverification")):
            self.assertEqual(metrics[stage]["attempts"], 2)
            calls = self.invoke.call_args_list
            self.assertEqual(calls[i*2].args, calls[i*2+1].args)

    def test_second_429_or_different_failure_stops_verification(self):
        for code in (429, 503):
            with self.subTest(code=code):
                metrics = self.request([self.case, failure("4"), failure("4", code)], 502)
                self.sleep.assert_called_once_with(4)
                self.assertEqual(metrics["provider_status_code"], code)
                self.assertEqual(metrics["provider_error"], "verification")
                self.assertEqual(metrics["calls"], 2)

    def test_no_retry_for_other_errors_or_permanent_quota(self):
        daily = failure()
        daily.body = {"quotaId": "GenerateRequestsPerDayPerProject"}
        for error in (daily, failure(status=400), failure(status=401), failure(status=403),
                      failure(status=500), TimeoutError("429"), failure(message="tokens per day (TPD)"),
                      failure(message="Limit 8,000. Used 0. Requested 8,001"),
                      failure(message="Request too large")):
            with self.subTest(error=type(error)):
                self.request([error], 502)
                self.sleep.assert_not_called()

    def test_direct_status_and_used_tokens_do_not_imply_oversized_request(self):
        error = RuntimeError("Limit 8000, Used 6629, Requested 4159")
        error.status_code = 429
        self.request([self.case, error, approval()])
        self.sleep.assert_called_once_with(60)

    def test_excessive_wait(self):
        environ["AI_MAX_RETRY_WAIT_SECONDS"] = "10"
        for value in ("11", "9999", "9" * 5000):
            self.request([failure(value)], 502)
            self.sleep.assert_not_called()

    def test_cumulative_wait_limit(self):
        metrics = self.request([failure("65"), self.case, failure("56")], 502)
        self.sleep.assert_called_once_with(65)
        self.assertEqual(metrics["wait_seconds"], 65)

    def test_execution_time_consumes_deadline(self):
        environ["AI_REQUEST_TIMEOUT_SECONDS"] = "5"
        self.request([self.case, failure("4")], 502)
        self.sleep.assert_not_called()
        self.assertEqual(self.invoke.call_args.kwargs["timeout"], 4)
        environ["AI_REQUEST_TIMEOUT_SECONDS"] = "2"
        self.request([self.case, approval()], 502)

    def test_wrapped_gemini_error_and_single_sdk_attempt(self):
        self.provider.return_value = "gemini"
        wrapped = RuntimeError("private-provider-payload")
        wrapped.__cause__ = failure("0")
        self.request([wrapped, self.case, approval()])
        self.sleep.assert_not_called()
        for invocation in self.invoke.call_args_list:
            self.assertEqual(invocation.kwargs["max_retries"], 1)
