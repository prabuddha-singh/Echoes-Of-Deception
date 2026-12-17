
from dataclasses import dataclass, field
from time import perf_counter
from random import Random

from .canonical import (
    CanonicalMystery,
    CanonicalParseError
)

from .diversity import (
    NarrativeConfiguration,
    generate_narrative_configuration
)

from .artwork import (
    ArtworkConfiguration,
    generate_artwork_configuration
)

from .canonical_prompt import (
    CanonicalPromptError,
    build_canonical_prompt
)

from .canonical_validator import (
    validate_canonical_mystery
)

from ..ai_provider import (
    get_provider_name,
    create_llm,
    extract_response_text,
    ProviderConfigurationError
)


# ==========================================================
# GENERATION METRICS
# ==========================================================

@dataclass
class GenerationMetrics:

    provider: str = ""

    provider_invoked: bool = False

    prompt_characters: int = 0
    prompt_words: int = 0

    response_characters: int = 0

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    reasoning_tokens: int | None = None

    finish_reason: str | None = None

    prompt_seconds: float = 0.0
    provider_seconds: float = 0.0
    parsing_seconds: float = 0.0
    validation_seconds: float = 0.0
    total_seconds: float = 0.0


# ==========================================================
# GENERATION RESULT
# ==========================================================

@dataclass
class CanonicalGenerationResult:

    mystery: CanonicalMystery | None = None

    narrative_configuration: (
        NarrativeConfiguration | None
    ) = None

    artwork_configuration: (
        ArtworkConfiguration | None
    ) = None

    metrics: GenerationMetrics = field(
        default_factory=GenerationMetrics
    )

    raw_response: str | None = field(
    default=None,
    repr=False
    )

    errors: list[str] = field(
        default_factory=list
    )

    failure_stage: str | None = None

    @property
    def is_successful(self) -> bool:

        return (
            self.mystery is not None
            and not self.errors
            and self.failure_stage is None
        )


# ==========================================================
# TOKEN METADATA HELPER
# ==========================================================

def read_token_count(value) -> int | None:

    if type(value) is int and value >= 0:

        return value

    return None


def first_valid_token_count(*values) -> int | None:

    for value in values:

        count = read_token_count(value)

        if count is not None:

            return count

    return None


# ==========================================================
# PROVIDER RESPONSE METRICS
# ==========================================================

def extract_response_metrics(
    response,
    metrics: GenerationMetrics
) -> None:

    usage = getattr(
        response,
        "usage_metadata",
        None
    )

    metadata = getattr(
        response,
        "response_metadata",
        None
    )

    if not isinstance(usage, dict):

        usage = {}

    if not isinstance(metadata, dict):

        metadata = {}

    provider_usage = metadata.get(
        "token_usage"
    )

    if not isinstance(provider_usage, dict):

        provider_usage = {}

    # Standard usage metadata with provider fallback.
    metrics.input_tokens = first_valid_token_count(

        usage.get("input_tokens"),

        provider_usage.get("prompt_tokens")
    )

    metrics.output_tokens = first_valid_token_count(

        usage.get("output_tokens"),

        provider_usage.get("completion_tokens")
    )

    metrics.total_tokens = first_valid_token_count(

        usage.get("total_tokens"),

        provider_usage.get("total_tokens")
    )

    # Derive total only when both components are known.
    if (
        metrics.total_tokens is None

        and metrics.input_tokens is not None

        and metrics.output_tokens is not None
    ):

        metrics.total_tokens = (

            metrics.input_tokens

            + metrics.output_tokens
        )

    # Reasoning token metadata.
    output_details = usage.get(
        "output_token_details"
    )

    if not isinstance(output_details, dict):

        output_details = {}

    completion_details = provider_usage.get(
        "completion_tokens_details"
    )

    if not isinstance(completion_details, dict):

        completion_details = {}

    metrics.reasoning_tokens = first_valid_token_count(

        output_details.get("reasoning"),

        completion_details.get("reasoning_tokens")
    )

    # Provider termination reason.
    finish_reason = metadata.get(
        "finish_reason"
    )

    if finish_reason is not None:

        metrics.finish_reason = str(
            finish_reason
        )


# ==========================================================
# FAILURE RESULT HELPER
# ==========================================================

def fail_generation(
    result: CanonicalGenerationResult,
    stage: str,
    errors: list[str]
) -> CanonicalGenerationResult:

    result.failure_stage = stage

    result.errors.extend(errors)

    # Never return a rejected canonical mystery.
    result.mystery = None

    return result


# ==========================================================
# COMPLETE CANONICAL GENERATION SERVICE
# ==========================================================

def generate_canonical_mystery(

    narrative: NarrativeConfiguration | None = None,

    artwork: ArtworkConfiguration | None = None,

    rng: Random | None = None,

    capture_raw_response: bool = False

) -> CanonicalGenerationResult:

    result = CanonicalGenerationResult()

    metrics = result.metrics

    total_start = perf_counter()

    try:

        # ==================================================
        # STAGE 1 - GENERATION CONFIGURATION
        # ==================================================

        prompt_start = perf_counter()

        try:

            if rng is None:

                rng = Random()

            if narrative is None:

                narrative = (
                    generate_narrative_configuration(
                        rng
                    )
                )

            result.narrative_configuration = (
                narrative
            )

            if artwork is None:

                artwork = (
                    generate_artwork_configuration(
                        narrative.suspect_count,
                        rng
                    )
                )

            result.artwork_configuration = (
                artwork
            )

        except (ValueError, TypeError, AttributeError) as error:

            return fail_generation(

                result,

                "configuration",

                [str(error)]
            )

        # ==================================================
        # STAGE 2 - CANONICAL PROMPT
        # ==================================================

        try:

            prompt = build_canonical_prompt(

                narrative,

                artwork
            )

        except CanonicalPromptError as error:

            return fail_generation(

                result,

                "prompt",

                [str(error)]
            )

        finally:

            metrics.prompt_seconds = (

                perf_counter()

                - prompt_start
            )

        metrics.prompt_characters = len(prompt)

        metrics.prompt_words = len(
            prompt.split()
        )

        # ==================================================
        # STAGE 3 - PROVIDER INITIALIZATION
        # ==================================================

        try:

            provider = get_provider_name()

            metrics.provider = provider

            llm = create_llm(provider)

        except ProviderConfigurationError:

            return fail_generation(

                result,

                "provider_configuration",

                ["AI provider configuration failed."]
            )

        except Exception as error:

            return fail_generation(

                result,

                "provider_initialization",

                [
                    "AI provider initialization failed: "
                    f"{type(error).__name__}: {str(error)}"
                ]
            )

        # ==================================================
        # STAGE 4 - AI REQUEST
        # ==================================================

        provider_start = perf_counter()

        try:

            metrics.provider_invoked = True

            response = llm.invoke(prompt)

        except Exception as error:

            return fail_generation(

                result,

                "provider_invocation",

                [
                    "AI provider request failed: "
                    f"{type(error).__name__}: {str(error)}"
                ]
            )

        finally:

            metrics.provider_seconds = (

                perf_counter()

                - provider_start
            )

        # ==================================================
        # STAGE 5 - RESPONSE METRICS
        # ==================================================

        extract_response_metrics(

            response,

            metrics
        )

        raw_content = extract_response_text(response)

        if not isinstance(raw_content, str):

            return fail_generation(

                result,

                "response",

                ["Provider response must contain text."]
            )

        metrics.response_characters = len(
            raw_content
        )

        if capture_raw_response:

         result.raw_response = raw_content

        if not raw_content.strip():

            return fail_generation(

                result,

                "response",

                ["AI provider returned empty content."]
            )

        # Reject explicitly truncated responses.
        if (
            metrics.finish_reason is not None

            and metrics.finish_reason.lower()
            in {
                "length",
                "max_tokens",
                "finishreason.max_tokens"
            }
        ):

            return fail_generation(

                result,

                "response_truncated",

                [
                    "AI generation reached its "
                    "output token limit."
                ]
            )

        # ==================================================
        # STAGE 6 - STRICT DESERIALIZATION
        # ==================================================

        parsing_start = perf_counter()

        try:

            mystery = CanonicalMystery.from_json(

                raw_content
            )

        except CanonicalParseError as error:

            return fail_generation(

                result,

                "parsing",

                [str(error)]
            )

        finally:

            metrics.parsing_seconds = (

                perf_counter()

                - parsing_start
            )

        # ==================================================
        # STAGE 7 - STRUCTURAL VALIDATION
        # ==================================================

        validation_start = perf_counter()

        try:

            validation = validate_canonical_mystery(

                mystery,

                narrative,

                artwork
            )

        finally:

            metrics.validation_seconds = (

                perf_counter()

                - validation_start
            )

        if not validation.is_valid:

            return fail_generation(

                result,

                "validation",

                validation.errors
            )

        # ==================================================
        # STAGE 8 - SUCCESSFUL GENERATION
        # ==================================================

        result.mystery = mystery

        return result

    finally:

        metrics.total_seconds = (

            perf_counter()

            - total_start
        )
