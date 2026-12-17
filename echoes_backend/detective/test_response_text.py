"""Offline extraction contracts and provider-boundary integration regressions."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from .ai_provider import extract_response_text
from .canonical_test_fixture import ARTWORK, NARRATIVE, mystery_fixture
from .generation import canonical_generator, staged_generator
from .test_fact_draft import gallery_facts
from .test_narrative_draft import gallery_draft
from .test_staged_generator import response
from .test_staged_prompts import gallery_suspects


def text_block(text):
    return {"type": "text", "text": text}


class ResponseTextTests(TestCase):
    def test_plain_strings(self):
        for content in ("plain text", "", "  \r\n"):
            with self.subTest(content=content):
                self.assertEqual(extract_response_text(response(content)), content)

    def test_observed_gemini_block(self):
        content = [{"type": "text", "text": '{"title": "Example"}'}]
        self.assertEqual(extract_response_text(response(content)), '{"title": "Example"}')

    def test_ordered_blocks_preserve_exact_json(self):
        raw = ' \r\n{\t"title" : "Noël \\u2014 \\"Example\\"", "n": 1.00 }\n '
        blocks = [text_block(raw[:12]), text_block(raw[12:19]), text_block(raw[19:])]
        before = deepcopy(blocks)
        self.assertEqual(extract_response_text(response(blocks)), raw)
        self.assertEqual(blocks, before)

    def test_reasoning_is_excluded(self):
        blocks = [text_block("before"), {"type": "reasoning", "text": "private"}, text_block("after")]
        self.assertEqual(extract_response_text(response(blocks)), "beforeafter")

    def test_string_lists_and_mixed_fragments(self):
        for blocks in (["A", " ", "B"], ["A", text_block(" "), "B"]):
            with self.subTest(blocks=blocks):
                self.assertEqual(extract_response_text(response(blocks)), "A B")

    def test_empty_and_reasoning_only_lists(self):
        for blocks in ([], [{"type": "reasoning", "text": "private"}]):
            with self.subTest(blocks=blocks):
                self.assertIsNone(extract_response_text(response(blocks)))

    def test_missing_or_unsupported_content(self):
        self.assertIsNone(extract_response_text(SimpleNamespace()))
        for value in (None, 42, False, b"{}", text_block("{}"), ("{}",), [42], [{"text": "untyped"}]):
            with self.subTest(value=value):
                self.assertIsNone(extract_response_text(response(value)))

    def test_malformed_text_block_invalidates_whole_response(self):
        for bad in ({"type": "text"}, text_block(None), text_block(1), text_block([])):
            with self.subTest(bad=bad):
                self.assertIsNone(extract_response_text(response([text_block("{"), bad, text_block("}")])))


class StructuredGenerationTests(TestCase):
    def setUp(self):
        self.narrative = gallery_draft()
        self.facts = gallery_facts(self.narrative)
        self.case = mystery_fixture()
        self.stdout = self.enterContext(redirect_stdout(StringIO()))

    def generate(self, module, *replies, capture=False):
        with patch.object(module, "get_provider_name", return_value="gemini"), \
                patch.object(module, "create_llm") as factory:
            invoke = factory.return_value.invoke
            invoke.side_effect = replies
            inputs = dict(narrative=NARRATIVE, artwork=ARTWORK, capture_raw_response=capture)
            if module is staged_generator:
                result = module.generate_staged_canonical_mystery(
                    **inputs, suspect_configurations=gallery_suspects()
                )
            else:
                result = module.generate_canonical_mystery(**inputs)
        factory.assert_called_once_with("gemini")
        self.assertEqual(result.metrics.provider, "gemini")
        return result, invoke.call_count

    def test_monolithic_structured_success(self):
        result, calls = self.generate(canonical_generator, response([text_block(self.case.to_json())]))
        self.assertEqual(calls, 1)
        self.assertTrue(result.is_successful, result.errors)
        self.assertEqual(result.mystery, self.case)
        self.assertIsNone(result.raw_response)

    def test_both_stages_structured_success(self):
        result, calls = self.generate(
            staged_generator, response([text_block(self.narrative.to_json())]),
            response([text_block(self.facts.to_json())]), capture=True,
        )
        self.assertTrue(result.is_successful, (result.failure_stage, result.errors))
        self.assertEqual(calls, 2)
        self.assertEqual(result.metrics.provider_invocations, 2)
        self.assertEqual(result.narrative_draft, self.narrative)
        self.assertEqual(result.investigation_draft, self.facts)
        self.case.crime.motive = self.narrative.crime.motive_explanation
        self.assertEqual(result.mystery, self.case)
        self.assertEqual(result.narrative_raw_response, self.narrative.to_json())
        self.assertEqual(result.investigation_raw_response, self.facts.to_json())

    def test_structured_investigation_after_plain_narrative(self):
        # Reach stage two even if structured narrative processing regresses.
        result, calls = self.generate(
            staged_generator, response(self.narrative.to_json()),
            response([text_block(self.facts.to_json())]), capture=True,
        )
        self.assertEqual(calls, 2)
        self.assertTrue(result.is_successful, (result.failure_stage, result.errors))
        self.assertEqual(result.investigation_draft, self.facts)
        self.assertEqual(result.investigation_raw_response, self.facts.to_json())

    def test_capture_measures_only_normalized_text(self):
        raw = " \r\n" + self.case.to_json() + "\t "
        blocks = [text_block(raw[:20]), {"type": "reasoning", "text": "private"}, text_block(raw[20:])]
        result, calls = self.generate(canonical_generator, response(blocks), capture=True)
        self.assertEqual(calls, 1)
        self.assertEqual(result.metrics.response_characters, len(raw))
        self.assertEqual(result.raw_response, raw)
        self.assertEqual(result.mystery, self.case)

    def test_normalized_raw_capture_before_parsing(self):
        raw = '  {"title": "Example"}\n'
        reply = response([text_block(raw[:9]), text_block(raw[9:])])
        single, _ = self.generate(canonical_generator, reply, capture=True)
        first, _ = self.generate(staged_generator, reply, capture=True)
        second, _ = self.generate(staged_generator, response(self.narrative.to_json()), reply, capture=True)
        self.assertEqual(
            (single.raw_response, first.narrative_raw_response, second.investigation_raw_response),
            (raw, raw, raw),
        )

    def check_rejection(self, raw, finish, expected):
        for stage in ("monolithic", "narrative", "investigation"):
            with self.subTest(stage=stage):
                reply = response([text_block(raw)], finish)
                if stage == "monolithic":
                    result, calls = self.generate(canonical_generator, reply, capture=True)
                    captured = result.raw_response
                    metrics = result.metrics
                    failure = expected
                else:
                    prefix = [response(self.narrative.to_json())] if stage == "investigation" else []
                    result, calls = self.generate(staged_generator, *prefix, reply, capture=True)
                    captured = getattr(result, stage + "_raw_response")
                    metrics = getattr(result.metrics, stage)
                    failure = stage + "_" + expected
                    self.assertIsNone(result.investigation_draft)
                    self.assertEqual(result.narrative_draft, self.narrative if prefix else None)
                self.assertEqual(calls, 2 if stage == "investigation" else 1)
                self.assertFalse(result.is_successful)
                self.assertIsNone(result.mystery)
                self.assertEqual(metrics.finish_reason, finish)
                self.assertEqual(result.failure_stage, failure)
                self.assertEqual(captured, raw)
                self.assertEqual(metrics.response_characters, len(raw))

    def test_malformed_json_reaches_parser(self):
        self.check_rejection(' {"title": ', "STOP", "parsing")

    def test_truncation_takes_priority_over_parsing(self):
        self.check_rejection('{"title":', "MAX_TOKENS", "response_truncated")

    def test_no_private_block_preview_when_capture_disabled(self):
        marker = "synthetic-private-reasoning"
        blocks = [{"type": "reasoning", "text": marker}, text_block("{")]
        result, calls = self.generate(staged_generator, response(blocks))
        self.assertEqual(calls, 1)
        self.assertIsNone(result.narrative_raw_response)
        self.assertNotIn(marker, self.stdout.getvalue())
