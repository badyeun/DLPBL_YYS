from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python_backend"))

from memory_rag.memory_processor import (  # noqa: E402
    MemoryProcessingResult,
    MemoryProcessor,
    ProcessedMemoryCandidate,
)
from memory_rag.filesys_manager import FileSysManager  # noqa: E402


class FakeStructuredLLM:
    def __init__(self, response: MemoryProcessingResult) -> None:
        self.response = response
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)
        return self.response


class MemoryProcessorTest(unittest.TestCase):
    def test_fact_is_copied_verbatim_and_nonfacts_are_preprocessed(self) -> None:
        llm = FakeStructuredLLM(
            MemoryProcessingResult(
                fact_message_ids=["friend-msg-001"],
                processed_memories=[
                    ProcessedMemoryCandidate(
                        category="person_based",
                        content="요즘 풋살하는 재미에 푹 빠져 있어.",
                        evidence_message_ids=[
                            "friend-msg-002",
                            "friend-msg-003",
                        ],
                        person_evidence_type="inferred",
                        person_subject="counterpart",
                    ),
                    ProcessedMemoryCandidate(
                        category="context_based",
                        content="주말 일정에 대한 답을 아직 기다리고 있어.",
                        evidence_message_ids=[
                            "user-min-msg-004",
                            "friend-msg-005",
                        ],
                    ),
                ],
            )
        )
        processor = MemoryProcessor(llm=llm)
        result = processor.process(
            {
                "metadata": {
                    "session_id": "default-1to1",
                    "conversation_date": "2026-07-13",
                    "id": "user-min",
                },
                "recent_messages": [
                    {
                        "message_id": "friend-msg-001",
                        "text": "내 생일은 4월 29일이야 ㅋㅋ",
                    },
                    {
                        "message_id": "friend-msg-002",
                        "text": "풋살 시작했는데 재밌어",
                    },
                    {
                        "message_id": "friend-msg-003",
                        "text": "오늘도 풋살하러 가",
                    },
                    {
                        "message_id": "user-min-msg-004",
                        "text": "주말에 만날래?",
                    },
                    {
                        "message_id": "friend-msg-005",
                        "text": "일정 보고 알려줄게",
                    },
                ],
            }
        )

        memories = result["memories"]
        self.assertEqual(memories[0]["category"], "fact_based")
        self.assertEqual(memories[0]["content"], "내 생일은 4월 29일이야 ㅋㅋ")
        self.assertEqual(memories[1]["category"], "person_based")
        self.assertEqual(len(memories[1]["evidence_message_ids"]), 2)
        self.assertEqual(memories[2]["category"], "context_based")
        self.assertEqual(memories[2]["expires_on"], "2026-07-20")

    def test_local_user_message_cannot_be_saved_as_counterpart_fact(self) -> None:
        processor = MemoryProcessor(
            llm=FakeStructuredLLM(
                MemoryProcessingResult(
                    fact_message_ids=["user-min-msg-001"]
                )
            )
        )
        result = processor.process(
            {
                "metadata": {
                    "session_id": "s",
                    "conversation_date": "2026-07-13",
                    "id": "user-min",
                },
                "recent_messages": [
                    {
                        "message_id": "user-min-msg-001",
                        "text": "내 생일은 4월 29일이야.",
                    }
                ],
            }
        )
        self.assertEqual(result["memories"], [])
        self.assertEqual(result["rejections"][0]["reason"], "local_user_message")

    def test_preference_and_unresolved_plan_cannot_be_saved_as_facts(self) -> None:
        processor = MemoryProcessor(
            llm=FakeStructuredLLM(
                MemoryProcessingResult(
                    fact_message_ids=[
                        "friend-msg-001",
                        "friend-msg-002",
                    ]
                )
            )
        )
        result = processor.process(
            {
                "metadata": {
                    "session_id": "s",
                    "conversation_date": "2026-07-16",
                    "id": "user-min",
                },
                "recent_messages": [
                    {
                        "message_id": "friend-msg-001",
                        "text": "난 축구 볼 때 페퍼로니 피자가 제일 좋아.",
                    },
                    {
                        "message_id": "friend-msg-002",
                        "text": "경기 볼 장소는 아직 못 정했어.",
                    },
                ],
            }
        )

        self.assertEqual(result["memories"], [])
        self.assertEqual(
            {item["reason"] for item in result["rejections"]},
            {
                "preference_misclassified_as_fact",
                "unresolved_context_misclassified_as_fact",
            },
        )


    def test_past_expiration_date_falls_back_to_default_window(self) -> None:
        # LLM이 대화 날짜(2026-07-16)보다 과거인 만료일을 주면 저장 즉시 만료된다.
        # 이 경우 기본 유효기간(대화일+7일)으로 대체되어야 한다.
        processor = MemoryProcessor(
            llm=FakeStructuredLLM(
                MemoryProcessingResult(
                    processed_memories=[
                        ProcessedMemoryCandidate(
                            category="context_based",
                            content="경기 볼 장소를 금요일 전까지 정해야 해.",
                            evidence_message_ids=["friend-msg-001"],
                            expires_on="2026-07-15",
                        )
                    ]
                )
            )
        )
        result = processor.process(
            {
                "metadata": {
                    "session_id": "s",
                    "conversation_date": "2026-07-16",
                    "id": "user-min",
                },
                "recent_messages": [
                    {
                        "message_id": "friend-msg-001",
                        "text": "경기 볼 장소는 아직 못 정했어.",
                    }
                ],
            }
        )
        self.assertEqual(result["memories"][0]["expires_on"], "2026-07-23")


class FakeRAG:
    def __init__(self) -> None:
        self.retrieve_calls = []
        self.upserted = []

    def retrieve(self, **kwargs):
        self.retrieve_calls.append(kwargs)
        return {"retrieved_memories": []}

    def list_memories(self, session_id):
        return []

    def upsert_memories(self, memories):
        self.upserted = list(memories)
        return {"created": len(self.upserted), "updated": 0, "unchanged": 0}

    def resolve_context_memories(self, memory_ids):
        return len(list(memory_ids))


class FileSysManagerFlowTest(unittest.TestCase):
    def test_draft_search_does_not_run_memory_processor(self) -> None:
        class ProcessorThatMustNotRun:
            def process(self, *args, **kwargs):
                raise AssertionError("draft 검색 중 전처리기가 실행되면 안 됩니다")

        rag = FakeRAG()
        manager = FileSysManager(processor=ProcessorThatMustNotRun(), rag=rag)
        result = manager.invoke(
            {
                "draft": "생일에 그때 뭐 해?",
                "k": 2,
                "metadata": {
                    "session_id": "s",
                    "conversation_date": "2026-07-13",
                },
                "conversation_context": [
                    {
                        "id": "friend",
                        "content": {"text": "완료된 메시지", "image": None},
                    }
                ],
            }
        )

        self.assertEqual(result["retrieved_memories"], [])
        self.assertEqual(
            result["conversation_context"],
            'friend : "완료된 메시지"',
        )
        self.assertEqual(len(rag.retrieve_calls), 1)

    def test_missing_conversation_context_yields_empty_string(self) -> None:
        rag = FakeRAG()
        manager = FileSysManager(rag=rag)
        result = manager.invoke(
            {
                "draft": "현재 입력",
                "metadata": {"session_id": "s"},
            }
        )
        self.assertEqual(result["conversation_context"], "")

    def test_answer_context_is_limited_to_latest_50_messages(self) -> None:
        rag = FakeRAG()
        manager = FileSysManager(rag=rag)
        supplied_context = [
            {
                "id": "friend",
                "content": {"text": f"메시지 {index}", "image": None},
            }
            for index in range(60)
        ]

        result = manager.invoke(
            {
                "draft": "현재 입력",
                "metadata": {"session_id": "s"},
                "conversation_context": supplied_context,
            }
        )

        lines = result["conversation_context"].split("\n")
        self.assertEqual(len(lines), 50)
        self.assertEqual(lines[0], 'friend : "메시지 10"')
        self.assertEqual(lines[-1], 'friend : "메시지 59"')

    def test_update_processes_and_stores_completed_messages(self) -> None:
        llm = FakeStructuredLLM(
            MemoryProcessingResult(fact_message_ids=["friend-msg-001"])
        )
        rag = FakeRAG()
        manager = FileSysManager(processor=MemoryProcessor(llm=llm), rag=rag)
        result = manager.update(
            {
                "metadata": {
                    "session_id": "s",
                    "conversation_date": "2026-07-13",
                    "id": "user-min",
                },
                "recent_messages": [
                    {
                        "message_id": "friend-msg-001",
                        "text": "내 생일은 4월 29일이야.",
                    }
                ],
            }
        )

        self.assertTrue(result["ok"])
        self.assertEqual(result["stored"]["created"], 1)
        self.assertEqual(rag.upserted[0]["content"], "내 생일은 4월 29일이야.")

    def test_existing_memory_can_be_updated_and_context_resolved(self) -> None:
        processor = MemoryProcessor(
            llm=FakeStructuredLLM(
                MemoryProcessingResult(
                    processed_memories=[
                        ProcessedMemoryCandidate(
                            category="person_based",
                            content="요즘 풋살하는 재미에 푹 빠져 있어.",
                            evidence_message_ids=["friend-msg-002"],
                            person_evidence_type="explicit",
                            person_subject="counterpart",
                            existing_memory_id="mem-person-1",
                        )
                    ],
                    resolved_context_memory_ids=["mem-context-1"],
                )
            )
        )
        result = processor.process(
            {
                "metadata": {
                    "session_id": "s",
                    "conversation_date": "2026-07-13",
                    "id": "user-min",
                },
                "recent_messages": [
                    {
                        "message_id": "friend-msg-002",
                        "text": "풋살화까지 샀어",
                    }
                ],
            },
            existing_memories=[
                {
                    "memory_id": "mem-person-1",
                    "category": "person_based",
                    "content": "풋살에 관심이 있어.",
                    "evidence_message_ids": ["friend-msg-001"],
                },
                {
                    "memory_id": "mem-context-1",
                    "category": "context_based",
                    "content": "주말 일정의 답을 기다리고 있어.",
                    "evidence_message_ids": ["friend-msg-003"],
                },
            ],
        )

        self.assertEqual(result["memories"][0]["memory_id"], "mem-person-1")
        self.assertEqual(
            result["memories"][0]["evidence_message_ids"],
            ["friend-msg-001", "friend-msg-002"],
        )
        self.assertEqual(
            result["resolved_context_memory_ids"],
            ["mem-context-1"],
        )

    def test_inferred_person_memory_requires_two_counterpart_messages(self) -> None:
        processor = MemoryProcessor(
            llm=FakeStructuredLLM(
                MemoryProcessingResult(
                    processed_memories=[
                        ProcessedMemoryCandidate(
                            category="person_based",
                            content="풋살을 좋아해.",
                            evidence_message_ids=["friend-msg-001"],
                            person_evidence_type="inferred",
                            person_subject="counterpart",
                        )
                    ]
                )
            )
        )
        result = processor.process(
            {
                "metadata": {
                    "session_id": "s",
                    "conversation_date": "2026-07-13",
                    "id": "user-min",
                },
                "recent_messages": [
                    {
                        "message_id": "friend-msg-001",
                        "text": "오늘 풋살하러 가.",
                    }
                ],
            }
        )
        self.assertEqual(result["memories"], [])
        self.assertEqual(
            result["rejections"][0]["reason"],
            "insufficient_inferred_evidence",
        )

    def test_third_party_cannot_be_saved_as_person_memory(self) -> None:
        processor = MemoryProcessor(
            llm=FakeStructuredLLM(
                MemoryProcessingResult(
                    processed_memories=[
                        ProcessedMemoryCandidate(
                            category="person_based",
                            content="이강인 선수는 실력이 뛰어나.",
                            evidence_message_ids=["friend-msg-001"],
                            person_evidence_type="explicit",
                            person_subject="third_party",
                        )
                    ]
                )
            )
        )
        result = processor.process(
            {
                "metadata": {
                    "session_id": "s",
                    "conversation_date": "2026-07-13",
                    "id": "user-min",
                },
                "recent_messages": [
                    {
                        "message_id": "friend-msg-001",
                        "text": "이강인 선수는 실력이 뛰어나.",
                    }
                ],
            }
        )
        self.assertEqual(result["memories"], [])
        self.assertEqual(
            result["rejections"][0]["reason"],
            "person_subject_is_not_counterpart",
        )

    def test_safe_report_prefix_is_normalized_instead_of_rejected(self) -> None:
        processor = MemoryProcessor(
            llm=FakeStructuredLLM(
                MemoryProcessingResult(
                    processed_memories=[
                        ProcessedMemoryCandidate(
                            category="person_based",
                            content="상대방은 히사이시조의 음악을 좋아해.",
                            evidence_message_ids=["friend-msg-001"],
                            person_evidence_type="explicit",
                            person_subject="counterpart",
                        )
                    ]
                )
            )
        )
        result = processor.process(
            {
                "metadata": {
                    "session_id": "s",
                    "conversation_date": "2026-07-13",
                    "id": "user-min",
                },
                "recent_messages": [
                    {
                        "message_id": "friend-msg-001",
                        "text": "난 히사이시조 음악을 좋아해.",
                    }
                ],
            }
        )
        self.assertEqual(
            result["memories"][0]["content"],
            "히사이시조의 음악을 좋아해.",
        )

    def test_preference_wording_requires_matching_source_expression(self) -> None:
        processor = MemoryProcessor(
            llm=FakeStructuredLLM(
                MemoryProcessingResult(
                    processed_memories=[
                        ProcessedMemoryCandidate(
                            category="person_based",
                            content="키링을 패션 아이템으로 사용하는 걸 좋아해.",
                            evidence_message_ids=["friend-msg-001"],
                            person_evidence_type="explicit",
                            person_subject="counterpart",
                        )
                    ]
                )
            )
        )
        result = processor.process(
            {
                "metadata": {
                    "session_id": "s",
                    "conversation_date": "2026-07-13",
                    "id": "user-min",
                },
                "recent_messages": [
                    {
                        "message_id": "friend-msg-001",
                        "text": "요즘 어른들도 키링을 많이 구매해.",
                    }
                ],
            }
        )
        self.assertEqual(result["memories"], [])
        self.assertEqual(
            result["rejections"][0]["reason"],
            "missing_explicit_person_expression",
        )


if __name__ == "__main__":
    unittest.main()
