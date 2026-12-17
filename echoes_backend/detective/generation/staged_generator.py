
from dataclasses import dataclass, field
from random import Random
from time import perf_counter
from typing import Callable

from .canonical import (
    CanonicalMystery,
    CanonicalParseError
)

from .canonical_generator import (
    GenerationMetrics,
    extract_response_metrics
)

from .canonical_prompt import (
    CanonicalPromptError
)

from .diversity import (
    NarrativeConfiguration,
    generate_narrative_configuration
)

from .artwork import (
    ArtworkConfiguration,
    generate_artwork_configuration
)

from .suspect_configuration import (
    SuspectConfiguration,
    SuspectConfigurationError,
    generate_suspect_configurations
)

from .narrative_draft import NarrativeDraft

from .fact_draft import InvestigationFactDraft

from .narrative_prompt import (
    build_narrative_prompt,
    validate_narrative_prompt_inputs
)

from .fact_prompt import build_fact_prompt

from .narrative_draft_validator import (
    validate_narrative_draft
)

from .fact_draft_validator import (
    validate_fact_draft
)

from .canonical_assembler import (
    CanonicalAssemblyError,
    assemble_canonical_mystery
)

from ..ai_provider import (
    get_provider_name,
    create_llm,
    extract_response_text,
    ProviderConfigurationError
)

from dataclasses import dataclass, field, asdict


# ==========================================================
# INDIVIDUAL GENERATION STAGE
# ==========================================================

@dataclass
class DraftGenerationResult:

    draft: (
        NarrativeDraft
        | InvestigationFactDraft
        | None
    ) = None

    metrics: GenerationMetrics = field(
        default_factory=GenerationMetrics
    )

    raw_response: str | None = field(
        default=None,
        repr=False
    )

    failure_stage: str | None = None

    errors: list[str] = field(
        default_factory=list
    )

    @property
    def is_successful(self) -> bool:

        return (
            self.draft is not None
            and self.failure_stage is None
            and not self.errors
        )


# ==========================================================
# COMPLETE STAGED GENERATION METRICS
# ==========================================================

@dataclass
class StagedGenerationMetrics:

    provider: str = ""

    configuration_seconds: float = 0.0

    provider_initialization_seconds: float = 0.0

    narrative: GenerationMetrics | None = None

    investigation: GenerationMetrics | None = None

    assembly_seconds: float = 0.0

    total_seconds: float = 0.0

    provider_invocations: int = 0

    def sum_token_metric(self,attribute: str) -> int | None:

     if self.provider_invocations == 0:

        return None

     invoked_stages = [

        stage

        for stage in (
            self.narrative,
            self.investigation
        )

        if (
            stage is not None
            and stage.provider_invoked
        )
     ]

     if len(invoked_stages) != self.provider_invocations:

        return None

     values = [

        getattr(stage, attribute)

        for stage in invoked_stages
     ]

     if any(value is None for value in values):

        return None

     return sum(values)

    @property
    def input_tokens(self) -> int | None:

        return self.sum_token_metric(
            "input_tokens"
        )

    @property
    def output_tokens(self) -> int | None:

        return self.sum_token_metric(
            "output_tokens"
        )

    @property
    def total_tokens(self) -> int | None:

        return self.sum_token_metric(
            "total_tokens"
        )

    @property
    def reasoning_tokens(self) -> int | None:

        return self.sum_token_metric(
            "reasoning_tokens"
        )

    @property
    def provider_seconds(self) -> float:

        return sum(

            stage.provider_seconds

            for stage in (
                self.narrative,
                self.investigation
            )

            if stage is not None
        )

    def to_dict(self) -> dict:

     data = asdict(self)

     data.update({

        "input_tokens": self.input_tokens,

        "output_tokens": self.output_tokens,

        "total_tokens": self.total_tokens,

        "reasoning_tokens": self.reasoning_tokens,

        "provider_seconds": self.provider_seconds
     })

     return data


# ==========================================================
# COMPLETE GENERATION RESULT
# ==========================================================

@dataclass
class StagedGenerationResult:

    mystery: CanonicalMystery | None = None

    narrative_configuration: (
        NarrativeConfiguration | None
    ) = None

    artwork_configuration: (
        ArtworkConfiguration | None
    ) = None

    suspect_configurations: (
        tuple[SuspectConfiguration, ...] | None
    ) = None

    narrative_draft: NarrativeDraft | None = field(
        default=None,
        repr=False
    )

    investigation_draft: (
        InvestigationFactDraft | None
    ) = field(
        default=None,
        repr=False
    )

    narrative_raw_response: str | None = field(
        default=None,
        repr=False
    )

    investigation_raw_response: str | None = field(
        default=None,
        repr=False
    )

    metrics: StagedGenerationMetrics = field(
        default_factory=StagedGenerationMetrics
    )

    errors: list[str] = field(
        default_factory=list
    )

    failure_stage: str | None = None

    @property
    def is_successful(self) -> bool:

        return (
            self.mystery is not None
            and self.failure_stage is None
            and not self.errors
        )


# ==========================================================
# FAILURE HELPERS
# ==========================================================

def fail_draft_generation(
    result: DraftGenerationResult,
    stage: str,
    errors: list[str]
) -> DraftGenerationResult:

    result.draft = None

    result.failure_stage = stage

    result.errors.extend(errors)

    return result


def fail_staged_generation(
    result: StagedGenerationResult,
    stage: str,
    errors: list[str]
) -> StagedGenerationResult:

    result.mystery = None

    result.failure_stage = stage

    result.errors.extend(errors)

    return result


# ==========================================================
# REUSABLE SINGLE-STAGE GENERATION
# ==========================================================

def generate_draft(

    llm,

    provider: str,

    stage_name: str,

    prompt_builder: Callable,

    parser: Callable,

    validator: Callable,

    on_invocation: Callable,

    capture_raw_response: bool = False

) -> DraftGenerationResult:

    result = DraftGenerationResult()

    metrics = result.metrics

    metrics.provider = provider

    total_start = perf_counter()

    try:

        # ==================================================
        # PROMPT CONSTRUCTION
        # ==================================================

        prompt_start = perf_counter()

        try:

            prompt = prompt_builder()

        except CanonicalPromptError as error:

            return fail_draft_generation(

                result,

                f"{stage_name}_prompt",

                [str(error)]
            )

        finally:

            metrics.prompt_seconds = (
                perf_counter() - prompt_start
            )

        metrics.prompt_characters = len(prompt)

        metrics.prompt_words = len(
            prompt.split()
        )

        # ==================================================
        # PROVIDER INVOCATION
        # ==================================================

        provider_start = perf_counter()

        try:

            on_invocation()

            metrics.provider_invoked = True

            response = llm.invoke(prompt)

        except Exception as error:

            return fail_draft_generation(

                result,

                f"{stage_name}_provider_invocation",

                [
                    "AI provider request failed: "
                    f"{type(error).__name__}."
                ]
            )

        finally:

            metrics.provider_seconds = (
                perf_counter() - provider_start
            )

        # ==================================================
        # RESPONSE METRICS
        # ==================================================

        extract_response_metrics(
            response,
            metrics
        )

        raw_content = extract_response_text(response)

        if not isinstance(raw_content, str):

            return fail_draft_generation(

                result,

                f"{stage_name}_response",

                ["Provider response must contain text."]
            )

        metrics.response_characters = len(
            raw_content
        )

        if capture_raw_response:

            result.raw_response = raw_content

        if not raw_content.strip():

            return fail_draft_generation(

                result,

                f"{stage_name}_response",

                ["Provider returned empty content."]
            )

        if (
            metrics.finish_reason is not None

            and metrics.finish_reason.lower()
            in {
                "length",
                "max_tokens",
                "finishreason.max_tokens"
            }
        ):

            return fail_draft_generation(

                result,

                f"{stage_name}_response_truncated",

                [
                    "Generation reached its "
                    "output token limit."
                ]
            )

        # ==================================================
        # STRICT DESERIALIZATION
        # ==================================================

        parsing_start = perf_counter()

        try:

            draft = parser(raw_content)

        except CanonicalParseError as error:

            return fail_draft_generation(

                result,

                f"{stage_name}_parsing",

                [str(error)]
            )

        finally:

            metrics.parsing_seconds = (
                perf_counter() - parsing_start
            )

        # ==================================================
        # STRUCTURAL VALIDATION
        # ==================================================

        validation_start = perf_counter()

        try:

            validation = validator(draft)

        finally:

            metrics.validation_seconds = (
                perf_counter() - validation_start
            )

        if not validation.is_valid:

            return fail_draft_generation(

                result,

                f"{stage_name}_validation",

                validation.errors
            )

        result.draft = draft

        return result

    finally:

        metrics.total_seconds = (
            perf_counter() - total_start
        )


# ==========================================================
# MAIN STAGED GENERATION SERVICE
# ==========================================================

def generate_staged_canonical_mystery(

    narrative: NarrativeConfiguration | None = None,

    artwork: ArtworkConfiguration | None = None,

    suspect_configurations: (
        tuple[SuspectConfiguration, ...] | None
    ) = None,

    rng: Random | None = None,

    capture_raw_response: bool = False

) -> StagedGenerationResult:

    result = StagedGenerationResult()

    metrics = result.metrics

    total_start = perf_counter()

    def record_invocation():

        metrics.provider_invocations += 1

    try:

        # ==================================================
        # STAGE 1 - CONFIGURATION
        # ==================================================

        configuration_start = perf_counter()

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

            result.artwork_configuration = artwork

            if suspect_configurations is None:

                suspect_configurations = (
                    generate_suspect_configurations(
                        artwork,
                        rng
                    )
                )

            result.suspect_configurations = (
                suspect_configurations
            )

            validate_narrative_prompt_inputs(

                narrative,

                artwork,

                suspect_configurations
            )

        except (
            ValueError,
            TypeError,
            AttributeError,
            SuspectConfigurationError,
            CanonicalPromptError
        ) as error:

            return fail_staged_generation(

                result,

                "configuration",

                [str(error)]
            )

        finally:

            metrics.configuration_seconds = (
                perf_counter()
                - configuration_start
            )

        # ==================================================
        # STAGE 2 - PROVIDER INITIALIZATION
        # ==================================================

        initialization_start = perf_counter()

        try:

            provider = get_provider_name()

            metrics.provider = provider

            llm = create_llm(provider)

        except ProviderConfigurationError:

            return fail_staged_generation(

                result,

                "provider_configuration",

                ["AI provider configuration failed."]
            )

        except Exception as error:

            return fail_staged_generation(

                result,

                "provider_initialization",

                [
                    "Provider initialization failed: "
                    f"{type(error).__name__}."
                ]
            )

        finally:

            metrics.provider_initialization_seconds = (
                perf_counter()
                - initialization_start
            )

        # ==================================================
        # STAGE 3 - NARRATIVE GENERATION
        # ==================================================

        narrative_result = generate_draft(

            llm=llm,

            provider=provider,

            stage_name="narrative",

            prompt_builder=lambda: build_narrative_prompt(

                narrative,

                artwork,

                suspect_configurations
            ),

            parser=NarrativeDraft.from_json,

            validator=lambda draft: (
                validate_narrative_draft(
                    draft,
                    narrative
                )
            ),

            on_invocation=record_invocation,

            capture_raw_response=capture_raw_response
        )

        metrics.narrative = (
            narrative_result.metrics
        )

        result.narrative_raw_response = (
            narrative_result.raw_response
        )

        if not narrative_result.is_successful:

            return fail_staged_generation(

                result,

                narrative_result.failure_stage,

                narrative_result.errors
            )

        result.narrative_draft = (
            narrative_result.draft
        )

        # ==================================================
        # STAGE 4 - INVESTIGATION GENERATION
        # ==================================================

        investigation_result = generate_draft(

            llm=llm,

            provider=provider,

            stage_name="investigation",

            prompt_builder=lambda: build_fact_prompt(

                result.narrative_draft,

                narrative,

                artwork,

                suspect_configurations
            ),

            parser=InvestigationFactDraft.from_json,

            validator=lambda draft: validate_fact_draft(

                draft,

                result.narrative_draft,

                narrative,

                artwork
            ),

            on_invocation=record_invocation,

            capture_raw_response=capture_raw_response
        )

        metrics.investigation = (
            investigation_result.metrics
        )

        result.investigation_raw_response = (
            investigation_result.raw_response
        )

        if not investigation_result.is_successful:

            return fail_staged_generation(

                result,

                investigation_result.failure_stage,

                investigation_result.errors
            )

        result.investigation_draft = (
            investigation_result.draft
        )

        # ==================================================
        # STAGE 5 - DETERMINISTIC CANONICAL ASSEMBLY
        # ==================================================

        assembly_start = perf_counter()

        try:

            mystery = assemble_canonical_mystery(

                result.narrative_draft,

                result.investigation_draft,

                narrative,

                artwork,

                suspect_configurations
            )

        except CanonicalAssemblyError as error:

            return fail_staged_generation(

                result,

                f"assembly_{error.stage}",

                error.errors
            )

        finally:

            metrics.assembly_seconds = (
                perf_counter() - assembly_start
            )

        # ==================================================
        # SUCCESS
        # ==================================================

        result.mystery = mystery

        return result

    finally:

        metrics.total_seconds = (
            perf_counter() - total_start
        )
