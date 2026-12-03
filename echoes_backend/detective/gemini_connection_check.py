import os

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

from .caseConstraints import GEMINI_MODEL


def main():
    load_dotenv()

    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        print("Gemini API key is not configured.")
        return

    llm = ChatGoogleGenerativeAI(
        model=GEMINI_MODEL,
        google_api_key=api_key,
        temperature=0.2,
        timeout=180,
        max_retries=1,
    )

    response = llm.invoke(
        "Reply with exactly: Gemini connection successful"
    )

    if isinstance(response.content, str):
        print(response.content)
    else:
        for block in response.content:
            if isinstance(block, dict) and block.get("type") == "text":
                print(block.get("text", ""), end="")

        print()


if __name__ == "__main__":
    main()