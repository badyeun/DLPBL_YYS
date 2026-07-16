"""Runtime-tunable settings for the memory RAG pipeline."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


def _int_setting(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))


def _float_setting(
    name: str,
    default: float,
    minimum: float,
    maximum: float,
) -> float:
    try:
        value = float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))


# Only this recent window is handed to the answer creator. Completed messages
# are still fully processed and stored by the memory subsystem.
CONTEXT_MAX_MESSAGES = _int_setting(
    "CONTEXT_MAX_MESSAGES",
    default=50,
    minimum=1,
    maximum=500,
)

# Maximum number returned from each of the three memory categories.
RAG_DEFAULT_K = _int_setting("RAG_K_DEFAULT", default=2, minimum=1, maximum=10)
RAG_MAX_K = 10

# Filter weak matches after fetching a wider semantic-search candidate pool.
RAG_MIN_RELEVANCE_SCORE = _float_setting(
    "RAG_MIN_RELEVANCE_SCORE",
    default=0.2,
    minimum=0.0,
    maximum=1.0,
)
RAG_FETCH_MULTIPLIER = _int_setting(
    "RAG_FETCH_MULTIPLIER",
    default=5,
    minimum=1,
    maximum=20,
)
