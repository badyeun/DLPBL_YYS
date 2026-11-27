from __future__ import annotations

import asyncio
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple
from typing import Literal
from dotenv import load_dotenv

from langchain.chat_models import init_chat_model
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser, CommaSeparatedListOutputParser
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
UPSTAGE_API_KEY = os.getenv("UPSTAGE_API_KEY")
COHERE_API = os.getenv("COHERE_API")


TEST_INPUT = {
    "draft": "나도 100% 동감. 쫌쫌따리긴 하지만 이번 라면 가격 인하가 그 계기가 되길 바라고 있음!",
    "id": "0142",
    "recent_messages": "0005: 그럼 삼양도 제일 인기 많은 삼양라면만 가격을 인하한거야?\n0142: 그건 아니야. 삼양은 삼양라면 5입 멀티 제품 가격을 4% 내렸고 짜자로니 4입 멀티 제품을 5%, 열무비빔면 4입 멀티 제품은 15%나 인하했지 ㄷㄷ.\n0005: 여기는 훨씬 많은 제품을 인하했네 ㄷㄷ. 팔도의 경우는 어때?\n0142: 팔도는 일품해물라면과 왕뚜껑 봉지면, 남자라면 등 11개의 제품의 가격을 5.1% 낮췄어. 하지만 아쉽게도 팔도의 대표작이라 할 수 있는 팔도비빔면과 왕뚜껑 컵라면은 여기에 포함되지 않았지.\n0005: 흠...조금 아쉽긴 하지만 어쨌든 가격 인하는 했으니까...오뚜기도 역시 가격 인하 대열에 동참했으려나?\n0142: 오뚜기도 15개 제품을 5% 인하했지만 제일 인기가 많은 진라면은 인하하지 않았는데, 오뚜기는 10년간 진라면의 가격이 동결이었다는 점, 인하하지 않아도 타사 제품보다 400원 가량 저렴하다는 점을 이유로 들었어.\n0005: 처음엔 좀 실망했는데 그 이야기를 들으니 나름 합리적인 것 같네 ㅇㅇ. 아무튼 빨리 물가가 안정되어서 힘든 일이 없었으면 좋겠어 ㅠㅠ.\n0142: 나도 100% 동감. 쫌쫌따리긴 하지만 이번 라면 가격 인하가 그 계기가 되길 바라고 있음!",
    "recommendations": {
      "fact_based": [
        {
          "text": "최근 라면 가격이 조금 내려갔다는 점을 언급해 보세요.",
          "rag": False,
          "metadata": {}
        },
        {
          "text": "정부가 라면 가격 인하 필요성을 언급한 뒤 농심·오뚜기·삼양·팔도가 7월 1일부터 일부 제품 가격을 낮췄어요.",
          "rag": True,
          "metadata": {}
        },
        {
          "text": "농심은 신라면 가격을 4.5% 인하했지만, 신라면만 내려서 아쉽다는 반응도 있었다고 했어요.",
          "rag": True,
          "metadata": {}
        }
      ],
      "person_based": [
        {
          "text": "상대가 물가 이야기에 공감하고 있으니 부담을 덜어주는 톤으로 답해 보세요.",
          "rag": False,
          "metadata": {}
        },
        {
          "text": "두 사람 모두 물가와 식품 가격 부담을 크게 느끼고 있고, 라면 가격 인하를 다행스럽게 받아들이고 있어요.",
          "rag": True,
          "metadata": {}
        },
        {
          "text": "상대는 정부 언급과 업체별 인하 배경까지 알고 라면 가격 인하 이야기를 이어가고 있어요.",
          "rag": True,
          "metadata": {}
        }
      ],
      "context_based": [
        {
          "text": "대화를 긍정적으로 마무리하는 답변을 추천해 보세요.",
          "rag": False,
          "metadata": {}
        },
        {
          "text": "마지막 말의 '그 계기'는 앞서 07월 13일에 나눈 물가 부담과 라면 가격 인하 논의를 다시 받는 표현이에요.",
          "rag": True,
          "metadata": {}
        },
        {
          "text": "라면 가격 인하가 작더라도 물가 안정의 시작이 되길 바라는 공감형 답변이 잘 맞아요.",
          "rag": True,
          "metadata": {}
        }
      ]
    }
  }


#========================================================================#
FACT_SYS_PROMT = """
당신은 UnderTone 답변 추천 검증기입니다. 후보를 현재 draft에 가장 도움 되는 순서로 평가하기 위해 각 후보에 0.0~1.0 점수를 부여하세요.
반드시 JSON만 출력하세요. markdown, 설명문, 코드블록은 금지입니다.

     채점 기준:
- 후보가 현재 draft에 바로 이어지는 추천 정보로 유용하면 높게 평가합니다.
- 구체적인 대화 기억, 날짜, 대상, 사건, 감정 흐름을 정확히 살리면 높게 평가합니다.
- 일반적인 조언만 있거나 대화 기억 복원이 약하면 낮게 평가합니다.
- rag=true 여부 자체가 정답은 아니지만, 후보 텍스트가 구체적 근거를 잘 담으면 높게 평가합니다.
- 없는 사실을 추가하거나 숫자/날짜/대상을 틀리면 낮게 평가합니다.
- fact_based에서는 확인 가능한 사실, 사건, 날짜, 수치, 대상의 정확성과 현재 draft 관련성을 가장 중시합니다.
"""
#========================================================================#

#========================================================================#
RELATIONSHIP_SYS_PROMT = """
당신은 UnderTone 답변 추천 검증기입니다. 후보를 현재 draft에 가장 도움 되는 순서로 평가하기 위해 각 후보에 0.0~1.0 점수를 부여하세요.
반드시 JSON만 출력하세요. markdown, 설명문, 코드블록은 금지입니다.

     채점 기준:
- 후보가 현재 draft에 바로 이어지는 추천 정보로 유용하면 높게 평가합니다.
- 구체적인 대화 기억, 날짜, 대상, 사건, 감정 흐름을 정확히 살리면 높게 평가합니다.
- 일반적인 조언만 있거나 대화 기억 복원이 약하면 낮게 평가합니다.
- rag=true 여부 자체가 정답은 아니지만, 후보 텍스트가 구체적 근거를 잘 담으면 높게 평가합니다.
- 없는 사실을 추가하거나 숫자/날짜/대상을 틀리면 낮게 평가합니다.
- person_based에서는 1:1 대화의 관계, 화자의 관심사/상태, 상대에게 맞춘 배려를 가장 중시합니다.
"""
#========================================================================#


#========================================================================#
CHATCONTEXT_SYS_PROMT =  """
당신은 UnderTone 답변 추천 검증기입니다. 후보를 현재 draft에 가장 도움 되는 순서로 평가하기 위해 각 후보에 0.0~1.0 점수를 부여하세요.
반드시 JSON만 출력하세요. markdown, 설명문, 코드블록은 금지입니다.

     채점 기준:
- 후보가 현재 draft에 바로 이어지는 추천 정보로 유용하면 높게 평가합니다.
- 구체적인 대화 기억, 날짜, 대상, 사건, 감정 흐름을 정확히 살리면 높게 평가합니다.
- 일반적인 조언만 있거나 대화 기억 복원이 약하면 낮게 평가합니다.
- rag=true 여부 자체가 정답은 아니지만, 후보 텍스트가 구체적 근거를 잘 담으면 높게 평가합니다.
- 없는 사실을 추가하거나 숫자/날짜/대상을 틀리면 낮게 평가합니다.
- context_based에서는 최근 대화 흐름, 생략된 지시어, 감정 분위기, 이어지는 말로서의 자연스러움을 가장 중시합니다.
"""

def build_verify_prompt(sys_promt : str):
    return ChatPromptTemplate.from_messages([
        ("system",sys_promt),
        ("user", "현재 사용자가 작성 중인 draft: {draft}\n작성자 id: {id}\n최근 대화:\n{recent_messages}\n후보 JSON:\n{recommendations}"),
    ])
#========================================================================#

CATEGORIES = ["fact_based", "context_based", "person_based"]



def preprocessed_input(raw_input):
    draft = raw_input.get("draft")
    id = raw_input.get("id")
    # AnswerGenerator의 출력 명세는 conversation_context를 사용한다.
    # 기존 recent_messages 입력도 계속 받아 하위 호환성을 유지한다.
    recent_messages = raw_input.get("conversation_context")
    if recent_messages is None:
        recent_messages = raw_input.get("recent_messages")
    recommendations = raw_input.get("recommendations")
    preprocessed_data = {}

    for category in CATEGORIES:
        preprocessed_data[category] = ""
        for i, fact_based_recommendation in enumerate(recommendations[category]):
            # print(i, fact_based_recommendation["text"])
            preprocessed_data[category] += str(i) + " : " + fact_based_recommendation["text"] + " \n"

    return {
        "fact_based": {
            "draft" : draft,
            "id" : id,
            "recent_messages" : recent_messages,
            "recommendations" : preprocessed_data["fact_based"]
        },
        "context_based": {
            "draft" : draft,
            "id" : id,
            "recent_messages" : recent_messages,
            "recommendations" : preprocessed_data["context_based"]
        },
        "person_based": {
            "draft" : draft,
            "id" : id,
            "recent_messages" : recent_messages,
            "recommendations" : preprocessed_data["person_based"]
        }
    }

class VerifyResult(BaseModel):
    score: list[float] = Field(description="각 추천 리스트에 대해서 0.0 부터 1.0 까지 범위의 평가 점수")


class AnswerVerifier:
    """
    # 해야할일
    해당 모듈은 K+1개의 recommendations에 대해서 conversation_context, draft를 기반으로 각 답변을 T개 뽑아낸다.
    "recommendations"은 리스트 형태로 Context가 부족할경우 K+1개를 채워오지 않을 수 있다. 그럼으로 K+1은 파라미터로 전달하지 않고, 리스트로 받은후 내부적으로 길이 검사후 진행한다.

    그럼으로 "recommendations"의 개수는 T개보다 작을수 있다.
    우리는 꼭 T개를 반환할 필요는 없다. 이 객체의 목표는 최대 T개의 답변 후보를 남기는것이지, 무조건 T개의 답변을 반환할필요는 없다.
    가장 좋은답변을 뽑는것 그 자체에 의의가 있다.
    하지만 반드시 1개이상은 반환해야한다.

    반환형식은 T를 고려하지 않고, list[str]형태로 내보낸다. 메인스크립트에서 따로 list를 받아서 길이를 토대로 이를 반환한다.
    그럼으로 카테고리별로 입력후보와 K+1개와 반환 T개가 다 상이할 수 있다.

    예를들어, fact_based는 4개, person_based는 4개, context_based는 2개가 입력으로 들어올 수 있다.
    T=2인상황에서 2개를 반환할때, 우리는 fact_based는=2, person_based는=2, context_based는=2개 반환할수도 있고, llm_judege의 판단에 따라서, fact_based는 2개, person_based는 1개, context_based는 1개 이런 개수 형태로  반환할수도 있다.


    # 해당 모듈 입력형식
    k = 2, 기준  k개의 RAG context기반 생성 결과 + 1개의 RAG없이 LLM full context기반 평가
    총 K+1개의 입력이 들어온다.

    ## 샘플 예시형태
    ```json
    {
    "draft" : "생일에 그때 뭐 해",
    "id" : "yoosung0714"
    "conversation_context" : " "예은":" 아 개배고프다 너 오늘뭐해", "승민" : "저 오늘 풋살하러 점심쯜 갈려구요", "유성": .... ",
    "recommendations": {
        "fact_based": [
        {
            "text": "상대방의 생일은 4월 29일이에요.",
            "rag" : False,
            "metadata" : {}
        },
        {
            "text": "기억에 따르면 생일은 4월 29일이에요.",
            "rag" : True,
            "metadata" : {}
        },
        {
            "text": "생일 날짜를 확인해 보세요.",
            "rag" : True,
            "metadata" : {}
            }
        ],
        "person_based": [
        {
            "text": "생일에 받고 싶은 선물이 있는지 물어보세요.",
            "rag" : False,
            "metadata" : {}
        },
        {
            "text": "평소 좋아하던 꽃을 함께 언급해 보세요.",
            "rag" : True,
            "metadata" : {}
            },
        {
            "text": "최근 관심사를 바탕으로 선물을 생각해 보세요.",
            "rag" : True,
            "metadata" : {}
            }
        ],
        "context_based": [
        {
            "text": "4월 29일에 시간이 되는지 물어보세요.",
            "rag" : False,
            "metadata" : {}
            },
        {
            "text": "생일 당일에 시간이 되는지 물어보세요.",
            "rag" : True,
            "metadata" : {}
            },
        {
            "text": "생일 당일 계획을 먼저 확인해 보세요.",
            "rag" : True,
            "metadata" : {}
        }
        ]
    }
    }
    ```


    # 출력형식
    `undertone.py`가 3번의 순위화된 `recommendations`에서 카테고리별 상위 `t`개를 자르고, 원본 `payload`의 `metadata`를 결합한다.


    ## 샘플 예시형태
    ```json
    {
    "recommendations": {
        "fact_based": [
        {"text": "상대방의 생일은 4월 29일이에요."},
        {"text": "기억에 따르면 생일은 4월 29일이에요."}
        ],
        "person_based": [
        {"text": "생일에 받고 싶은 선물이 있는지 물어보세요."},
        {"text": "평소 좋아하던 꽃을 함께 언급해 보세요."}
        ],
        "context_based": [
        {"text": "4월 29일에 시간이 되는지 물어보세요."},
        {"text": "생일 당일에 시간이 되는지 물어보세요."}
        ]
    },
    "metadata": {
        "index": 1,
        "conversation_date": "2026-07-13",
        "id": "2026-07-13-000003-d88c85c9"
    }
    }
    ```
    """

    def __init__(
        self,
        fact_llm_judge,
        context_llm_judge,
        relationship_llm_judge,
        fact_verify_promt = FACT_SYS_PROMT,
        context_verify_prompt = CHATCONTEXT_SYS_PROMT,
        relationship_verify_prompt = RELATIONSHIP_SYS_PROMT,
    ):
        self.fact_base_llm_judge = fact_llm_judge
        self.context_base_llm_judge = context_llm_judge
        self.person_base_llm_judge = relationship_llm_judge
        self.fact_verify_promt = build_verify_prompt(fact_verify_promt)
        self.context_verify_prompt  = build_verify_prompt(context_verify_prompt)
        self.relationship_verify_prompt = build_verify_prompt(relationship_verify_prompt)



    def invoke(self, state, t=2, threshold=0.3):
        start_time = time.perf_counter()
        input_data = preprocessed_input(state)

        fact_structured_judge = self.fact_base_llm_judge.with_structured_output(VerifyResult)
        context_structured_judge = self.context_base_llm_judge.with_structured_output(VerifyResult)
        person_structured_judge = self.person_base_llm_judge.with_structured_output(VerifyResult)

        fact_chain = self.fact_verify_promt | fact_structured_judge
        context_chain = self.context_verify_prompt | context_structured_judge
        relationship_chain = self.relationship_verify_prompt | person_structured_judge

        fact_result = fact_chain.invoke(input_data["fact_based"])
        context_result = context_chain.invoke(input_data["context_based"])
        person_result = relationship_chain.invoke(input_data["person_based"])

        results = {
            "fact_based": fact_result,
            "context_based": context_result,
            "person_based": person_result,
        }

        recommendations = {}

        for category, result in results.items():
            candidates = state["recommendations"][category]
            scores = result.score

            if not candidates:
                raise ValueError(f"{category}: 입력 후보가 최소 1개 필요합니다.")

            if len(candidates) != len(scores):
                raise ValueError(
                    f"{category}: 후보 {len(candidates)}개와 점수 {len(scores)}개의 개수가 다릅니다."
                )

            ranked = sorted(
                zip(candidates, scores),
                key=lambda item: item[1],
                reverse=True,
            )

            selected = [
                candidate
                for candidate, score in ranked
                if score >= threshold
            ][:t]

            if not selected:
                selected = [ranked[0][0]]

            recommendations[category] = [
                {"text": candidate["text"]}
                for candidate in selected
            ]

        elapsed_time = time.perf_counter() - start_time
        print(f"총 경과시간: {elapsed_time:.3f}초")

        return {
            "recommendations": recommendations,
            "metadata": state.get("metadata", {}),
        }

    async def ainvoke(self, state, t=2, threshold=0.3):
        start_time = time.perf_counter()
        input_data = preprocessed_input(state)

        fact_structured_judge = self.fact_base_llm_judge.with_structured_output(VerifyResult)
        context_structured_judge = self.context_base_llm_judge.with_structured_output(VerifyResult)
        person_structured_judge = self.person_base_llm_judge.with_structured_output(VerifyResult)

        fact_chain = self.fact_verify_promt | fact_structured_judge
        context_chain = self.context_verify_prompt | context_structured_judge
        relationship_chain = self.relationship_verify_prompt | person_structured_judge

        tasks = [
            fact_chain.ainvoke(input_data["fact_based"]),
            context_chain.ainvoke(input_data["context_based"]),
            relationship_chain.ainvoke(input_data["person_based"]),
        ]

        fact_result, context_result, person_result = await asyncio.gather(*tasks)

        results = {
            "fact_based": fact_result,
            "context_based": context_result,
            "person_based": person_result,
        }

        recommendations = {}

        for category, result in results.items():
            candidates = state["recommendations"][category]
            scores = result.score

            if not candidates:
                raise ValueError(f"{category}: 입력 후보가 최소 1개 필요합니다.")

            if len(candidates) != len(scores):
                raise ValueError(
                    f"{category}: 후보 {len(candidates)}개와 점수 {len(scores)}개의 개수가 다릅니다."
                )

            ranked = sorted(
                zip(candidates, scores),
                key=lambda item: item[1],
                reverse=True,
            )

            selected = [
                candidate
                for candidate, score in ranked
                if score >= threshold
            ][:t]

            if not selected:
                selected = [ranked[0][0]]

            recommendations[category] = [
                {"text": candidate["text"]}
                for candidate in selected
            ]

        elapsed_time = time.perf_counter() - start_time
        print(f"총 경과시간: {elapsed_time:.3f}초")

        return {
            "recommendations": recommendations,
            "metadata": state.get("metadata", {}),
        }

async def main():
    llm = init_chat_model(
                model="solar-pro3",
                model_provider="upstage",
                api_key=UPSTAGE_API_KEY
            )
    verifier = AnswerVerifier(
        fact_llm_judge=llm,
        context_llm_judge=llm,
        relationship_llm_judge=llm
    )
    print("CASE1 ==============")
    result1 = verifier.invoke(TEST_INPUT)
    print(result1)
    print()

    print("CASE2 ==============")
    result2 = await verifier.ainvoke(TEST_INPUT)
    print(result2)
    print()

if __name__ == "__main__":
    asyncio.run(main())

    # async def ainvoke(
    #     self,
    #     state: Dict[str, Any],
    #     t: int = 2,
    #     threshold: float = 0.3,
    #     fill_policy: str = "fill",
    #     strategy: str = "llm_judge",
    # ) -> Dict[str, Any]:



async def verify_answer(answers, *, t=2):
    """Evaluate generated candidates using the configured judge model."""
    provider = os.getenv("ANSWER_VERIFIER_PROVIDER", "upstage")
    model = os.getenv("ANSWER_VERIFIER_MODEL", "solar-pro3" if provider == "upstage" else "gpt-5-nano")
    key_name = "UPSTAGE_API_KEY" if provider == "upstage" else "OPENAI_API_KEY"
    api_key = os.getenv(key_name)
    if not api_key:
        raise ValueError(f"{key_name}가 필요합니다.")
    llm = init_chat_model(model=model, model_provider=provider, api_key=api_key)
    verifier = AnswerVerifier(llm, llm, llm)
    return await verifier.ainvoke(answers, t=t)
