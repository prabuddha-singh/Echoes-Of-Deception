import os

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

from .caseConstraints import GEMINI_MODEL, GROQ_MODEL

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
def create_llm(provider):

    if provider == "gemini":

        api_key = os.getenv("GOOGLE_API_KEY"," ").strip()

        if not api_key:
            raise ProviderConfigurationError(
                "Gemini API key is not configured."
            )

        return ChatGoogleGenerativeAI(
            model=GEMINI_MODEL,
            google_api_key=api_key,
            temperature=0.2,
            timeout=180,
            max_retries=2,
            max_output_tokens=8196,
            response_mime_type="application/json",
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
            temperature=0.2,
            timeout=180,
            max_retries=0,
            max_tokens=4096,
            reasoning_effort="medium",
            model_kwargs={
                "response_format": {
                    "type": "json_object"
                }
            },
        )

    raise ProviderConfigurationError(
        "Unsupported AI provider."
    )