"""Input and output contract validation for the answer generator."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, List


GeneratedRecommendationItem = Dict[str, str]
GeneratedRecommendation = Dict[str, List[GeneratedRecommendationItem]]
Recommendation = Dict[str, List[Dict[str, Any]]]
MAX_K = 10

RECOMMENDATION_CATEGORIES = (
    "fact_based",
    "person_based",
    "context_based",
)
MEMORY_CATEGORIES = frozenset(RECOMMENDATION_CATEGORIES)


def validate_payload(value: Any) -> Dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("payload must be an object")

    draft = value.get("draft")
    if not isinstance(draft, str) or not draft.strip():
        raise ValueError("payload.draft must be a non-empty string")

    user_id = value.get("id")
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("payload.id must be a non-empty string")

    k = value.get("k")
    if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= MAX_K:
        raise ValueError(f"payload.k must be an integer between 1 and {MAX_K}")

    metadata = value.get("metadata")
    if not isinstance(metadata, dict):
        raise ValueError("payload.metadata must be an object")
    for field in ("session_id", "conversation_date", "id"):
        if not isinstance(metadata.get(field), str) or not metadata[field].strip():
            raise ValueError(f"payload.metadata.{field} must be a non-empty string")
    index = metadata.get("index")
    if isinstance(index, bool) or not isinstance(index, int) or index < 0:
        raise ValueError("payload.metadata.index must be a non-negative integer")

    recent_messages = value.get("recent_messages")
    if not isinstance(recent_messages, list):
        raise ValueError("payload.recent_messages must be an array")
    for message_index, message in enumerate(recent_messages):
        if not isinstance(message, dict):
            raise ValueError(f"payload.recent_messages[{message_index}] must be an object")
        for field in ("message_id", "text"):
            if not isinstance(message.get(field), str) or not message[field].strip():
                raise ValueError(
                    f"payload.recent_messages[{message_index}].{field} "
                    "must be a non-empty string"
                )

    return deepcopy(value)


def validate_memory_context(
    value: Any,
    max_count_per_category: int,
) -> tuple[List[Dict[str, Any]], str]:
    if not isinstance(value, dict):
        raise ValueError("memory_context must be an object")

    memories = value.get("retrieved_memories")
    if not isinstance(memories, list):
        raise ValueError("memory_context.retrieved_memories must be an array")
    max_total = max_count_per_category * len(RECOMMENDATION_CATEGORIES)
    if len(memories) > max_total:
        raise ValueError(
            "memory_context.retrieved_memories cannot exceed payload.k items "
            f"per category (maximum total {max_total}, got {len(memories)})"
        )

    validated: List[Dict[str, Any]] = []
    seen_memory_ids: set[str] = set()
    for memory_index, memory in enumerate(memories):
        if not isinstance(memory, dict):
            raise ValueError(f"retrieved_memories[{memory_index}] must be an object")

        memory_id = memory.get("memory_id")
        if not isinstance(memory_id, str) or not memory_id.strip():
            raise ValueError(
                f"retrieved_memories[{memory_index}].memory_id must be a non-empty string"
            )
        if memory_id in seen_memory_ids:
            raise ValueError(f"duplicate memory_id: {memory_id}")
        seen_memory_ids.add(memory_id)

        category = memory.get("category")
        if category not in MEMORY_CATEGORIES:
            allowed = ", ".join(RECOMMENDATION_CATEGORIES)
            raise ValueError(
                f"retrieved_memories[{memory_index}].category must be one of: {allowed}"
            )

        content = memory.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ValueError(
                f"retrieved_memories[{memory_index}].content must be a non-empty string"
            )

        evidence_ids = memory.get("evidence_message_ids")
        if not isinstance(evidence_ids, list) or not evidence_ids or not all(
            isinstance(item, str) and item.strip() for item in evidence_ids
        ):
            raise ValueError(
                f"retrieved_memories[{memory_index}].evidence_message_ids "
                "must be a non-empty array of non-empty strings"
            )

        validated.append(deepcopy(memory))

    category_counts = {
        category: sum(memory["category"] == category for memory in validated)
        for category in RECOMMENDATION_CATEGORIES
    }
    invalid_counts = {
        category: count
        for category, count in category_counts.items()
        if count > max_count_per_category
    }
    if invalid_counts:
        details = ", ".join(
            f"{category}={count}" for category, count in invalid_counts.items()
        )
        raise ValueError(
            "memory_context.retrieved_memories cannot contain more than payload.k "
            f"items for any category ({details})"
        )

    conversation_context = value.get("conversation_context")
    if not isinstance(conversation_context, str) or not conversation_context.strip():
        raise ValueError(
            "memory_context.conversation_context must be a non-empty string"
        )

    return validated, conversation_context


def validate_generated_recommendation_item(
    value: Any,
) -> GeneratedRecommendationItem:
    """Validate one text-only recommendation returned for one memory."""

    if not isinstance(value, dict) or set(value) != {"text"}:
        raise ValueError("generated recommendation must contain only text")
    text = value.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("generated recommendation.text must be non-empty")
    return {"text": text.strip()}


def validate_generated_recommendations(value: Any) -> GeneratedRecommendation:
    """Validate the text-only object returned by a generator implementation."""

    if not isinstance(value, dict):
        raise ValueError("generated recommendations must be an object")
    if set(value) != set(RECOMMENDATION_CATEGORIES):
        raise ValueError(
            "generated recommendations must contain exactly fact_based, "
            "person_based, and context_based"
        )

    normalized: GeneratedRecommendation = {}
    for category in RECOMMENDATION_CATEGORIES:
        items = value[category]
        if not isinstance(items, list) or len(items) != 1:
            raise ValueError(f"recommendations.{category} must contain exactly one item")
        item = items[0]
        if not isinstance(item, dict) or set(item) != {"text"}:
            raise ValueError(f"recommendations.{category}[0] must contain only text")
        text = item.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"recommendations.{category}[0].text must be non-empty")
        normalized[category] = [{"text": text.strip()}]

    return normalized


def add_recommendation_provenance(
    value: Any,
    *,
    rag: bool,
) -> Recommendation:
    """Attach contract-owned provenance without asking the model to create it."""

    generated = validate_generated_recommendations(value)
    return {
        category: [
            {
                "text": generated[category][0]["text"],
                "rag": rag,
                "metadata": {},
            }
        ]
        for category in RECOMMENDATION_CATEGORIES
    }


def add_recommendation_item_provenance(
    value: Any,
    *,
    rag: bool,
) -> Dict[str, Any]:
    """Attach contract-owned provenance to one generated recommendation."""

    generated = validate_generated_recommendation_item(value)
    return {
        "text": generated["text"],
        "rag": rag,
        "metadata": {},
    }


def validate_recommendations_output(
    value: Any,
    *,
    rag_counts: Dict[str, int],
) -> Dict[str, Any]:
    """Validate the final top-level recommendations output."""

    expected_top_level_keys = {
        "draft",
        "id",
        "conversation_context",
        "recommendations",
    }
    if not isinstance(value, dict) or set(value) != expected_top_level_keys:
        raise ValueError(
            "output must contain exactly draft, id, conversation_context, "
            "and recommendations"
        )

    draft = value.get("draft")
    if not isinstance(draft, str) or not draft.strip():
        raise ValueError("output.draft must be a non-empty string")

    user_id = value.get("id")
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("output.id must be a non-empty string")

    conversation_context = value.get("conversation_context")
    if not isinstance(conversation_context, str) or not conversation_context.strip():
        raise ValueError("output.conversation_context must be a non-empty string")

    recommendations = value["recommendations"]
    if not isinstance(recommendations, dict):
        raise ValueError("recommendations must be an object")
    if set(recommendations) != set(RECOMMENDATION_CATEGORIES):
        raise ValueError(
            "recommendations must contain exactly fact_based, "
            "person_based, and context_based"
        )

    normalized: Recommendation = {}
    for category in RECOMMENDATION_CATEGORIES:
        rag_count = rag_counts[category]
        expected_rag_values = [False, *([True] * rag_count)]
        items = recommendations[category]
        if not isinstance(items, list) or len(items) != rag_count + 1:
            raise ValueError(
                f"recommendations.{category} must contain exactly one LLM-only "
                f"item and {rag_count} RAG items"
            )

        normalized[category] = []
        for item_index, (item, expected_rag) in enumerate(
            zip(items, expected_rag_values)
        ):
            path = f"recommendations.{category}[{item_index}]"
            if not isinstance(item, dict) or set(item) != {
                "text",
                "rag",
                "metadata",
            }:
                raise ValueError(
                    f"{path} must contain exactly text, rag, and metadata"
                )

            text = item.get("text")
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"{path}.text must be non-empty")
            if item.get("rag") is not expected_rag:
                raise ValueError(f"{path}.rag must be {expected_rag}")
            if item.get("metadata") != {}:
                raise ValueError(f"{path}.metadata must be an empty object")

            normalized[category].append(
                {
                    "text": text.strip(),
                    "rag": expected_rag,
                    "metadata": {},
                }
            )

    return {
        "draft": draft,
        "id": user_id,
        "conversation_context": conversation_context,
        "recommendations": normalized,
    }


def preview(text: str, limit: int = 32) -> str:
    compact = " ".join(text.split())
    return compact if len(compact) <= limit else f"{compact[:limit]}…"
