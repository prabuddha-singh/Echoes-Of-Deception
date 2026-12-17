import os

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

from .caseConstraints import GEMINI_MODEL, GROQ_MODEL

GROQ_OUTPUT_TOKENS = 12000
GEMINI_OUTPUT_TOKENS = 8196
DEFAULT_TEMPERATURE = 0.2


def groq_stage_temperature(stage):
    if stage == "reverification":
        stage = "verification"
    defaults = {"generation": 0.8, "verification": 0.2, "correction": 0.3}
    if stage not in defaults:
        return DEFAULT_TEMPERATURE
    default = defaults[stage]
    try:
        value = float(os.getenv(f"AI_{stage.upper()}_TEMPERATURE", default))
    except ValueError:
        return default
    return value if 0.0 <= value <= 2.0 else default


def stage_output_options(provider, stage):
    """Return the effective output cap and per-call overrides for this adapter."""
    if provider == "groq":
        key, default = "max_tokens", GROQ_OUTPUT_TOKENS
    elif provider == "gemini":
        key, default = "max_output_tokens", GEMINI_OUTPUT_TOKENS
    else:
        return None, {}
    if stage not in ("verification", "reverification"):
        return default, {}
    try:
        budget = int(os.getenv("AI_VERIFICATION_MAX_TOKENS", "1500"))
    except ValueError:
        budget = 1500
    if not 1 <= budget <= default:
        budget = 1500
    return budget, {key: budget}


class ProviderConfigurationError(Exception):
    pass
def get_provider_name():
    provider = os.getenv(
        "AI_PROVIDER", "gemini"
    ).strip().lower()

    if provider not in ("gemini", "groq"):
        raise ProviderConfigurationError(
            "Unsupported AI provider."
        )

    return provider
def create_llm(provider, *, thinking_level=None):

    if provider == "gemini":

        api_key = os.getenv("GOOGLE_API_KEY"," ").strip()

        if not api_key:
            raise ProviderConfigurationError(
                "Gemini API key is not configured."
            )

        gemini_options = {}

        gemini_options["thinking_level"] = (
         thinking_level if thinking_level is not None else "low"
        )

        return ChatGoogleGenerativeAI(
            model=GEMINI_MODEL,
            google_api_key=api_key,
            temperature=DEFAULT_TEMPERATURE,
            timeout=180,
            max_retries=2,
            max_output_tokens=GEMINI_OUTPUT_TOKENS,
            response_mime_type="application/json",
            **gemini_options,
        )

    if provider == "groq":

        api_key = os.getenv("GROQ_API_KEY"," ").strip()

        if not api_key:
            raise ProviderConfigurationError(
                "Groq API key is not configured."
            )

        return ChatGroq(
            model=GROQ_MODEL,
            api_key=api_key,
            temperature=DEFAULT_TEMPERATURE,
            timeout=180,
            max_retries=0,
            max_tokens=GROQ_OUTPUT_TOKENS,
            reasoning_effort="low",
            model_kwargs={
                "response_format": {
                    "type": "json_object"
                }
            },
        )

    raise ProviderConfigurationError(
        "Unsupported AI provider."
    )


def extract_response_text(response) -> str | None:

    content = getattr(
        response,
        "content",
        None
    )

    # Standard string response (e.g. Groq).

    if isinstance(content, str):

        return content

    # Structured content response (e.g. Gemini).

    if isinstance(content, list):

        text_parts = []

        for block in content:

            if isinstance(block, str):

                text_parts.append(block)

            elif isinstance(block, dict):

                if block.get("type") != "text":

                    continue

                text = block.get("text")

                if not isinstance(text, str):

                    return None

                text_parts.append(text)

        if not text_parts:

            return None

        return "".join(text_parts)

    return None
