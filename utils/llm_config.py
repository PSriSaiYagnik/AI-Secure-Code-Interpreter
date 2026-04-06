import os
from pathlib import Path

import dspy
from dotenv import load_dotenv

_env_loaded = False


def _ensure_dotenv() -> None:
    global _env_loaded
    if _env_loaded:
        return
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    _env_loaded = True


def build_dspy_lm() -> dspy.LM:
    """Create an LM for this request/thread (Streamlit may use different script-runner threads)."""
    _ensure_dotenv()
    
    # Sarvam AI exposes an OpenAI-compatible endpoint.
    # Litellm requires the 'openai/' prefix to route the request using the OpenAI provider plugin.
    model = os.getenv("OPENAI_MODEL", "sarvam-105b")
    if "/" not in model:
        model = f"openai/{model}"
        
    api_base = os.getenv("OPENAI_BASE_URL", "https://api.sarvam.ai/v1")
    api_key = os.getenv("OPENAI_API_KEY", "")

    return dspy.LM(
        model,
        api_base=api_base,
        api_key=api_key,
        temperature=0.2
    )
