"""기억관리 → 답변생성 전체 파이프라인 터미널 실행기.

data/ 안의 대화 JSONL 폴더를 입력으로, 저장→검색(기억관리)→답변생성까지 한 번에 돌린다.

사용 예:
    # 1) 처음엔 --store로 그 주제 대화를 Chroma에 저장 (LLM 추출 1회)
    python run_pipeline.py --store --topic data/demo_football_plan \
        --draft "아 토요일 8시에 어디서 축구 볼지랑 피자 정하자"

    # 2) 저장 후에는 --store 없이 draft만 바꿔가며 빠르게 검색+답변 반복
    python run_pipeline.py --topic data/demo_football_plan --draft "생일 언제였지?"

    # 답변생성기 모드
    #   template(기본, 오프라인) : 고정 문구
    #   openai                   : 실제 LLM 문장
    #   ANSWER_GENERATOR_MODE=openai python run_pipeline.py ...
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "python_backend"))

from memory_rag.filesys_manager import FileSysManager  # noqa: E402
from memory_rag.jsonl_adapter import load_topic_payload  # noqa: E402
from create_answer import get_answer  # noqa: E402


def _dump(title: str, value: object) -> None:
    print(f"\n{'=' * 8} {title} {'=' * 8}")
    print(json.dumps(value, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="기억관리→답변생성 전체 파이프라인")
    parser.add_argument("--topic", default="data/demo_football_plan", help="대화 JSONL 폴더")
    parser.add_argument(
        "--draft",
        default="아 토요일 8시에 TV조선으로 어디서 같이 축구 볼지랑 페퍼로니 피자 먹을지 정하자",
        help="전송 전 현재 입력",
    )
    parser.add_argument("--k", type=int, default=2, help="카테고리별 최대 검색 개수")
    parser.add_argument(
        "--store",
        action="store_true",
        help="검색 전에 이 주제 대화를 먼저 Chroma에 저장 (첫 실행 시 필요)",
    )
    args = parser.parse_args()

    topic = args.topic if Path(args.topic).is_absolute() else str(ROOT / args.topic)
    manager = FileSysManager()

    # 1) (선택) 저장 — 완료 대화에서 기억 추출·저장
    if args.store:
        completed = load_topic_payload(topic, k=args.k)
        _dump("1. 저장 결과 (기억관리 update)", manager.update(completed))

    # 2) 기억관리 검색 — draft로 3카테고리 Top-k
    search = load_topic_payload(topic, draft=args.draft, k=args.k)
    search["id"] = search["metadata"]["id"]  # 답변생성기가 요구하는 최상위 id
    memory_context = manager.invoke(search)
    counts = Counter(m["category"] for m in memory_context["retrieved_memories"])
    _dump("2. 기억관리 출력 (memory_context)", memory_context)
    print(f"\n[카테고리별 검색 개수] {dict(counts)}")

    # 3) 답변생성 — memory_context를 받아 추천 생성
    answers = get_answer(search, memory_context)
    _dump("3. 답변생성 최종 출력 (recommendations)", answers["recommendations"])


if __name__ == "__main__":
    main()
