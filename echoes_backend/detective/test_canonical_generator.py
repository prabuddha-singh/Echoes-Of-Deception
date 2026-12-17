
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from detective.imageCatalogue import EVIDENCE_IMAGE_CATALOGUE

from detective.imageCatalogue import EVIDENCE_IMAGE_CATALOGUE

from .canonical_test_fixture import (
    mystery_fixture
)

from .generation.canonical import (
    CanonicalMystery
)

from .generation.diversity import (
    NarrativeConfiguration
)

from .generation.artwork import (
    ArtworkConfiguration
)

from .generation.canonical_validator import (
    validate_canonical_mystery
)

from .generation.canonical_generator import (
    generate_canonical_mystery,
    GenerationMetrics,
    extract_response_metrics,
    read_token_count
)

from .ai_provider import (
    ProviderConfigurationError
)


GENERATOR_MODULE = (
    "detective.generation.canonical_generator"
)


class CanonicalGeneratorTests(SimpleTestCase):

    # ======================================================
    # TEST FIXTURE
    # ======================================================

    def setUp(self):

     self.mystery = mystery_fixture()

     self.assertIsInstance(
        self.mystery,
        CanonicalMystery
     )

     # Construct a matching narrative configuration.
     self.narrative = NarrativeConfiguration(
        year=self.mystery.crime.year,
        setting="Theatre",
        motive="Concealment of fraud",
        investigation_structure="Contradictory alibis",
        suspect_count=len(self.mystery.suspects),
        culprit_id=self.mystery.crime.culprit_id
     )

     # Import the existing evidence catalogue.
     from .imageCatalogue import EVIDENCE_IMAGE_CATALOGUE

     # Preserve all evidence images used by the fixture.
     selected_images = {
        evidence.image_id
        for evidence in self.mystery.evidence
     }

     # Group the complete catalogue by category.
     categories = {}

     for image_id in EVIDENCE_IMAGE_CATALOGUE:

        category = image_id.rsplit("_", 1)[0]

        categories.setdefault(
            category,
            []
        ).append(image_id)

     evidence_pool = []

     for category, image_ids in sorted(categories.items()):

        required_images = sorted(
            image_id
            for image_id in image_ids
            if image_id in selected_images
        )

        self.assertLessEqual(
            len(required_images),
            2
        )

        category_selection = list(required_images)

        for image_id in sorted(image_ids):

            if len(category_selection) == 2:
                break

            if image_id not in category_selection:

                category_selection.append(image_id)

        evidence_pool.extend(category_selection)

     # Preserve the exact portraits used by the fixture.
     suspect_portraits = tuple(
        suspect.image_id
        for suspect in self.mystery.suspects
     )

     self.artwork = ArtworkConfiguration(
        evidence_image_ids=tuple(evidence_pool),
        suspect_image_ids=suspect_portraits
     )

     # Validate the complete fixture before testing generation.
     validation = validate_canonical_mystery(
        self.mystery,
        self.narrative,
        self.artwork
     )

     self.assertTrue(
        validation.is_valid,
        validation.errors
     )


    # ======================================================
    # MOCK RESPONSE HELPER
    # ======================================================

    def make_response(
        self,
        content,
        finish_reason="stop"
    ):

        return SimpleNamespace(

            content=content,

            usage_metadata={

                "input_tokens": 6000,

                "output_tokens": 3500,

                "total_tokens": 9500,

                "output_token_details": {

                    "reasoning": 500
                }
            },

            response_metadata={

                "finish_reason": finish_reason
            }
        )


    # ======================================================
    # MOCK GENERATION HELPER
    # ======================================================

    def run_generation(
        self,
        response=None,
        invocation_error=None,
        initialization_error=None,
        configuration_error=None
    ):

        mock_llm = Mock()

        mock_llm.invoke.return_value = response

        if invocation_error is not None:

            mock_llm.invoke.side_effect = (
                invocation_error
            )

        with patch(
            f"{GENERATOR_MODULE}.get_provider_name",
            return_value="groq"
        ) as mock_provider:

            with patch(
                f"{GENERATOR_MODULE}.create_llm",
                return_value=mock_llm
            ) as mock_factory:

                if configuration_error is not None:

                    mock_provider.side_effect = (
                        configuration_error
                    )

                if initialization_error is not None:

                    mock_factory.side_effect = (
                        initialization_error
                    )

                result = generate_canonical_mystery(

                    narrative=self.narrative,

                    artwork=self.artwork
                )

        return result, mock_llm, mock_factory


    def assert_failed_generation(
        self,
        result,
        expected_stage
    ):

        self.assertFalse(
            result.is_successful
        )

        self.assertIsNone(
            result.mystery
        )

        self.assertEqual(
            result.failure_stage,
            expected_stage
        )

        self.assertTrue(
            result.errors
        )

        self.assertGreaterEqual(
            result.metrics.total_seconds,
            0
        )


    # ======================================================
    # TEST 1 - SUCCESSFUL GENERATION
    # ======================================================

    def test_successful_generation(self):

        response = self.make_response(
            self.mystery.to_json()
        )

        result, mock_llm, mock_factory = (
            self.run_generation(response)
        )

        self.assertTrue(
            result.is_successful,
            result.errors
        )

        self.assertEqual(
            result.mystery,
            self.mystery
        )

        self.assertEqual(
            result.errors,
            []
        )

        self.assertIsNone(
            result.failure_stage
        )

        self.assertEqual(
            result.narrative_configuration,
            self.narrative
        )

        self.assertEqual(
            result.artwork_configuration,
            self.artwork
        )

        mock_factory.assert_called_once_with(
            "groq"
        )

        mock_llm.invoke.assert_called_once()


    # ======================================================
    # TEST 2 - PROMPT FORWARDED TO PROVIDER
    # ======================================================

    def test_prompt_forwarded_to_provider(self):

        response = self.make_response(
            self.mystery.to_json()
        )

        result, mock_llm, _ = (
            self.run_generation(response)
        )

        self.assertTrue(
            result.is_successful
        )

        prompt = mock_llm.invoke.call_args.args[0]

        self.assertIsInstance(
            prompt,
            str
        )

        self.assertIn(
            "CANONICAL MYSTERY GENERATION",
            prompt
        )

        self.assertIn(
            "REQUIRED JSON SCHEMA",
            prompt
        )

        self.assertEqual(
            result.metrics.prompt_characters,
            len(prompt)
        )


    # ======================================================
    # TEST 3 - TOKEN AND TIMING METRICS
    # ======================================================

    def test_generation_metrics(self):

        response = self.make_response(
            self.mystery.to_json()
        )

        result, _, _ = (
            self.run_generation(response)
        )

        metrics = result.metrics

        self.assertTrue(
            result.is_successful
        )

        self.assertEqual(
            metrics.provider,
            "groq"
        )

        self.assertEqual(
            metrics.input_tokens,
            6000
        )

        self.assertEqual(
            metrics.output_tokens,
            3500
        )

        self.assertEqual(
            metrics.total_tokens,
            9500
        )

        self.assertEqual(
            metrics.reasoning_tokens,
            500
        )

        self.assertEqual(
            metrics.finish_reason,
            "stop"
        )

        self.assertEqual(
            metrics.response_characters,
            len(response.content)
        )

        self.assertGreater(
            metrics.prompt_characters,
            0
        )

        self.assertGreater(
            metrics.prompt_words,
            0
        )

        timings = [

            metrics.prompt_seconds,

            metrics.provider_seconds,

            metrics.parsing_seconds,

            metrics.validation_seconds,

            metrics.total_seconds
        ]

        for duration in timings:

            self.assertGreaterEqual(
                duration,
                0
            )

        self.assertGreaterEqual(

            metrics.total_seconds,

            sum(timings[:-1])
        )


    # ======================================================
    # TEST 4 - MALFORMED JSON
    # ======================================================

    def test_malformed_json_rejected(self):

        response = self.make_response(
            '{"title":'
        )

        result, _, _ = (
            self.run_generation(response)
        )

        self.assert_failed_generation(
            result,
            "parsing"
        )

        self.assertIn(
            "Invalid JSON",
            result.errors[0]
        )


    # ======================================================
    # TEST 5 - MISSING REQUIRED FIELDS
    # ======================================================

    def test_missing_required_fields(self):

        response = self.make_response(
            '{"title":"Incomplete mystery"}'
        )

        result, _, _ = (
            self.run_generation(response)
        )

        self.assert_failed_generation(
            result,
            "parsing"
        )

        self.assertIn(
            "Missing required fields",
            result.errors[0]
        )


    # ======================================================
    # TEST 6 - STRUCTURALLY INVALID MYSTERY
    # ======================================================

    def test_invalid_culprit_rejected(self):

        invalid_mystery = deepcopy(
            self.mystery
        )

        invalid_mystery.crime.culprit_id = (
            "suspect_99"
        )

        response = self.make_response(
            invalid_mystery.to_json()
        )

        result, _, _ = (
            self.run_generation(response)
        )

        self.assert_failed_generation(
            result,
            "validation"
        )

        self.assertTrue(

            any(
                "culprit_id" in error

                for error in result.errors
            )
        )


    # ======================================================
    # TEST 7 - INVALID DEATH EVENT
    # ======================================================

    def test_invalid_death_event_rejected(self):

        invalid_mystery = deepcopy(
            self.mystery
        )

        invalid_mystery.crime.death_event_id = (
            "event_999"
        )

        response = self.make_response(
            invalid_mystery.to_json()
        )

        result, _, _ = (
            self.run_generation(response)
        )

        self.assert_failed_generation(
            result,
            "validation"
        )

        self.assertTrue(

            any(
                "death_event_id" in error

                for error in result.errors
            )
        )


    # ======================================================
    # TEST 8 - EMPTY RESPONSE
    # ======================================================

    def test_empty_response_rejected(self):

        response = self.make_response("   ")

        result, _, _ = (
            self.run_generation(response)
        )

        self.assert_failed_generation(
            result,
            "response"
        )


    # ======================================================
    # TEST 9 - NON-TEXT RESPONSE
    # ======================================================

    def test_non_text_response_rejected(self):

     response = self.make_response(
        [
            {
                "type": "reasoning",
                "reasoning": "No final text."
            }
        ]
     )

     result, _, _ = (
        self.run_generation(response)
     )

     self.assert_failed_generation(
        result,
        "response"
     )


    # ======================================================
    # TEST 10 - TRUNCATED RESPONSE
    # ======================================================

    def test_truncated_response_rejected(self):

        response = self.make_response(

            '{"title":"Incomplete',

            finish_reason="length"
        )

        result, _, _ = (
            self.run_generation(response)
        )

        self.assert_failed_generation(
            result,
            "response_truncated"
        )

        self.assertEqual(
            result.metrics.finish_reason,
            "length"
        )


    # ======================================================
    # TEST 11 - PROVIDER INVOCATION FAILURE
    # ======================================================

    def test_provider_invocation_failure(self):

        result, mock_llm, _ = (
            self.run_generation(

                invocation_error=RuntimeError(
                    "Simulated provider failure"
                )
            )
        )

        self.assert_failed_generation(
            result,
            "provider_invocation"
        )

        mock_llm.invoke.assert_called_once()


    # ======================================================
    # TEST 12 - PROVIDER INITIALIZATION FAILURE
    # ======================================================

    def test_provider_initialization_failure(self):

        result, mock_llm, _ = (
            self.run_generation(

                initialization_error=RuntimeError(
                    "Simulated initialization failure"
                )
            )
        )

        self.assert_failed_generation(
            result,
            "provider_initialization"
        )

        mock_llm.invoke.assert_not_called()


    # ======================================================
    # TEST 13 - PROVIDER CONFIGURATION FAILURE
    # ======================================================

    def test_provider_configuration_failure(self):

        result, mock_llm, mock_factory = (
            self.run_generation(

                configuration_error=(
                    ProviderConfigurationError(
                        "Invalid provider"
                    )
                )
            )
        )

        self.assert_failed_generation(
            result,
            "provider_configuration"
        )

        mock_factory.assert_not_called()

        mock_llm.invoke.assert_not_called()


    # ======================================================
    # TEST 14 - INVALID NARRATIVE CONFIGURATION
    # ======================================================

    def test_invalid_narrative_rejected_before_request(self):

        invalid_narrative = replace(

            self.narrative,

            year=2026
        )

        with patch(
            f"{GENERATOR_MODULE}.create_llm"
        ) as mock_factory:

            result = generate_canonical_mystery(

                narrative=invalid_narrative,

                artwork=self.artwork
            )

        self.assert_failed_generation(
            result,
            "prompt"
        )

        mock_factory.assert_not_called()


    # ======================================================
    # TEST 15 - INVALID ARTWORK CONFIGURATION
    # ======================================================

    def test_invalid_artwork_rejected_before_request(self):

        invalid_artwork = replace(

            self.artwork,

            evidence_image_ids=()
        )

        with patch(
            f"{GENERATOR_MODULE}.create_llm"
        ) as mock_factory:

            result = generate_canonical_mystery(

                narrative=self.narrative,

                artwork=invalid_artwork
            )

        self.assert_failed_generation(
            result,
            "prompt"
        )

        mock_factory.assert_not_called()


# ==========================================================
# INDEPENDENT METADATA TESTS
# ==========================================================

class GenerationMetricsTests(SimpleTestCase):

    # ======================================================
    # TEST 16 - PROVIDER METADATA FALLBACK
    # ======================================================

    def test_provider_metadata_fallback(self):

        response = SimpleNamespace(

            usage_metadata=None,

            response_metadata={

                "finish_reason": "stop",

                "token_usage": {

                    "prompt_tokens": 5000,

                    "completion_tokens": 3000,

                    "total_tokens": 8000,

                    "completion_tokens_details": {

                        "reasoning_tokens": 400
                    }
                }
            }
        )

        metrics = GenerationMetrics()

        extract_response_metrics(
            response,
            metrics
        )

        self.assertEqual(
            metrics.input_tokens,
            5000
        )

        self.assertEqual(
            metrics.output_tokens,
            3000
        )

        self.assertEqual(
            metrics.total_tokens,
            8000
        )

        self.assertEqual(
            metrics.reasoning_tokens,
            400
        )


    # ======================================================
    # TEST 17 - DERIVED TOTAL TOKEN COUNT
    # ======================================================

    def test_derived_total_tokens(self):

        response = SimpleNamespace(

            usage_metadata={

                "input_tokens": 2000,

                "output_tokens": 1000
            },

            response_metadata={}
        )

        metrics = GenerationMetrics()

        extract_response_metrics(
            response,
            metrics
        )

        self.assertEqual(
            metrics.total_tokens,
            3000
        )


    # ======================================================
    # TEST 18 - MISSING METADATA
    # ======================================================

    def test_missing_metadata_remains_unknown(self):

        response = SimpleNamespace(
            content="{}"
        )

        metrics = GenerationMetrics()

        extract_response_metrics(
            response,
            metrics
        )

        self.assertIsNone(
            metrics.input_tokens
        )

        self.assertIsNone(
            metrics.output_tokens
        )

        self.assertIsNone(
            metrics.total_tokens
        )

        self.assertIsNone(
            metrics.reasoning_tokens
        )

        self.assertIsNone(
            metrics.finish_reason
        )


    # ======================================================
    # TEST 19 - INVALID TOKEN COUNTS
    # ======================================================

    def test_invalid_token_counts(self):

        invalid_values = [

            None,

            True,

            False,

            -1,

            "100",

            10.5
        ]

        for value in invalid_values:

            with self.subTest(value=value):

                self.assertIsNone(
                    read_token_count(value)
                )

        self.assertEqual(
            read_token_count(0),
            0
        )

        self.assertEqual(
            read_token_count(100),
            100
        )
