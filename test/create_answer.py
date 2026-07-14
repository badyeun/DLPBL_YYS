"""Dummy answer creation agent contract.

팀원 담당 범위:
- 현재 입력 + 단기 맥락으로 context 기반 후보를 만든다.
- 현재 입력 + 기억관리 에이전트가 준 retrieved_memories로 RAG 기반 후보를 만든다.
- 후보를 평가하거나 최종 선택하지 않는다.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List


class AnswerCreator:
    """답변 생성 에이전트 더미."""

    agent_id = "answer-creator-dummy"

    def invoke(self, state: Dict[str, Any]) -> Dict[str, Any]:
        '''
        state : 어떤형식을 받아서?
        memories : 어떤형식을 보낼지 - 지금 그냥 정하기.
        '''

        request = state.get("request", {}) or {}
        memory_context = state.get("memory_context", {}) or {}
        draft = (request.get("draft") or "").strip()
        k = _safe_k(request.get("k", 2))
        memories = memory_context.get("retrieved_memories", []) or []

        memory = memories[0]["content"] if memories else "검색된 기억 없음"
        return {
            "candidates": [
                {
                    "recommendations": {
                        "fact_based": _items(k, f"기억: {memory}"),
                        "person_based": _items(k, "생일에 받고 싶은 선물이 있어?"),
                        "context_based": _items(k, f"{draft}라고 물어봐."),
                    }
                }
            ]
        }


def get_answer(payload: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    """Convenience function used by UnderTone."""

    return AnswerCreator().invoke({"request": payload, "memory_context": context})


def _safe_k(value: Any) -> int:
    try:
        return max(1, min(int(value), 10))
    except (TypeError, ValueError):
        return 2


def _items(k: int, text: str) -> List[Dict[str, Any]]:
    return [{"text": f"{text} ({idx})"} for idx in range(1, k + 1)]


def _context_candidate(draft: str, k: int, memory_context: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "candidate_id": "candidate-context-dummy",
        "candidate_type": "context_based",
        "used_inputs": ["draft", "short_term_context"],
        "short_reason": "현재 입력과 최근 대화 흐름만 사용한 더미 후보입니다.",
        "recommendations": {
            "context_based": _items("context_based", "최근 대화맥락기반 추천", k, draft, "create_answer_context_dummy")
        },
        "used_memory_ids": [],
        "evidence_message_ids": [],
        "uncertainty": "dummy_no_real_model",
    }


def _rag_candidate(draft: str, k: int, memories: List[Dict[str, Any]]) -> Dict[str, Any]:
    used_memory_ids = [m.get("memory_id") for m in memories if m.get("memory_id")]
    evidence_ids: List[Any] = []
    for memory in memories:
        evidence_ids.extend(memory.get("evidence_message_ids", []) or [])
    return {
        "candidate_id": "candidate-rag-dummy",
        "candidate_type": "rag_based",
        "used_inputs": ["draft", "retrieved_memories"],
        "short_reason": "기억관리 에이전트가 준 검색 기억을 사용한 더미 후보입니다.",
        "recommendations": {
            "fact_based": _items("fact_based", "사실기반 추천", k, draft, "create_answer_rag_dummy"),
            "person_based": _items("person_based", "인물정보기반 추천", k, draft, "create_answer_rag_dummy"),
        },
        "used_memory_ids": used_memory_ids,
        "evidence_message_ids": evidence_ids,
        "uncertainty": "dummy_no_real_rag",
    }
