import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python_backend"))

import asyncio
import re
import unittest
from unittest.mock import patch

from langchain_core.runnables import RunnableLambda

from answer_generator import (
    AnswerGenerator,
    GeneratedRecommendation,
    HallucinationCheck,
    HallucinationDetectedError,
    create_openai_answer_generator,
    get_answer,
)
from pydantic import ValidationError
from answer_verifier import preprocessed_input


class FakeLLM:
    """외부 API 없이 생성 작업의 개수와 순서를 검증한다."""

    def __init__(self):
        self.hallucination_prompts = []

    def with_structured_output(self, schema):
        def generate(prompt_value):
            system_message = prompt_value.messages[0].content
            user_message = prompt_value.messages[-1].content

            if schema is HallucinationCheck:
                self.hallucination_prompts.append(user_message)
                return schema(
                    has_hallucination=False,
                    reason="허용된 근거와 일치합니다.",
                )

            category_match = re.search(
                r"평가 카테고리:\s*(\w+)", system_message
            )
            if category_match is None:
                raise AssertionError("프롬프트에 카테고리가 없습니다.")
            category = category_match.group(1)

            memory_match = re.search(
                r'"memory_id":\s*"([^"]+)"', user_message
            )
            suffix = memory_match.group(1) if memory_match else "llm-only"
            return schema(text=f"{category}:{suffix}")

        return RunnableLambda(generate)


class ScriptedHallucinationLLM:
    """환각 판정 순서를 지정해 재생성과 차단 흐름을 검증한다."""

    def __init__(self, checks):
        self.checks = list(checks)
        self.generation_count = 0
        self.hallucination_prompts = []

    def with_structured_output(self, schema):
        if schema is HallucinationCheck:
            def check(prompt_value):
                self.hallucination_prompts.append(
                    prompt_value.messages[-1].content
                )
                if not self.checks:
                    raise AssertionError("준비한 환각 판정이 부족합니다.")
                has_hallucination = self.checks.pop(0)
                return schema(
                    has_hallucination=has_hallucination,
                    reason=(
                        "입력에 없는 사실입니다."
                        if has_hallucination
                        else "허용된 근거와 일치합니다."
                    ),
                )

            return RunnableLambda(check)

        def generate(_prompt_value):
            self.generation_count += 1
            return schema(text=f"테스트 답변 {self.generation_count}")

        return RunnableLambda(generate)


PAYLOAD = {
    "draft": "생일에 그때 뭐 해?",
    "id": "yoosung0714",
    "k": 2,
    "metadata": {
        "session_id": "default-1to1",
        "index": 1,
        "conversation_date": "2026-07-13",
        "id": "2026-07-13-000003-d88c85c9",
    },
    "recent_messages": [
        {
            "message_id": "0106",
            "text": "내 생일은 4월 29일이야.",
        }
    ],
}


MEMORIES = {
    "retrieved_memories": [
        {
            "memory_id": "mem-001",
            "category": "fact_based",
            "content": "내 생일은 4월 29일이야.",
            "evidence_message_ids": ["msg-001"],
        },
        {
            "memory_id": "mem-003",
            "category": "person_based",
            "content": "꽃 선물을 받으면 기분이 좋아.",
            "evidence_message_ids": ["msg-003"],
        },
        {
            "memory_id": "mem-002",
            "category": "fact_based",
            "content": "이번 주 토요일에는 부산에 갈 거야.",
            "evidence_message_ids": ["msg-002"],
        },
        {
            "memory_id": "mem-005",
            "category": "context_based",
            "content": "생일 당일에는 아직 별 계획이 없어.",
            "evidence_message_ids": ["msg-005"],
        },
        {
            "memory_id": "mem-004",
            "category": "person_based",
            "content": "요즘 풋살하는 재미에 푹 빠져 있어.",
            "evidence_message_ids": ["msg-004"],
        },
        {
            "memory_id": "mem-006",
            "category": "context_based",
            "content": "아까 네가 한 말 때문에 조금 서운했어.",
            "evidence_message_ids": ["msg-006"],
        },
    ],
    "conversation_context": "0106 : 안녕\n0141 : 응, 안녕!",
}


class AnswerGeneratorTests(unittest.TestCase):
    def setUp(self):
        llm = FakeLLM()
        self.llm = llm
        self.generator = AnswerGenerator(llm, llm, llm)

    def assert_contract(self, result):
        self.assertEqual(result["draft"], PAYLOAD["draft"])
        self.assertEqual(result["id"], PAYLOAD["id"])
        self.assertEqual(
            result["conversation_context"],
            MEMORIES["conversation_context"],
        )

        expected_texts = {
            "fact_based": [
                "fact_based:llm-only",
                "fact_based:mem-001",
                "fact_based:mem-002",
            ],
            "person_based": [
                "person_based:llm-only",
                "person_based:mem-003",
                "person_based:mem-004",
            ],
            "context_based": [
                "context_based:llm-only",
                "context_based:mem-005",
                "context_based:mem-006",
            ],
        }

        for category, expected in expected_texts.items():
            items = result["recommendations"][category]
            self.assertEqual([item["text"] for item in items], expected)
            self.assertEqual(
                [item["rag"] for item in items],
                [False, True, True],
            )
            self.assertTrue(all(item["metadata"] == {} for item in items))

    def test_invoke_preserves_contract_and_category_order(self):
        self.assert_contract(self.generator.invoke(PAYLOAD, MEMORIES))

    def test_ainvoke_preserves_contract_and_category_order(self):
        result = asyncio.run(self.generator.ainvoke(PAYLOAD, MEMORIES))
        self.assert_contract(result)

    def test_no_memories_returns_llm_only_and_no_memory_notice(self):
        memory_context = {
            "retrieved_memories": [],
            "conversation_context": "",
        }
        result = self.generator.invoke(PAYLOAD, memory_context)

        for category in (
            "fact_based",
            "person_based",
            "context_based",
        ):
            self.assertEqual(
                result["recommendations"][category],
                [
                    {
                        "text": f"{category}:llm-only",
                        "rag": False,
                        "metadata": {},
                    },
                    {
                        "text": "관련된 과거 대화 기록이 없습니다.",
                        "rag": False,
                        "metadata": {},
                    },
                ],
            )
        self.assertEqual(len(self.llm.hallucination_prompts), 3)

    def test_no_memory_notice_is_added_only_to_missing_categories(self):
        memory_context = {
            "retrieved_memories": [MEMORIES["retrieved_memories"][0]],
            "conversation_context": MEMORIES["conversation_context"],
        }
        result = self.generator.invoke(PAYLOAD, memory_context)

        self.assertEqual(len(result["recommendations"]["fact_based"]), 2)
        for category in ("person_based", "context_based"):
            self.assertEqual(
                result["recommendations"][category][-1]["text"],
                "관련된 과거 대화 기록이 없습니다.",
            )

    def test_rejects_more_than_k_memories_per_category(self):
        payload = {**PAYLOAD, "k": 1}
        with self.assertRaisesRegex(ValueError, "payload.k=1"):
            self.generator.invoke(payload, MEMORIES)

    def test_output_is_accepted_by_verifier_preprocessing(self):
        result = self.generator.invoke(PAYLOAD, MEMORIES)
        verifier_input = preprocessed_input(result)

        for category in (
            "fact_based",
            "person_based",
            "context_based",
        ):
            self.assertEqual(
                verifier_input[category]["recent_messages"],
                MEMORIES["conversation_context"],
            )

    def test_get_answer_uses_default_generator_wrapper(self):
        with patch(
            "answer_generator._get_default_answer_generator",
            return_value=self.generator,
        ):
            result = asyncio.run(get_answer(PAYLOAD, MEMORIES))

        self.assert_contract(result)

    def test_hallucination_check_uses_only_sources_allowed_by_path(self):
        self.generator.invoke(PAYLOAD, MEMORIES)

        self.assertEqual(len(self.llm.hallucination_prompts), 9)
        llm_only_prompt = self.llm.hallucination_prompts[0]
        self.assertIn("생성 경로: LLM_ONLY", llm_only_prompt)
        self.assertIn("(이 생성 경로에는 제공되지 않음)", llm_only_prompt)
        self.assertNotIn('"memory_id"', llm_only_prompt)

        first_rag_prompt = self.llm.hallucination_prompts[3]
        self.assertIn("생성 경로: RAG", first_rag_prompt)
        self.assertIn('"memory_id": "mem-001"', first_rag_prompt)
        self.assertNotIn('"memory_id": "mem-002"', first_rag_prompt)

    def test_hallucinated_candidate_is_regenerated_before_return(self):
        llm = ScriptedHallucinationLLM(
            [True, False, False, False]
        )
        generator = AnswerGenerator(llm, llm, llm)
        memory_context = {
            "retrieved_memories": [],
            "conversation_context": "",
        }

        result = generator.invoke(PAYLOAD, memory_context)

        self.assertEqual(
            result["recommendations"]["fact_based"][0]["text"],
            "테스트 답변 2",
        )
        self.assertEqual(llm.generation_count, 4)

    def test_persistent_hallucination_is_not_returned(self):
        llm = ScriptedHallucinationLLM([True, True])
        generator = AnswerGenerator(llm, llm, llm)
        memory_context = {
            "retrieved_memories": [],
            "conversation_context": "",
        }

        with self.assertRaisesRegex(
            HallucinationDetectedError,
            "재생성 후에도 환각 검사",
        ):
            generator.invoke(PAYLOAD, memory_context)

    def test_openai_factory_uses_openai_api_key_and_model(self):
        llm = FakeLLM()
        with patch("answer_generator.init_chat_model", return_value=llm) as init:
            generator = create_openai_answer_generator(api_key="test-key")

        self.assertIsInstance(generator, AnswerGenerator)
        init.assert_called_once_with(
            model="gpt-5-nano",
            model_provider="openai",
            api_key="test-key",
        )

    def test_generated_text_rejects_advice_and_generation_explanation(self):
        invalid_texts = (
            "생일 계획을 확인하세요.",
            "4월 29일 생일엔 뭐 해? 간결하게 질문합니다.",
            "생일에 뭐 하면 좋을까?",
            "생일에 뭐 하면 좋을지 아이디어 있어?",
            '생일엔 뭐 해?」description\\":\\"설명',
            "4월 29일 생일 당일엔 뭐 해? hard to adjust?",
            "가" * 81,
        )
        for text in invalid_texts:
            with self.subTest(text=text):
                with self.assertRaises(ValidationError):
                    GeneratedRecommendation(text=text)

    def test_generated_text_removes_trailing_invalid_punctuation(self):
        result = GeneratedRecommendation(text="생일에 뭐 해?,")
        self.assertEqual(result.text, "생일에 뭐 해?")


if __name__ == "__main__":
    unittest.main()
