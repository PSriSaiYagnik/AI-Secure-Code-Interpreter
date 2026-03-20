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
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    if "/" not in model:
        model = f"openai/{model}"
    return dspy.LM(model, temperature=0.2)
