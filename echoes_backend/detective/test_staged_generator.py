"""Offline staged generation through the real draft parsers, validators and assembler."""
import json
import sys
from copy import deepcopy
from dataclasses import asdict, replace
from random import Random
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import call, patch

from .canonical_test_fixture import ARTWORK, NARRATIVE, mystery_fixture
from .generation import staged_generator as pipeline
from .generation.canonical import CanonicalMystery
from .generation.canonical_validator import validate_canonical_mystery
from .test_fact_draft import gallery_facts
from .test_narrative_draft import gallery_draft
from .test_staged_prompts import gallery_suspects, section, seeded_inputs
from .tests import create_test_case_data
from .views import build_public_data


SECRET = "simulated-key-DO-NOT-LOG"
TOKENS = ("input_tokens", "output_tokens", "total_tokens", "reasoning_tokens")


def response(content, finish="STOP", usage=None, **metadata):
    return SimpleNamespace(content=content, usage_metadata=usage,
                           response_metadata=dict(finish_reason=finish, **metadata))


def counts(metrics):
    return tuple(getattr(metrics, name) for name in TOKENS)


class StagedGeneratorTests(TestCase):
    def setUp(self):
        self.narrative = gallery_draft()
        self.facts = gallery_facts(self.narrative)
        self.inputs = dict(narrative=NARRATIVE, artwork=ARTWORK, suspect_configurations=gallery_suspects())
        self.first = response(self.narrative.to_json(), usage={
            "input_tokens": 101, "output_tokens": 42, "total_tokens": 143,
            "output_token_details": {"reasoning": 7},
        })
        self.second = response(self.facts.to_json(), "stop", token_usage={
            "prompt_tokens": 203, "completion_tokens": 84,
            "completion_tokens_details": {"reasoning_tokens": 9},
        })
        self.provider = self.enterContext(patch.object(pipeline, "get_provider_name", return_value="groq"))
        self.factory = self.enterContext(patch.object(pipeline, "create_llm"))
        self.invoke = self.factory.return_value.invoke
        self.invoke.side_effect = [self.first, self.second]

    def generate(self, **changes):
        return pipeline.generate_staged_canonical_mystery(**(self.inputs | changes))

    def assert_failure(self, result, stage, calls):
        self.assertFalse(result.is_successful)
        self.assertIsNone(result.mystery)
        self.assertEqual(result.failure_stage, stage)
        self.assertTrue(result.errors)
        self.assertTrue(all(isinstance(e, str) and e.strip() for e in result.errors))
        self.assertNotIn(SECRET, repr(asdict(result)))
        self.assertEqual(result.metrics.provider_invocations, calls)
        self.assertEqual(self.invoke.call_count, calls)
        self.assertGreaterEqual(result.metrics.total_seconds, 0)

    def test_two_requests_through_real_pipeline(self):
        before = deepcopy(self.inputs)
        result = self.generate()
        self.assertTrue(result.is_successful, result.errors)
        self.assertEqual(self.inputs, before)
        self.provider.assert_called_once_with()
        self.factory.assert_called_once_with("groq")
        self.assertEqual(self.invoke.call_count, 2)
        self.assertEqual(result.metrics.provider_invocations, 2)
        suspects = self.inputs["suspect_configurations"]
        self.assertEqual(self.invoke.call_args_list, [
            call(pipeline.build_narrative_prompt(NARRATIVE, ARTWORK, suspects)),
            call(pipeline.build_fact_prompt(self.narrative, NARRATIVE, ARTWORK, suspects)),
        ])
        second_prompt = self.invoke.call_args_list[1].args[0]
        self.assertEqual(section(second_prompt, "AUTHORITATIVE NARRATIVE FOUNDATION"), self.narrative.to_dict())
        self.assertEqual(result.narrative_draft, self.narrative)
        self.assertEqual(result.investigation_draft, self.facts)
        self.assertEqual(result.narrative_configuration, NARRATIVE)
        self.assertEqual(result.artwork_configuration, ARTWORK)
        self.assertEqual(result.suspect_configurations, suspects)
        expected = mystery_fixture()
        expected.crime.motive = self.narrative.crime.motive_explanation
        self.assertEqual(result.mystery, expected)
        self.assertEqual(result.mystery.crime.culprit_id, NARRATIVE.culprit_id)
        self.assertEqual(validate_canonical_mystery(result.mystery, NARRATIVE, ARTWORK).errors, [])
        self.assertEqual(CanonicalMystery.from_json(result.mystery.to_json()), result.mystery)
        self.assertIsNone(result.narrative_raw_response)
        self.assertIsNone(result.investigation_raw_response)

    def test_seeded_automatic_configuration(self):
        # Stop at the first response to avoid pairing random settings with Gallery Duet.
        self.invoke.side_effect = [response(""), response("")]
        expected = seeded_inputs(42)
        for _ in range(2):
            self.invoke.reset_mock()
            result = pipeline.generate_staged_canonical_mystery(rng=Random(42))
            self.assert_failure(result, "narrative_response", 1)
            self.assertEqual((result.narrative_configuration, result.artwork_configuration,
                              result.suspect_configurations), expected)
            self.invoke.assert_called_once_with(pipeline.build_narrative_prompt(*expected))

    def test_configuration_rejections_precede_provider_setup(self):
        suspects = self.inputs["suspect_configurations"]
        for change in [
            dict(narrative=replace(NARRATIVE, year=1950)), dict(narrative={}),
            dict(artwork=replace(ARTWORK, evidence_image_ids=())), dict(artwork={}),
            dict(suspect_configurations=suspects[::-1]),
            dict(suspect_configurations=(replace(suspects[0], age=True), *suspects[1:])),
        ]:
            with self.subTest(change=change):
                result = self.generate(**change)
                self.assert_failure(result, "configuration", 0)
                self.assertEqual(counts(result.metrics), (None,) * 4)
                self.provider.assert_not_called()
                self.factory.assert_not_called()

    def test_provider_configuration_failure(self):
        self.provider.side_effect = pipeline.ProviderConfigurationError(SECRET)
        result = self.generate()
        self.assert_failure(result, "provider_configuration", 0)
        self.factory.assert_not_called()

    def test_provider_initialization_failure(self):
        for error, stage in [(pipeline.ProviderConfigurationError(SECRET), "provider_configuration"),
                             (RuntimeError(SECRET), "provider_initialization")]:
            with self.subTest(stage=stage):
                self.factory.side_effect = error
                result = self.generate()
                self.assert_failure(result, stage, 0)
                self.assertEqual(result.metrics.provider, "groq")

    def check_stage_failure(self, stage, suffix, bad_response, diagnostic):
        first_stage = stage == "narrative"
        self.invoke.reset_mock()
        self.invoke.side_effect = [bad_response] if first_stage else [self.first, bad_response]
        with patch.object(pipeline, "assemble_canonical_mystery") as assemble, \
                patch.object(pipeline, "build_fact_prompt", wraps=pipeline.build_fact_prompt) as prompt:
            result = self.generate(capture_raw_response=True)
            assemble.assert_not_called()
            self.assertEqual(prompt.call_count, 0 if first_stage else 1)
        self.assert_failure(result, f"{stage}_{suffix}", 1 if first_stage else 2)
        self.assertIn(diagnostic, "\n".join(result.errors))
        self.assertIsNone(result.investigation_draft)
        self.assertEqual(result.narrative_draft, None if first_stage else self.narrative)
        if first_stage:
            self.assertIsNone(result.metrics.investigation)
            self.assertIsNone(result.investigation_raw_response)
        else:
            self.assertEqual(result.narrative_raw_response, self.first.content)
        content = getattr(bad_response, "content", None)
        captured = content if isinstance(content, str) else None
        self.assertEqual(getattr(result, stage + "_raw_response"), captured)
        metrics = getattr(result.metrics, stage)
        self.assertEqual(metrics.response_characters, len(captured or ""))
        self.assertGreaterEqual(metrics.total_seconds, 0)
        if suffix == "response_truncated":
            self.assertEqual(metrics.finish_reason, bad_response.response_metadata["finish_reason"])

    def test_request_errors_and_unsupported_responses(self):
        for stage in ("narrative", "investigation"):
            for bad, suffix, diagnostic in [
                (RuntimeError(SECRET), "provider_invocation", "RuntimeError"),
                (response(" \n"), "response", "empty content"),
                (response([{"text": "unsupported"}]), "response", "must contain text"),
                *((response("{", reason), "response_truncated", "token limit")
                  for reason in ("length", "MAX_TOKENS", "FinishReason.MAX_TOKENS")),
            ]:
                with self.subTest(stage=stage, suffix=suffix, diagnostic=diagnostic):
                    self.check_stage_failure(stage, suffix, bad, diagnostic)

    def test_schema_and_json_failures(self):
        for stage, draft, key in [("narrative", self.narrative, "title"),
                                  ("investigation", self.facts, "facts")]:
            missing = draft.to_dict()
            del missing[key]
            wrong = draft.to_dict()
            if stage == "narrative":
                wrong["victim"]["age"] = True
            else:
                wrong["facts"][0]["statement"] = False
            for raw, diagnostic in [
                ("{", "Invalid JSON"), (json.dumps(missing), "Missing required fields"),
                (json.dumps(dict(draft.to_dict(), extra=1)), "Unexpected fields"),
                (json.dumps(wrong), "received bool"), ("[" * 5000 + "]" * 5000, "JSON nesting"),
            ]:
                with self.subTest(stage=stage, diagnostic=diagnostic):
                    self.check_stage_failure(stage, "parsing", response(raw), diagnostic)

    def test_oversized_integers(self):
        limit = sys.get_int_max_str_digits()
        if not limit:
            self.skipTest("Python integer conversion limit disabled")
        for stage in ("narrative", "investigation"):
            with self.subTest(stage=stage):
                self.check_stage_failure(stage, "parsing", response("9" * (limit + 1)), "JSON decoding failed")

    def test_structural_validation_failures(self):
        self.check_stage_failure("narrative", "validation", response(replace(self.narrative, timeline=[]).to_json()),
                                 "Invalid number of events")
        self.check_stage_failure("investigation", "validation", response(replace(self.facts, evidence=[]).to_json()),
                                 "Expected 5 items")

    def test_narrative_prompt_stops_before_first_invocation(self):
        with patch.object(pipeline, "build_narrative_prompt", side_effect=pipeline.CanonicalPromptError("bad input")), \
                patch.object(pipeline, "build_fact_prompt") as second, \
                patch.object(pipeline, "assemble_canonical_mystery") as assemble:
            result = self.generate()
        self.assert_failure(result, "narrative_prompt", 0)
        second.assert_not_called()
        assemble.assert_not_called()
        self.assertIsNone(result.narrative_draft)
        self.assertIsNone(result.investigation_draft)

    def test_investigation_prompt_failure_retains_only_completed_request_usage(self):
        with patch.object(pipeline, "build_fact_prompt", side_effect=pipeline.CanonicalPromptError("bad input")), \
                patch.object(pipeline, "assemble_canonical_mystery") as assemble:
            result = self.generate(capture_raw_response=True)
        self.assert_failure(result, "investigation_prompt", 1)
        assemble.assert_not_called()
        self.assertEqual(result.narrative_draft, self.narrative)
        self.assertEqual(result.narrative_raw_response, self.first.content)
        self.assertIsNone(result.investigation_draft)
        self.assertIsNone(result.investigation_raw_response)
        self.assertEqual(counts(result.metrics.narrative), (101, 42, 143, 7))
        self.assertEqual(counts(result.metrics), (101, 42, 143, 7))

    def test_assembly_stages_preserve_accepted_drafts(self):
        for stage in ("draft_validation", "suspect_configuration", "canonical_validation"):
            with self.subTest(stage=stage):
                self.invoke.reset_mock()
                self.invoke.side_effect = [self.first, self.second]
                error = pipeline.CanonicalAssemblyError(stage, ["rejected"])
                with patch.object(pipeline, "assemble_canonical_mystery", side_effect=error):
                    result = self.generate()
                self.assert_failure(result, "assembly_" + stage, 2)
                self.assertEqual(result.errors, ["rejected"])
                self.assertEqual(result.narrative_draft, self.narrative)
                self.assertEqual(result.investigation_draft, self.facts)

    def test_stage_and_aggregate_metrics(self):
        result = self.generate()
        self.assertTrue(result.is_successful, result.errors)
        metrics = result.metrics
        self.assertEqual(metrics.provider, "groq")
        for stage, invocation, reply, expected in [
            (metrics.narrative, self.invoke.call_args_list[0], self.first, (101, 42, 143, 7)),
            (metrics.investigation, self.invoke.call_args_list[1], self.second, (203, 84, 287, 9)),
        ]:
            prompt = invocation.args[0]
            self.assertEqual(stage.provider, "groq")
            self.assertEqual(stage.prompt_characters, len(prompt))
            self.assertEqual(stage.prompt_words, len(prompt.split()))
            self.assertEqual(stage.response_characters, len(reply.content))
            self.assertEqual(stage.finish_reason, reply.response_metadata["finish_reason"])
            self.assertEqual(counts(stage), expected)
            parts = [stage.prompt_seconds, stage.provider_seconds, stage.parsing_seconds, stage.validation_seconds]
            self.assertTrue(all(value >= 0 for value in parts))
            self.assertGreaterEqual(stage.total_seconds, sum(parts))
        self.assertEqual(counts(metrics), (304, 126, 430, 16))
        self.assertEqual(metrics.provider_seconds,
                         metrics.narrative.provider_seconds + metrics.investigation.provider_seconds)
        parts = [metrics.configuration_seconds, metrics.provider_initialization_seconds,
                 metrics.narrative.total_seconds, metrics.investigation.total_seconds, metrics.assembly_seconds]
        self.assertTrue(all(value >= 0 for value in parts))
        self.assertGreaterEqual(metrics.total_seconds, sum(parts))
        serialized = asdict(metrics)
        self.assertEqual(serialized["narrative"]["total_tokens"], 143)
        self.assertEqual(serialized["investigation"]["total_tokens"], 287)
        # Computed properties are absent from the current diagnostic export.
        self.assertTrue(set(TOKENS).isdisjoint(serialized))

    def test_missing_and_partial_usage(self):
        for usage, expected in [(None, (None,) * 4), ({"input_tokens": 0}, (101, None, None, None))]:
            with self.subTest(usage=usage):
                self.invoke.reset_mock()
                self.invoke.side_effect = [self.first, response(self.second.content, usage=usage)]
                result = self.generate()
                self.assertTrue(result.is_successful, result.errors)
                self.assertEqual(counts(result.metrics), expected)
                self.assertIsNone(result.metrics.investigation.total_tokens)

    def test_attempted_second_request_without_usage_keeps_totals_unknown(self):
        self.invoke.side_effect = [self.first, RuntimeError(SECRET)]
        result = self.generate()
        self.assert_failure(result, "investigation_provider_invocation", 2)
        self.assertEqual(counts(result.metrics), (None,) * 4)

    def test_raw_capture_and_private_projection(self):
        result = self.generate(capture_raw_response=True)
        self.assertTrue(result.is_successful, result.errors)
        self.assertEqual(result.narrative_raw_response, self.first.content)
        self.assertEqual(result.investigation_raw_response, self.second.content)
        for name in ("narrative_raw_response", "investigation_raw_response", "narrative_draft", "investigation_draft"):
            self.assertNotIn(name + "=", repr(result))
        # asdict includes private fields. Exercise the existing public allowlist independently.
        private = asdict(result)
        self.assertEqual(private["narrative_raw_response"], self.first.content)
        self.assertEqual(private["investigation_draft"], self.facts.to_dict())
        case = create_test_case_data()
        self.assertEqual(build_public_data(case | private), build_public_data(case))
        self.assertEqual(build_public_data(private), {"victim": None, "suspects": [], "clues": []})

    def test_rejected_raw_content_is_opt_in(self):
        self.invoke.side_effect = [self.first, response("invalid-json-marker")]
        result = self.generate()
        self.assert_failure(result, "investigation_parsing", 2)
        self.assertIsNone(result.narrative_raw_response)
        self.assertIsNone(result.investigation_raw_response)
        self.assertNotIn("invalid-json-marker", repr(result))
