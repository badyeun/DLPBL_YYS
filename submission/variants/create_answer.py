from __future__ import annotations

import asyncio
import json
import os
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, Mapping

# from dotenv import load_dotenv
from utils import UPSTAGE_API_KEY, OPENAI_API_KEY
from langchain.chat_models import init_chat_model
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, ConfigDict, Field, field_validator


Category = Literal["fact_based", "person_based", "context_based"]
CATEGORIES: tuple[Category, ...] = (
    "fact_based",
    "person_based",
    "context_based",
)


class RecentMessage(BaseModel):
    """`payload.recent_messages` 항목."""

    model_config = ConfigDict(extra="allow")

    message_id: str
    text: str


class Payload(BaseModel):
    """1번 기억관리 시스템에 전달한 원본 payload."""

    model_config = ConfigDict(extra="allow")

    draft: str
    id: str
    k: int = Field(ge=0)
    metadata: dict[str, Any]
    recent_messages: list[RecentMessage]


class RetrievedMemory(BaseModel):
    """1번 기억관리 시스템이 검색한 기억 하나."""

    model_config = ConfigDict(extra="allow")

    memory_id: str
    category: Category
    content: str
    evidence_message_ids: list[str]


class MemoryContext(BaseModel):
    """1번 기억관리 시스템의 출력."""

    model_config = ConfigDict(extra="allow")

    retrieved_memories: list[RetrievedMemory]
    conversation_context: str


class GeneratedRecommendation(BaseModel):
    """LLM이 생성해야 하는 전송 가능한 답변 후보.

    `rag`와 `metadata`는 LLM이 판단하지 않고 AnswerGenerator가
    생성 경로에 따라 직접 붙인다.
    """

    text: str

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        value = value.strip().rstrip(",;:")
        if not value:
            raise ValueError("추천 text는 빈 문자열일 수 없습니다.")
        if len(value) > 80:
            raise ValueError("답변 text는 80자 이하여야 합니다.")

        forbidden_phrases = (
            "해 보세요",
            "언급하세요",
            "확인하세요",
            "문장을 유지",
            "간결하게 질문",
            "질문합니다",
            "답변입니다",
            "추천합니다",
            "뭐 하면 좋을까",
            "뭐를 하면 좋을까",
            "뭘 하면 좋을까",
            "뭐 하면 좋을지",
            "뭐를 하면 좋을지",
            "뭘 하면 좋을지",
            "아이디어 있어",
            '"description"',
            "description\\\"",
            "「",
            "」",
        )
        if any(phrase in value for phrase in forbidden_phrases):
            raise ValueError("바로 전송할 수 없는 조언형·설명형 답변입니다.")
        if re.search(r"[A-Za-z]", value):
            raise ValueError("한국어 답변에 영문 생성 잔여물이 포함되어 있습니다.")

        return value

CATEGORY_GUIDANCE: Mapping[Category, str] = {
    "fact_based": (
        "현재 draft와 관련된 사실, 사건, 날짜, 수치, 대상 정보를 정확히 "
        "반영한 실제 대화 문장을 작성하세요. 근거 없는 사실을 단정하지 마세요."
    ),
    "person_based": (
        "1:1 대화의 관계, 화자와 상대의 관심사·상태·취향, 상대에게 맞춘 "
        "배려를 반영한 실제 대화 문장을 작성하세요. 입력에 없는 개인 정보를 만들지 마세요."
        "인물 근거가 부족하다면 현재 대화에 필요한 선호를 자연스럽게 묻는 문장을 만드세요."
    ),
    "context_based": (
        "최근 대화 흐름, 생략된 지시어, 감정 분위기, 바로 이어지는 말로서의 "
        "자연스러움을 중심으로 실제 대화 문장을 작성하세요."
        "fact_based의 객관적 정보를 표현만 바꿔 반복하지 마세요."
        "새로운 화제로 갑자기 전환하거나 현재 흐름과 무관한 질문을 만들지 마세요."
    ),
}

NO_RETRIEVED_MEMORY_TEXT = "관련된 과거 대화 기록이 없습니다."


LLM_ONLY_SYSTEM_PROMPT = """
당신은 UnderTone 답변 추천 생성기입니다.
평가 카테고리: {category}

{category_guidance}

원본 payload만 사용하여 현재 draft를 자연스럽게 보완하거나 다시 쓴 한국어 답변을 정확히 1개 생성하세요.
검색 기억이나 payload에 없는 정보를 사용하지 마세요.
현재 메시지를 보내는 사람은 payload.id이며, 답변은 그 사람의 시점으로 작성하세요.
최우선은 draft의 질문·의도를 그대로 유지하는 것입니다. 입력에 없는 선물, 케이크, 카페, 식사, 파티 계획을 추가하지 마세요.
draft가 상대방의 계획을 묻는 질문이면 화자 자신의 계획을 추천받는 질문으로 바꾸지 마세요.
"생일에 뭐 하면 좋을까?" 또는 "뭐 하면 좋을지 아이디어 있어?"는 화자가 조언을 구하는 다른 의미이므로 금지합니다.
답변은 사용자가 수정 없이 상대에게 바로 전송할 수 있는 자연스러운 채팅 말투여야 합니다.
답변은 80자 이내의 짧은 한 문장으로 작성하세요.
"~해 보세요", "~하는 게 어때요?", "~를 언급하세요", "~를 확인하세요"처럼 사용자에게 조언하는 문장을 작성하지 마세요.
올바른 형태: "4월 29일 생일 당일엔 뭐 해?"
잘못된 형태: "생일 당일 계획을 물어보세요."
점수·순위·생성 이유·부가 설명을 함께 출력하지 마세요.
`rag`와 `metadata`는 시스템이 붙이므로 생성하지 마세요.
""".strip()


RAG_SYSTEM_PROMPT = """
당신은 UnderTone RAG 답변 추천 생성기입니다.
평가 카테고리: {category}

{category_guidance}

원본 payload, 대화 문맥, 그리고 현재 호출에 전달된 검색 기억 단 하나만 사용하세요.
검색 기억의 content를 실질적으로 반영한 한국어 답변을 정확히 1개 생성하세요.
다른 검색 기억을 추측하거나 섞지 마세요. 근거에 없는 사실을 만들지 마세요.
현재 메시지를 보내는 사람은 payload.id입니다. 검색 기억에 등장하는 다른 화자의 정보를 payload.id의 1인칭 정보로 바꾸지 마세요.
최우선은 draft의 질문·의도를 그대로 유지하는 것입니다. 입력에 없는 선물, 케이크, 카페, 식사, 파티 계획을 추가하지 마세요.
draft가 상대방의 계획을 묻는 질문이면 화자 자신의 계획을 추천받는 질문으로 바꾸지 마세요.
예를 들어 draft가 "생일에 그때 뭐 해?"라면 "4월 29일 생일 당일엔 뭐 해?"처럼 상대의 계획을 물어야 합니다.
"생일에 뭐 하면 좋을까?" 또는 "뭐 하면 좋을지 아이디어 있어?"는 화자가 조언을 구하는 다른 의미이므로 금지합니다.
답변은 사용자가 수정 없이 상대에게 바로 전송할 수 있는 자연스러운 채팅 말투여야 합니다.
답변은 80자 이내의 짧은 한 문장으로 작성하세요.
"~해 보세요", "~하는 게 어때요?", "~를 언급하세요", "~를 확인하세요"처럼 사용자에게 조언하는 문장을 작성하지 마세요.
올바른 형태: "4월 29일 생일 당일엔 뭐 해?"
잘못된 형태: "생일 당일 계획을 물어보세요."
점수·순위·생성 이유·부가 설명을 함께 출력하지 마세요.
`rag`와 `metadata`는 시스템이 붙이므로 생성하지 마세요.
""".strip()


def build_llm_only_prompt(category: Category) -> ChatPromptTemplate:
    system_prompt = LLM_ONLY_SYSTEM_PROMPT.format(
        category=category,
        category_guidance=CATEGORY_GUIDANCE[category],
    )
    return ChatPromptTemplate.from_messages(
        [
            ("system", system_prompt),
            (
                "user",
                "원본 payload JSON:\n<payload>\n{payload_json}\n</payload>",
            ),
        ]
    )


def build_rag_prompt(category: Category) -> ChatPromptTemplate:
    system_prompt = RAG_SYSTEM_PROMPT.format(
        category=category,
        category_guidance=CATEGORY_GUIDANCE[category],
    )
    return ChatPromptTemplate.from_messages(
        [
            ("system", system_prompt),
            (
                "user",
                "원본 payload JSON:\n<payload>\n{payload_json}\n</payload>\n\n"
                "대화 문맥:\n<conversation_context>\n{conversation_context}\n"
                "</conversation_context>\n\n"
                "이 추천에서만 사용할 검색 기억 JSON:\n"
                "<retrieved_memory>\n{memory_json}\n</retrieved_memory>",
            ),
        ]
    )


@dataclass(frozen=True)
class _GenerationJob:
    category: Category
    rag: bool
    chain_input: dict[str, str]


class AnswerGenerator:
    """LLM-only 답변과 기억별 RAG 답변 후보를 생성한다.

    카테고리별 출력 순서는 다음과 같다.

    1. payload만 사용한 LLM-only 답변 1개
    2. 검색 기억이 있으면 입력 순서대로 RAG 답변 n개
    3. 해당 카테고리의 기억이 없으면 메모리 없음 안내 1개

    `rag`와 `metadata`는 LLM 출력을 신뢰하지 않고 생성 경로에 따라
    이 클래스가 결정한다.
    """

    def __init__(
        self,
        fact_llm_generator: Any,
        person_llm_generator: Any,
        context_llm_generator: Any,
        *,
        max_concurrency: int | None = None,
    ) -> None:
        if max_concurrency is not None and max_concurrency < 1:
            raise ValueError("max_concurrency는 1 이상이어야 합니다.")

        llms: Mapping[Category, Any] = {
            "fact_based": fact_llm_generator,
            "person_based": person_llm_generator,
            "context_based": context_llm_generator,
        }

        self.max_concurrency = max_concurrency
        self.llm_only_chains = {}
        self.rag_chains = {}

        for category in CATEGORIES:
            structured_llm = llms[category].with_structured_output(
                GeneratedRecommendation
            )
            self.llm_only_chains[category] = (
                build_llm_only_prompt(category) | structured_llm
            ).with_retry(
                stop_after_attempt=2,
            )
            self.rag_chains[category] = (
                build_rag_prompt(category) | structured_llm
            ).with_retry(
                stop_after_attempt=2,
            )

    @staticmethod
    def _validate_inputs(
        payload: Payload | Mapping[str, Any],
        memory_context: MemoryContext | Mapping[str, Any],
    ) -> tuple[Payload, MemoryContext]:
        validated_payload = Payload.model_validate(payload)
        validated_memory_context = MemoryContext.model_validate(memory_context)

        memory_counts = Counter(
            memory.category
            for memory in validated_memory_context.retrieved_memories
        )
        for category in CATEGORIES:
            if memory_counts[category] > validated_payload.k:
                raise ValueError(
                    f"{category}: 검색 기억 {memory_counts[category]}개가 "
                    f"payload.k={validated_payload.k}를 초과했습니다."
                )

        return validated_payload, validated_memory_context

    @staticmethod
    def _json(value: BaseModel) -> str:
        return json.dumps(
            value.model_dump(mode="json"),
            ensure_ascii=False,
            indent=2,
        )

    def _build_jobs(
        self,
        payload: Payload,
        memory_context: MemoryContext,
    ) -> list[_GenerationJob]:
        payload_json = self._json(payload)
        jobs: list[_GenerationJob] = []

        # 각 카테고리의 첫 번째 항목은 항상 LLM-only 추천이다.
        for category in CATEGORIES:
            jobs.append(
                _GenerationJob(
                    category=category,
                    rag=False,
                    chain_input={"payload_json": payload_json},
                )
            )

        # 전체 메모리 입력 순서를 순회하면 카테고리 내 상대 순서도 보존된다.
        for memory in memory_context.retrieved_memories:
            jobs.append(
                _GenerationJob(
                    category=memory.category,
                    rag=True,
                    chain_input={
                        "payload_json": payload_json,
                        "conversation_context": (
                            memory_context.conversation_context
                        ),
                        "memory_json": self._json(memory),
                    },
                )
            )

        return jobs

    def _chain_for(self, job: _GenerationJob) -> Any:
        chains = self.rag_chains if job.rag else self.llm_only_chains
        return chains[job.category]

    @staticmethod
    def _build_output(
        payload: Payload,
        memory_context: MemoryContext,
        jobs: list[_GenerationJob],
        raw_results: list[Any],
    ) -> dict[str, Any]:
        recommendations: dict[Category, list[dict[str, Any]]] = {
            category: [] for category in CATEGORIES
        }

        for job, raw_result in zip(jobs, raw_results, strict=True):
            result = GeneratedRecommendation.model_validate(raw_result)
            recommendations[job.category].append(
                {
                    "text": result.text,
                    "rag": job.rag,
                    "metadata": {},
                }
            )

        categories_with_memory = {job.category for job in jobs if job.rag}
        for category in CATEGORIES:
            if category not in categories_with_memory:
                recommendations[category].append(
                    {
                        "text": NO_RETRIEVED_MEMORY_TEXT,
                        "rag": False,
                        "metadata": {},
                    }
                )

        return {
            "draft": payload.draft,
            "id": payload.id,
            "conversation_context": memory_context.conversation_context,
            "recommendations": recommendations,
        }

    def invoke(
        self,
        payload: Payload | Mapping[str, Any],
        memory_context: MemoryContext | Mapping[str, Any],
    ) -> dict[str, Any]:
        """LLM 호출을 순차적으로 수행한다."""

        validated_payload, validated_memory_context = self._validate_inputs(
            payload,
            memory_context,
        )
        jobs = self._build_jobs(validated_payload, validated_memory_context)
        raw_results = [
            self._chain_for(job).invoke(job.chain_input) for job in jobs
        ]
        return self._build_output(
            validated_payload,
            validated_memory_context,
            jobs,
            raw_results,
        )

    async def ainvoke(
        self,
        payload: Payload | Mapping[str, Any],
        memory_context: MemoryContext | Mapping[str, Any],
    ) -> dict[str, Any]:
        """LLM 호출을 병렬로 수행하고 입력 순서대로 재조립한다."""

        validated_payload, validated_memory_context = self._validate_inputs(
            payload,
            memory_context,
        )
        jobs = self._build_jobs(validated_payload, validated_memory_context)
        semaphore = (
            asyncio.Semaphore(self.max_concurrency)
            if self.max_concurrency is not None
            else None
        )

        async def run_job(job: _GenerationJob) -> Any:
            if semaphore is None:
                return await self._chain_for(job).ainvoke(job.chain_input)
            async with semaphore:
                return await self._chain_for(job).ainvoke(job.chain_input)

        raw_results = await asyncio.gather(*(run_job(job) for job in jobs))
        return self._build_output(
            validated_payload,
            validated_memory_context,
            jobs,
            raw_results,
        )


def create_openai_answer_generator(
    *,
    model: str = "solar-pro3",
    api_key: str | None = None,
    max_concurrency: int | None = None,
) -> AnswerGenerator:
    """OpenAI 모델을 사용하는 기본 AnswerGenerator를 만든다."""

    env_path = Path(__file__).resolve().with_name(".env")
    
    resolved_api_key = UPSTAGE_API_KEY  # OPENAI_API_KEY 
    if not resolved_api_key:
        raise ValueError("OPENAI_API_KEY가 필요합니다.")

    llm = init_chat_model(
        model=model,
        model_provider="upstage",
        api_key=resolved_api_key,
    )
    return AnswerGenerator(
        fact_llm_generator=llm,
        person_llm_generator=llm,
        context_llm_generator=llm,
        max_concurrency=max_concurrency,
    )


@lru_cache(maxsize=1)
def _get_default_answer_generator() -> AnswerGenerator:
    """기본 AnswerGenerator를 첫 호출 시 생성하고 이후 재사용한다."""

    return create_openai_answer_generator()


async def get_answer(
    payload: Payload | Mapping[str, Any],
    context: MemoryContext | Mapping[str, Any],
) -> dict[str, Any]:
    """기억관리 결과를 사용해 답변 추천 후보를 비동기로 생성한다."""

    answer_generator = _get_default_answer_generator()
    return await answer_generator.ainvoke(payload, context)



payload = {
  "draft": "생일에 그때 뭐 해?",
  "id": "yoosung0714",
  "k": 2,
  "metadata": {
    "session_id": "default-1to1",
    "index": 1,
    "conversation_date": "2026-07-13",
    "id": "2026-07-13-000003-d88c85c9"
  },
  "recent_messages": [
    {
      "message_id": "0106",
      "text": "내 생일은 4월 29일이야."
    }
  ]
}

context = {
  "retrieved_memories": [
    {
      "memory_id": "mem-001",
      "category": "fact_based",
      "content": "내 생일은 4월 29일이야.",
      "evidence_message_ids": ["msg-001"]
    },
    {
      "memory_id": "mem-002",
      "category": "fact_based",
      "content": "이번 주 토요일에는 부산에 갈 거야.",
      "evidence_message_ids": ["msg-002"]
    },
    {
      "memory_id": "mem-003",
      "category": "person_based",
      "content": "꽃 선물을 받으면 기분이 좋아.",
      "evidence_message_ids": ["msg-003"]
    },
    {
      "memory_id": "mem-004",
      "category": "person_based",
      "content": "요즘 풋살하는 재미에 푹 빠져 있어.",
      "evidence_message_ids": ["msg-004"]
    },
    {
      "memory_id": "mem-005",
      "category": "context_based",
      "content": "생일 당일에는 아직 별 계획이 없어.",
      "evidence_message_ids": ["msg-005"]
    },
    {
      "memory_id": "mem-006",
      "category": "context_based",
      "content": "아까 네가 한 말 때문에 조금 서운했어.",
      "evidence_message_ids": ["msg-006"]
    }
  ],
  "conversation_context": "0106 : \"안녕, 너 이지클래식에서 앙코르 콘서트한다는 거 들었어?\"\n0141 : \"응, 들었어! 이번에도 히사이시조 영화음악 콘서트를 열 거래.\"\n0106 : \"오 정말? 히사이시 조 콘서트인줄은 몰랐네. 넘나 좋은걸? 언제 개최되는 거야?\""
}

async def async_run_create_answer_test(payload = payload, context = context):
    answer_generator = create_openai_answer_generator()
    raw_recommands = await answer_generator.ainvoke(payload, context)
    return raw_recommands

def sync_run_create_answer_test(payload = payload, context = context):
    answer_generator = create_openai_answer_generator()
    raw_recommands = answer_generator.invoke(payload, context)
    return raw_recommands

import time


print("=====================================")
print("동기 테스트 시작")
start_time = time.perf_counter()
raw_recommands = sync_run_create_answer_test()
end_time = time.perf_counter()
print(f"실행 시간: {end_time - start_time:.3f}초")

print("=====================================")
print("비동기 테스트 시작")
start_time = time.perf_counter()
raw_recommands = asyncio.run(async_run_create_answer_test())
end_time = time.perf_counter()
print(f"실행 시간: {end_time - start_time:.3f}초")
