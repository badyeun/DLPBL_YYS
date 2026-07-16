"""Recommendation orchestration for the answer generator.

This module creates one LLM-only recommendation per category and one RAG
recommendation in each retrieved memory's category. It does not retrieve
memories, evaluate the recommendations, or select the final number shown to the
user.
"""

from __future__ import annotations

import asyncio
import os
from copy import deepcopy
from typing import Any, Dict, List, Mapping, Protocol, Sequence

from .env import load_project_env
from .schema import (
    GeneratedRecommendation,
    GeneratedRecommendationItem,
    RECOMMENDATION_CATEGORIES,
    add_recommendation_item_provenance,
    add_recommendation_provenance,
    validate_memory_context,
    validate_payload,
    validate_recommendations_output,
)
from .template import TemplateRecommendationGenerator


DEFAULT_MAX_CONCURRENCY = 5


class RecommendationGenerator(Protocol):
    """Generation boundary implemented by templates, fakes, or a real model."""

    def generate_llm_only(
        self,
        payload: Mapping[str, Any],
    ) -> GeneratedRecommendation:
        """Generate one recommendation set without retrieved memories."""

    def generate_rag_based(
        self,
        payload: Mapping[str, Any],
        memory: Mapping[str, Any],
        conversation_context: str,
    ) -> GeneratedRecommendationItem:
        """Generate one recommendation for the memory's category."""


class AnswerCreator:
    """Create category-wise recommendations required by the contract."""

    def __init__(
        self,
        generator: RecommendationGenerator | None = None,
        max_concurrency: int | None = None,
    ) -> None:
        load_project_env()
        self.max_concurrency = _resolve_max_concurrency(max_concurrency)
        self._generator = generator or _build_default_generator()

    def invoke(self, state: Mapping[str, Any]) -> Dict[str, Any]:
        """Generate recommendations synchronously for compatibility callers."""

        payload, memories, conversation_context = self._validate_inputs(state)
        llm_recommendations = self._generator.generate_llm_only(deepcopy(payload))
        rag_recommendations = [
            self._generator.generate_rag_based(
                deepcopy(payload),
                deepcopy(memory),
                deepcopy(conversation_context),
            )
            for memory in memories
        ]
        return self._assemble_output(
            llm_recommendations,
            rag_recommendations,
            memories,
            draft=payload["draft"],
            user_id=payload["id"],
            conversation_context=conversation_context,
        )

    async def ainvoke(self, state: Mapping[str, Any]) -> Dict[str, Any]:
        """Generate independent LLM and RAG recommendations concurrently."""

        payload, memories, conversation_context = self._validate_inputs(state)
        semaphore = asyncio.Semaphore(self.max_concurrency)

        async def run_in_worker(call: Any, *args: Any) -> Any:
            async with semaphore:
                return await asyncio.to_thread(call, *args)

        llm_task = run_in_worker(
            self._generator.generate_llm_only,
            deepcopy(payload),
        )
        rag_tasks = [
            run_in_worker(
                self._generator.generate_rag_based,
                deepcopy(payload),
                deepcopy(memory),
                deepcopy(conversation_context),
            )
            for memory in memories
        ]
        generated = await asyncio.gather(llm_task, *rag_tasks)
        return self._assemble_output(
            generated[0],
            generated[1:],
            memories,
            draft=payload["draft"],
            user_id=payload["id"],
            conversation_context=conversation_context,
        )

    def _validate_inputs(
        self,
        state: Mapping[str, Any],
    ) -> tuple[Dict[str, Any], List[Dict[str, Any]], str]:
        """Validate and copy the integration inputs once per invocation."""

        if not isinstance(state, Mapping):
            raise ValueError("state must be an object")

        payload = validate_payload(state.get("request"))
        memories, conversation_context = validate_memory_context(
            state.get("memory_context"),
            max_count_per_category=payload["k"],
        )
        return payload, memories, conversation_context

    def _assemble_output(
        self,
        llm_recommendations: GeneratedRecommendation,
        rag_recommendations: Sequence[GeneratedRecommendationItem],
        memories: Sequence[Mapping[str, Any]],
        *,
        draft: str,
        user_id: str,
        conversation_context: str,
    ) -> Dict[str, Any]:
        """Attach provenance and preserve the validated memory input order."""

        if len(rag_recommendations) != len(memories):
            raise ValueError("generated RAG recommendation count must match memories")

        rag_counts = {category: 0 for category in RECOMMENDATION_CATEGORIES}
        recommendations = add_recommendation_provenance(
            llm_recommendations,
            rag=False,
        )

        for memory, generated in zip(memories, rag_recommendations):
            category = memory["category"]
            rag_recommendation = add_recommendation_item_provenance(
                generated,
                rag=True,
            )
            recommendations[category].append(rag_recommendation)
            rag_counts[category] += 1

        return validate_recommendations_output(
            {
                "draft": draft,
                "id": user_id,
                "conversation_context": conversation_context,
                "recommendations": recommendations,
            },
            rag_counts=rag_counts,
        )


def get_answer(
    payload: Dict[str, Any],
    memory_context: Dict[str, Any],
) -> Dict[str, Any]:
    """Public entry point for memory- and answer-management integration."""

    return AnswerCreator().invoke(
        {"request": payload, "memory_context": memory_context}
    )


async def get_answer_async(
    payload: Dict[str, Any],
    memory_context: Dict[str, Any],
) -> Dict[str, Any]:
    """Asynchronous public entry point for service integration."""

    return await AnswerCreator().ainvoke(
        {"request": payload, "memory_context": memory_context}
    )


def _build_default_generator() -> RecommendationGenerator:
    """Select an offline template unless OpenAI mode is explicitly enabled."""

    mode = os.environ.get("ANSWER_GENERATOR_MODE", "template").strip().lower()
    if mode == "template":
        return TemplateRecommendationGenerator()
    if mode == "openai":
        from .llm import OpenAIRecommendationGenerator

        return OpenAIRecommendationGenerator()
    raise ValueError("ANSWER_GENERATOR_MODE must be 'template' or 'openai'")


def _resolve_max_concurrency(value: int | None) -> int:
    selected: Any = (
        value
        if value is not None
        else os.environ.get(
            "ANSWER_GENERATOR_MAX_CONCURRENCY",
            str(DEFAULT_MAX_CONCURRENCY),
        )
    )
    if isinstance(selected, bool):
        raise ValueError("max_concurrency must be a positive integer")
    try:
        parsed = int(selected)
    except (TypeError, ValueError) as exc:
        raise ValueError("max_concurrency must be a positive integer") from exc
    if parsed < 1:
        raise ValueError("max_concurrency must be a positive integer")
    return parsed
