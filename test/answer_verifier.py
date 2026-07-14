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
        for candidate in candidates:
            for category, items in (candidate.get("recommendations", {}) or {}).items():
                if category in recommendations:
                    recommendations[category].extend(items or [])

        return {"recommendations": recommendations}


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


if __name__ == "__main__":
    sample_answers = {
        "candidates": [
            {
                "recommendations": {
                    "fact_based": [
                        {"text": "상대방의 생일은 4월 29일이다."}
                    ],
                    "person_based": [
                        {"text": "생일에 받고 싶은 선물이 있어?"}
                    ],
                    "context_based": [
                        {"text": "생일에 그때 뭐 해?"}
                    ],
                }
            }
        ]
    }

    print(verify_answer(sample_answers))
