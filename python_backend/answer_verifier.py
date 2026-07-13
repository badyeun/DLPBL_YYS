"""Dummy answer verification agent contract.

팀원 담당 범위:
- 답변 생성 에이전트가 만든 후보 A/B를 비교한다.
- 최종 UI에 반환할 3개 카테고리 추천을 확정한다.
- 새로운 검색이나 기억 갱신은 하지 않는다.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List


class AnswerVerifier:
    """답변 평가 에이전트 더미."""

    agent_id = "answer-verifier-dummy"

    def invoke(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Verify and merge answer candidates.

        Input state shape:
            output of AnswerCreator.invoke

        Output shape:
            {
              "ok": True,
              "recommendations": {
                "fact_based": [...],
                "person_based": [...],
                "context_based": [...]
              },
              "decision": {...}
            }
        """

        candidates = state.get("candidates", []) or []
        recommendations = {
            "fact_based": [],
            "person_based": [],
            "context_based": [],
        }
        used_candidate_ids: List[str] = []
        evidence_message_ids: List[Any] = []

        for candidate in candidates:
            candidate_id = candidate.get("candidate_id")
            if candidate_id:
                used_candidate_ids.append(candidate_id)
            evidence_message_ids.extend(candidate.get("evidence_message_ids", []) or [])
            for category, items in (candidate.get("recommendations", {}) or {}).items():
                if category in recommendations:
                    recommendations[category].extend(items or [])

        recommendations = {category: _rerank(items) for category, items in recommendations.items()}

        return {
            "ok": True,
            "agent_id": self.agent_id,
            "module": "answer_verifier",
            "decision": {
                "strategy": "merge_context_and_rag_dummy",
                "selected_candidate_ids": used_candidate_ids,
                "reason": "더미 단계에서는 context 기반 후보와 RAG 기반 후보를 카테고리별로 병합합니다.",
                "checks": {
                    "context_fit": "not_evaluated_dummy",
                    "groundedness": "not_evaluated_dummy",
                    "recency": "not_evaluated_dummy",
                    "non_duplication": "rank_only_dummy",
                },
            },
            "recommendations": recommendations,
            "displayable": True,
            "evidence_message_ids": sorted(set(str(x) for x in evidence_message_ids)),
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }


def verify_answer(answers: Dict[str, Any]) -> Dict[str, Any]:
    """Convenience function used by UnderTone."""

    return AnswerVerifier().invoke(answers)


def _rerank(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    reranked = []
    for idx, item in enumerate(items, start=1):
        copied = dict(item)
        copied["rank"] = idx
        reranked.append(copied)
    return reranked
