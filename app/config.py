import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GITHUB_WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET")


def validate_config():
    missing = []
    if not GEMINI_API_KEY or GEMINI_API_KEY.strip() in ("", "your_gemini_api_key", "your_gemini_api_key_here"):
        missing.append("GEMINI_API_KEY")
    if not GITHUB_TOKEN or GITHUB_TOKEN.strip() in ("", "your_github_token_here"):
        missing.append("GITHUB_TOKEN")

    if missing:
        raise ValueError(
            f"Missing required configuration: {', '.join(missing)}. "
            "Please configure them in your .env file or environment variables."
        )