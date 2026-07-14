"""Answer candidate generator for the JSON contract in 입출력_JSON_형식.md.

This module owns only first-pass candidate generation.  It does not retrieve or
update memories, rank candidates, or decide how many recommendations are shown
to the user.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Protocol


Recommendation = Dict[str, List[Dict[str, str]]]

RECOMMENDATION_CATEGORIES = (
    "fact_based",
    "person_based",
    "context_based",
)


class RecommendationGenerator(Protocol):
    """Model boundary used by :class:`AnswerCreator`.

    A real LLM adapter can implement this protocol without changing the public
    ``get_answer(payload, memory_context)`` contract.  Tests can inject a fake
    implementation and run without an API key.
    """

    def generate_llm_only(self, payload: Mapping[str, Any]) -> Recommendation:
        """Generate one candidate without retrieved memories."""

    def generate_rag_based(
        self,
        payload: Mapping[str, Any],
        memory: Mapping[str, Any],
    ) -> Recommendation:
        """Generate one candidate grounded in exactly one retrieved memory."""


class TemplateRecommendationGenerator:
    """Offline generator that keeps the contract runnable before LLM wiring.

    The service layer and JSON contract are production-shaped, while this
    implementation is deliberately deterministic.  It will be replaced by an
    injected LLM adapter in the next development stage.
    """

    def generate_llm_only(self, payload: Mapping[str, Any]) -> Recommendation:
        draft = str(payload["draft"]).strip()
        preview = _preview(draft)
        return {
            "fact_based": [
                {"text": f"'{preview}'와 관련된 사실을 최근 대화에서 다시 확인해 보세요."}
            ],
            "person_based": [
                {"text": "상대방의 선호나 의도를 직접 확인해 보세요."}
            ],
            "context_based": [
                {"text": f"현재 대화에서 '{preview}'와 이어지는 상황을 확인해 보세요."}
            ],
        }

    def generate_rag_based(
        self,
        payload: Mapping[str, Any],
        memory: Mapping[str, Any],
    ) -> Recommendation:
        content = str(memory["content"]).strip()
        return {
            "fact_based": [{"text": f"기억에 따르면 {content}"}],
            "person_based": [
                {"text": f"'{_preview(content)}'와 관련된 상대방의 관심사나 선호를 고려해 보세요."}
            ],
            "context_based": [
                {"text": f"'{_preview(content)}'가 현재 대화와 어떻게 이어지는지 확인해 보세요."}
            ],
        }


class AnswerCreator:
    """Create one LLM-only candidate and one RAG candidate per memory."""

    def __init__(self, generator: RecommendationGenerator | None = None) -> None:
        self._generator = generator or TemplateRecommendationGenerator()

    def invoke(self, state: Mapping[str, Any]) -> Dict[str, Any]:
        """Return the exact answer-generator output defined by the JSON spec.

        Input state::

            {
              "request": payload,
              "memory_context": memory_context
            }

        Output::

            {"candidates": [llm_only_candidate, *rag_based_candidates]}
        """

        if not isinstance(state, Mapping):
            raise ValueError("state must be an object")

        payload = _validate_payload(state.get("request"))
        memories = _validate_memory_context(
            state.get("memory_context"),
            expected_count=payload["k"],
        )

        candidates: List[Dict[str, Any]] = [
            {
                "candidate_id": "llm-001",
                "candidate_type": "llm_only",
                "recommendations": _validate_recommendations(
                    self._generator.generate_llm_only(payload)
                ),
                "used_memory_ids": [],
            }
        ]

        for index, memory in enumerate(memories, start=1):
            candidates.append(
                {
                    "candidate_id": f"rag-{index:03d}",
                    "candidate_type": "rag_based",
                    "recommendations": _validate_recommendations(
                        self._generator.generate_rag_based(payload, memory)
                    ),
                    "used_memory_ids": [memory["memory_id"]],
                }
            )

        return {"candidates": candidates}


def get_answer(payload: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    """Public entry point used by UnderTone."""

    return AnswerCreator().invoke({"request": payload, "memory_context": context})


def _validate_payload(value: Any) -> Dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("payload must be an object")

    draft = value.get("draft")
    if not isinstance(draft, str) or not draft.strip():
        raise ValueError("payload.draft must be a non-empty string")

    k = value.get("k")
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("payload.k must be a positive integer")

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

    return value


def _validate_memory_context(value: Any, expected_count: int) -> List[Dict[str, Any]]:
    if not isinstance(value, dict):
        raise ValueError("memory_context must be an object")

    memories = value.get("retrieved_memories")
    if not isinstance(memories, list):
        raise ValueError("memory_context.retrieved_memories must be an array")
    if len(memories) != expected_count:
        raise ValueError(
            "memory_context.retrieved_memories must contain exactly payload.k items "
            f"(expected {expected_count}, got {len(memories)})"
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

        content = memory.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ValueError(
                f"retrieved_memories[{memory_index}].content must be a non-empty string"
            )

        evidence_ids = memory.get("evidence_message_ids")
        if not isinstance(evidence_ids, list) or not all(
            isinstance(item, str) and item.strip() for item in evidence_ids
        ):
            raise ValueError(
                f"retrieved_memories[{memory_index}].evidence_message_ids "
                "must be an array of non-empty strings"
            )

        validated.append(memory)

    return validated


def _validate_recommendations(value: Any) -> Recommendation:
    if not isinstance(value, dict):
        raise ValueError("generated recommendations must be an object")
    if set(value) != set(RECOMMENDATION_CATEGORIES):
        raise ValueError(
            "generated recommendations must contain exactly fact_based, "
            "person_based, and context_based"
        )

    normalized: Recommendation = {}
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


def _preview(text: str, limit: int = 32) -> str:
    compact = " ".join(text.split())
    return compact if len(compact) <= limit else f"{compact[:limit]}…"
