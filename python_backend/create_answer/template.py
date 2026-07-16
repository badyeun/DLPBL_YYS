"""Deterministic offline recommendation generator."""

from __future__ import annotations

from typing import Any, Mapping

from .schema import GeneratedRecommendation, GeneratedRecommendationItem, preview


class TemplateRecommendationGenerator:
    """Keep the answer-generator contract runnable without an external model."""

    def generate_llm_only(
        self,
        payload: Mapping[str, Any],
    ) -> GeneratedRecommendation:
        draft = str(payload["draft"]).strip()
        draft_preview = preview(draft)
        return {
            "fact_based": [
                {
                    "text": (
                        f"'{draft_preview}'와 관련된 사실을 최근 대화에서 "
                        "다시 확인해 보세요."
                    )
                }
            ],
            "person_based": [
                {"text": "상대방의 선호나 의도를 직접 확인해 보세요."}
            ],
            "context_based": [
                {
                    "text": (
                        f"현재 대화에서 '{draft_preview}'와 이어지는 상황을 "
                        "확인해 보세요."
                    )
                }
            ],
        }

    def generate_rag_based(
        self,
        payload: Mapping[str, Any],
        memory: Mapping[str, Any],
        conversation_context: str,
    ) -> GeneratedRecommendationItem:
        content = str(memory["content"]).strip()
        category = str(memory["category"])
        prefixes = {
            "fact_based": "기억에 따르면 ",
            "person_based": "상대방에 대해 기억할 점: ",
            "context_based": "대화 맥락에서 기억할 점: ",
        }
        return {"text": f"{prefixes[category]}{content}"}
