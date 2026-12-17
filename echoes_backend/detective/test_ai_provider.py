import json
import os
import runpy
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .ai_provider import ProviderConfigurationError, create_llm, get_provider_name
from .caseConstraints import GEMINI_MODEL, GROQ_MODEL
from .models import Case
from .tests import create_test_case_data
from .mystery_fixture import approval, complete, configuration, response


KEYS = {"GOOGLE_API_KEY": "fake-google-marker", "GROQ_API_KEY": "fake-groq-marker"}
PRIVATE = "private-solution-marker"
CONFIG_ERROR = "AI provider is not configured correctly."


class ProviderMocks:
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, KEYS, clear=True))
        self.gemini = self.enterContext(patch("detective.ai_provider.ChatGoogleGenerativeAI"))
        self.groq = self.enterContext(patch("detective.ai_provider.ChatGroq"))


class ProviderTests(ProviderMocks, SimpleTestCase):
    def test_default_when_absent(self):
        self.assertNotIn("AI_PROVIDER", os.environ)
        self.assertEqual(get_provider_name(), "gemini")

    def test_explicit_selection_and_normalization(self):
        for provider in ("gemini", "groq"):
            for value in (provider, provider.upper(), f" \t{provider}  ", f" {provider.title()} "):
                with self.subTest(value=value):
                    os.environ["AI_PROVIDER"] = value
                    self.assertEqual(get_provider_name(), provider)

    def test_unsupported_empty_and_blank_provider(self):
        for value in ("unknown", "", "   "):
            with self.subTest(value=value):
                os.environ["AI_PROVIDER"] = value
                with self.assertRaisesMessage(ProviderConfigurationError, "Unsupported AI provider."):
                    get_provider_name()

    def test_direct_unsupported_provider(self):
        with self.assertRaisesMessage(ProviderConfigurationError, "Unsupported AI provider."):
            create_llm("unknown")
        self.gemini.assert_not_called()
        self.groq.assert_not_called()

    def test_gemini_configuration_without_invocation(self):
        del os.environ["GROQ_API_KEY"]
        self.assertIs(create_llm("gemini"), self.gemini.return_value)
        self.gemini.assert_called_once_with(
            model=GEMINI_MODEL, google_api_key=KEYS["GOOGLE_API_KEY"],
            temperature=0.2, timeout=180, max_retries=2, max_output_tokens=8196,
            response_mime_type="application/json",**{"thinking_level": "low"}
        )
        self.gemini.return_value.invoke.assert_not_called()
        self.groq.assert_not_called()

    def test_groq_configuration_without_invocation(self):
        del os.environ["GOOGLE_API_KEY"]
        self.assertIs(create_llm("groq"), self.groq.return_value)
        self.groq.assert_called_once_with(
            model=GROQ_MODEL, api_key=KEYS["GROQ_API_KEY"],
            temperature=0.2, timeout=180, max_retries=0, max_tokens=12000,
            reasoning_effort="low", model_kwargs={"response_format": {"type": "json_object"}},
        )
        self.groq.return_value.invoke.assert_not_called()
        self.gemini.assert_not_called()

    def test_missing_key_never_falls_back_to_other_provider(self):
        for provider, key in (("gemini", "GOOGLE_API_KEY"), ("groq", "GROQ_API_KEY")):
            for value in (None, ""):
                with self.subTest(provider=provider, value=value), patch.dict(os.environ):
                    if value is None:
                        del os.environ[key]
                    else:
                        os.environ[key] = value
                    with self.assertRaisesMessage(
                        ProviderConfigurationError, f"{provider.title()} API key is not configured."
                    ):
                        create_llm(provider)
        self.gemini.assert_not_called()
        self.groq.assert_not_called()

    def test_whitespace_only_key_rejected_before_construction(self):
        for provider, key in (("gemini", "GOOGLE_API_KEY"), ("groq", "GROQ_API_KEY")):
            with self.subTest(provider=provider), patch.dict(os.environ, {key: "  "}):
                with self.assertRaises(ProviderConfigurationError):
                    create_llm(provider)

    @patch("langchain_groq.ChatGroq")
    def test_groq_connection_check_import(self, constructor):
        runpy.run_module("detective.groq_connection_check", run_name="detective.groq_import")
        constructor.assert_not_called()
        constructor.return_value.invoke.assert_not_called()
        self.groq.assert_not_called()


class ProviderEndpointTests(ProviderMocks, TestCase):
    def setUp(self):
        super().setUp()
        os.environ["AI_PROVIDER"] = "groq"
        self.enterContext(patch("detective.generation.pipeline.configure", return_value=configuration()))
        self.data = complete(create_test_case_data())
        self.data["solution"]["explanation"] = PRIVATE
        for constructor in (self.gemini, self.groq):
            result = constructor.return_value.invoke.return_value
            result.content = json.dumps(self.data)
            result.response_metadata = {"finish_reason": "stop"}
            result.usage_metadata = {"total_tokens": 123}
            constructor.return_value.invoke.side_effect = [result, response(approval())]

    def post(self, status):
        with self.assertLogs("detective.views", level="DEBUG") as captured:
            response = self.client.post(reverse("generate_case"))
        logs = "\n".join(captured.output)
        for marker in (*KEYS.values(), PRIVATE):
            self.assertNotIn(marker, logs)
            self.assertNotIn(marker, response.content.decode())
        self.assertEqual(response.status_code, status)
        if status != 201:
            self.assertFalse(Case.objects.exists())
            self.assertEqual(set(response.json()), {"error"})
            self.assertTrue(response.json()["error"].strip())
        return response.json(), logs

    def test_same_public_contract_and_private_storage_for_both_providers(self):
        public = {k: v for k, v in self.data.items() if k != "solution"}
        for provider, constructor in (("gemini", self.gemini), ("groq", self.groq)):
            with self.subTest(provider=provider):
                os.environ["AI_PROVIDER"] = provider
                body, logs = self.post(201)
                self.assertIn(f"Active AI provider: {provider}", logs)
                constructor.assert_called_once()
                self.assertEqual(constructor.return_value.invoke.call_count, 2)
                self.assertIn("Critically review", constructor.return_value.invoke.call_args.args[0])
                saved = Case.objects.get(pk=body["id"])
                self.assertEqual(body, {"id": str(saved.pk), **public})
                self.assertEqual(saved.solution, self.data["solution"])
                self.assertEqual(saved.public_data, {k: public[k] for k in ("victim", "suspects", "clues")})
        self.assertEqual(Case.objects.count(), 2)

    def test_groq_missing_key(self):
        del os.environ["GROQ_API_KEY"]
        body, _ = self.post(500)
        self.assertEqual(body, {"error": CONFIG_ERROR})
        self.groq.assert_not_called()
        self.gemini.assert_not_called()

    def test_unsupported_provider(self):
        os.environ["AI_PROVIDER"] = PRIVATE
        body, _ = self.post(500)
        self.assertEqual(body, {"error": CONFIG_ERROR})
        self.groq.assert_not_called()
        self.gemini.assert_not_called()

    def test_initialization_failure(self):
        self.groq.side_effect = RuntimeError(KEYS["GROQ_API_KEY"], PRIVATE)
        body, _ = self.post(500)
        self.assertEqual(body, {"error": "AI provider initialization failed."})
        self.groq.return_value.invoke.assert_not_called()

    def test_groq_invalid_case(self):
        self.data["clues"].pop()
        self.groq.return_value.invoke.return_value.content = json.dumps(self.data)
        body, _ = self.post(502)
        self.assertEqual(body, {"error": "Generated case failed validation. Try again."})

    def test_groq_success_metadata_logs_identify_correct_provider(self):
        _, logs = self.post(201)
        self.assertNotIn("gemini", logs.lower())

    def test_groq_failures_are_provider_independent(self):
        invoke = self.groq.return_value.invoke
        for scenario, content, error in (
            ("invocation", None, RuntimeError(KEYS["GROQ_API_KEY"], PRIVATE)),
            ("empty", "  ", None),
            ("malformed", json.dumps(self.data) + "!", None),
        ):
            invoke.side_effect = error or [invoke.return_value]
            invoke.return_value.content = content
            body, logs = self.post(502)
            with self.subTest(scenario=scenario, channel="response"):
                self.assertNotRegex(body["error"].lower(), "gemini|groq")
            with self.subTest(scenario=scenario, channel="logs"):
                self.assertNotIn("gemini", logs.lower())
