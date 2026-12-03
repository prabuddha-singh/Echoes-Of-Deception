import os

from dotenv import load_dotenv
from langchain_groq import ChatGroq

from detective.caseConstraints import GROQ_MODEL


def main():
    load_dotenv()

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        print("GROQ_API_KEY is missing.")
        return

    llm = ChatGroq(
        model=GROQ_MODEL,
        api_key=api_key,
        temperature=0.2,
        timeout=60,
        max_retries=0,
        max_tokens=1024
    )

    try:
        response = llm.invoke(
            "Reply with exactly: Groq connection successful."
        )

        print("Model:", GROQ_MODEL)
        print("Response:", response.content)
        print("Token usage:", response.usage_metadata)

    except Exception as error:
        print("Groq connection failed:", type(error).__name__)
        print("Status code:", getattr(error, "status_code", None))


if __name__ == "__main__":
    main()