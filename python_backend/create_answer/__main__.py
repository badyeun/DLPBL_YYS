"""Run the answer generator with JSON input files."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
from typing import Any, Dict, Sequence

from .creator import AnswerCreator
from .env import load_project_env
from .llm import AnswerGenerationError, OpenAIRecommendationGenerator
from .template import TemplateRecommendationGenerator


def _load_object(path: Path) -> Dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def main(argv: Sequence[str] | None = None) -> int:
    load_project_env()
    parser = argparse.ArgumentParser(
        description="Run the answer generator in template or OpenAI mode."
    )
    parser.add_argument("--payload", required=True, type=Path)
    parser.add_argument("--memory-context", required=True, type=Path)
    parser.add_argument(
        "--mode",
        choices=("template", "openai"),
        default=os.environ.get("ANSWER_GENERATOR_MODE", "template"),
    )
    parser.add_argument(
        "--max-concurrency",
        type=int,
        default=None,
        help="Maximum number of concurrent generation calls (default: 5).",
    )
    args = parser.parse_args(argv)

    try:
        payload = _load_object(args.payload)
        memory_context = _load_object(args.memory_context)
        generator = (
            TemplateRecommendationGenerator()
            if args.mode == "template"
            else OpenAIRecommendationGenerator()
        )
        result = asyncio.run(
            AnswerCreator(
                generator=generator,
                max_concurrency=args.max_concurrency,
            ).ainvoke(
                {"request": payload, "memory_context": memory_context}
            )
        )
    except (OSError, json.JSONDecodeError, ValueError, AnswerGenerationError) as exc:
        parser.error(str(exc))

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
