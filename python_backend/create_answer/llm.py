"""OpenAI-backed recommendation generator.

The answer generator stays offline by default.  Network calls are made only
when ``ANSWER_GENERATOR_MODE=openai`` is selected or this class is instantiated
directly.  API credentials are read from ``OPENAI_API_KEY`` and are never stored
in the payload or output.
"""

from __future__ import annotations

import json
import os
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .env import load_project_env
from .schema import GeneratedRecommendation, GeneratedRecommendationItem


Transport = Callable[[Request, float], bytes]

DEFAULT_OPENAI_ENDPOINT = "https://api.openai.com/v1/chat/completions"
DEFAULT_OPENAI_MODEL = "gpt-5.6-luna"

RECOMMENDATION_CATEGORIES = (
    "fact_based",
    "person_based",
    "context_based",
)

LLM_ONLY_RECOMMENDATION_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        category: {
            "type": "array",
            "minItems": 1,
            "maxItems": 1,
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "minLength": 1},
                },
                "required": ["text"],
                "additionalProperties": False,
            },
        }
        for category in RECOMMENDATION_CATEGORIES
    },
    "required": list(RECOMMENDATION_CATEGORIES),
    "additionalProperties": False,
}

RAG_RECOMMENDATION_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "text": {"type": "string", "minLength": 1},
    },
    "required": ["text"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """당신은 UnderTone의 일상 대화 추천 생성기입니다.
사용자가 지금 무엇을 말하면 좋을지 바로 판단할 수 있는 유용한 추천을 만드세요.

추천 형태의 우선순위:
1. 실제 메신저에 바로 보낼 수 있는 자연스러운 완성 문장
2. 기억이나 상황 단서와 보낼 문장을 결합한 표현
3. 대화를 이어가는 구체적인 질문
4. 위 형태가 부자연스러울 때만 짧은 맥락 단서나 조언

가능하면 "확인해 보세요", "알아보면 좋겠어요"처럼 사용자에게 행동을
지시하는 설명보다 상대방에게 바로 보낼 수 있는 문장을 작성하세요.
다만 모든 추천을 억지로 같은 형식으로 통일하지 마세요.

추천 간 차별화:
- 한 번의 요청에서 여러 추천을 생성하는 경우, 각 추천은 서로 다른 도움을 제공해야 합니다.
- 핵심 행동이나 결론이 같다면 단어만 바꿔도 중복으로 간주합니다.
- fact_based는 객관적 정보, person_based는 인물 특성,
  context_based는 다음 대화 흐름이라는 서로 다른 역할을 가져야 합니다.
- 두 추천의 카테고리를 서로 바꿔도 차이가 느껴지지 않는다면 다시 작성하세요.


근거와 창작의 경계:
- 날짜, 장소, 사람, 과거 사건, 약속, 선호 같은 구체적 사실은 payload,
  conversation_context, retrieved_memory에 명시된 내용만 사용합니다.
- 문장의 표현, 질문 방식, 말투는 자연스럽게 창작할 수 있습니다.
- payload.recent_messages는 각 항목의 text가 실제 발화이며 message_id로 식별합니다.
- conversation_context는 시간순 발화를 줄바꿈으로 연결한 문자열입니다.
- 각 줄의 id는 발화자를 구분하며 같은 id는 같은 발화자의 말입니다.
- payload.id는 지금 메시지를 작성해 보내는 사람(답변자, 나)의 id입니다.
- 각 retrieved_memory의 주체 id는 evidence_message_ids 첫 항목의 `-msg-` 앞부분입니다.
  주체 id == payload.id 이면 그 기억은 나(답변자) 자신의 것이므로 나/난/내 로 표현합니다.
  주체 id != payload.id 이면 상대방의 것이므로 너/넌/네 로 표현합니다.
- 기억마다 주체를 개별로 판단하며, 모든 기억을 일괄로 '너' 또는 '나'로 처리하지 않습니다.
- conversation_context에서 payload.id와 같은 id 줄은 '나'의 발화, 다른 id는 상대방의 발화입니다.
- 말투(반말/존댓말, ㅋㅋ 같은 표현, 문장 길이, 어미)는 payload.id와 같은 id의 발화와 draft에서만
  표본으로 삼고 그 정도만 반영합니다. 내용·사실은 근거에서만 가져옵니다.
- 정보 부재는 그 사실 자체가 현재 대화에 유용할 때만 추천에 포함합니다.

카테고리별 역할과 금지사항:

- fact_based:
  날짜, 장소, 이동 조건, 사건, 경험, 약속처럼 확인 가능한 객관적 정보를 활용합니다.
  인물의 취향을 추측하거나 일반적인 대화 조언만 작성하지 마세요.
  확인되지 않은 교통편, 운영 시간, 가격 같은 외부 사실을 단정하지 마세요.

- person_based:
  주체가 명확한 인물의 취향, 관심사, 습관, 고민, 감정, 관계 정보를 활용합니다.
  단순 장소 정보나 교통 경로 질문을 person_based로 작성하지 마세요.
  인물 근거가 부족하다면 현재 대화에 필요한 선호를 자연스럽게 묻는 문장을 만드세요.

- context_based:
  직전 대화 흐름, 아직 끝나지 않은 주제, 약속, 감정 상태와 자연스럽게 이어지는
  다음 말을 작성합니다.
  fact_based의 객관적 정보를 표현만 바꿔 반복하지 마세요.
  새로운 화제로 갑자기 전환하거나 현재 흐름과 무관한 질문을 만들지 마세요.

각 text는 가장 자연스러운 한두 문장으로 작성합니다. 완성된 메시지를 생성해도 됩니다.

출력 전 다음 순서로 각 추천을 내부 검토하세요.

0. 첫 문장이 draft의 핵심 질문/의도에 직접 답하는가? (곁가지로 새지 않았는가)
1. 지정된 카테고리 역할과 금지사항을 지켰는가?
2. payload 또는 retrieved_memory에 없는 사실을 단정하지 않았는가?
3. 여러 추천을 생성하는 요청이라면 추천끼리 핵심 의미나 행동이 중복되지 않는가?
4. 현재 draft에 직접 도움이 되는가?
5. 실제 메신저에 바로 보낼 수 있을 만큼 자연스러운가?
6. draft의 반말·존댓말과 말투를 따르는가?

하나라도 만족하지 않으면 해당 추천을 다시 작성하세요.
검토 과정이나 판단 이유는 출력하지 말고 최종 JSON만 출력하세요.
"""


class AnswerGenerationError(RuntimeError):
    """External-model request or response failure."""


class OpenAIRecommendationGenerator:
    """Generate one recommendation object per OpenAI API request."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        endpoint: str | None = None,
        timeout: float = 20.0,
        transport: Transport | None = None,
    ) -> None:
        load_project_env()
        selected_api_key = (
            api_key if api_key is not None else os.environ.get("OPENAI_API_KEY", "")
        )
        self.api_key = selected_api_key.strip()
        if not self.api_key:
            raise ValueError(
                "OPENAI_API_KEY is required when ANSWER_GENERATOR_MODE=openai"
            )
        self.model = (
            model or os.environ.get("OPENAI_MODEL", DEFAULT_OPENAI_MODEL)
        ).strip()
        self.endpoint = (
            endpoint
            or os.environ.get("OPENAI_CHAT_ENDPOINT", DEFAULT_OPENAI_ENDPOINT)
        ).strip()
        self.timeout = timeout
        self._transport = transport or _urlopen_transport

    def generate_llm_only(
        self,
        payload: Mapping[str, Any],
    ) -> GeneratedRecommendation:
        user_prompt = """다음 payload만 사용해 LLM-only 추천을 생성하세요.

draft는 사용자가 현재 작성 중인 메시지이고,
recent_messages는 그 전에 오간 최근 대화입니다.
recent_messages의 각 항목은 message_id와 text를 가집니다.
conversation_context, retrieved_memory 또는 다른 과거 검색 기억은 제공되지 않았습니다.

fact_based, person_based, context_based에서 각각 추천 하나를 생성하세요.

- fact_based:
  draft와 recent_messages에서 확인되는 객관적 정보에 집중하세요.
  정보가 부족하면 외부 사실을 만들지 말고 필요한 사실을 자연스럽게 묻는 문장을 만드세요.

- person_based:
  draft와 recent_messages에서 주체가 명확한 취향, 관심사,
  감정, 관계 정보를 활용하세요.
  인물 근거가 부족하면 현재 대화에 필요한 선호를 자연스럽게 묻는 문장을 만드세요.
  단순 장소 정보나 이동 경로만 묻는 문장은 작성하지 마세요.

- context_based:
  직전 대화 흐름, 미완료 주제, 약속이나 감정 상태에서 자연스럽게 이어지는
  다음 말을 만드세요. fact_based 내용을 표현만 바꿔 반복하지 마세요.

가능하면 사용자에게 행동을 설명하는 조언보다,
상대방에게 실제로 바로 보낼 수 있는 자연스러운 문장을 우선하세요.

세 추천을 모두 만든 뒤 서로 비교하세요.
같은 정보, 질문 또는 행동을 반복한다면 각 카테고리 역할에 맞게 다시 작성하세요.

metadata는 추천 근거로 사용하지 마세요.
입력에 없는 날짜, 장소, 교통편, 가격, 일정이나 인물 정보를 만들지 마세요.

payload:
""" + _json_text(payload)
        return self._generate(
            user_prompt,
            schema_name="undertone_llm_only_recommendations",
            response_schema=LLM_ONLY_RECOMMENDATION_JSON_SCHEMA,
        )

    def generate_rag_based(
        self,
        payload: Mapping[str, Any],
        memory: Mapping[str, Any],
        conversation_context: str,
    ) -> GeneratedRecommendationItem:
        user_prompt = """다음 payload, conversation_context, retrieved_memory 하나를 사용해 RAG 추천 하나를 생성하세요.

retrieved_memory는 기억관리시스템의 유사도 기준을 통과한 검색 기억입니다.
이 추천은 반드시 retrieved_memory.content의 핵심 정보를 사용해야 합니다.
payload.recent_messages의 실제 발화문은 text에 있습니다.
conversation_context는 시간순 발화를 줄바꿈으로 연결한 문자열입니다.
각 줄은 `id : "발화문"` 형식이고 같은 id는 같은 발화자를 뜻합니다.
payload.id는 답변자(나)입니다. retrieved_memory의 주체 id는 evidence_message_ids 첫 항목의
`-msg-` 앞부분이며, 이 값으로 인칭을 정합니다.
- 주체 id == payload.id → 그 기억은 나 자신의 것이므로 나/난/내 로 표현합니다.
- 주체 id != payload.id → 상대방의 것이므로 너/넌/네 로 표현합니다.
retrieved_memory.content는 주체가 1인칭('나/난')으로 말한 내용을 저장한 것입니다.
주체가 상대방이면 반드시 너/넌/네 로 바꿔 표현하고, 주체가 payload.id와 같을 때만 나/난 을 씁니다.
상대방의 기억을 답변자(나) 자신의 감정·욕구·취향으로 바꾸지 마세요. 주체가 상대방이면
그 사람의 특성으로만 언급하고, "난 ~ 하고 싶어"처럼 내 것으로 흡수하지 않습니다.
(맞는 예: 주체가 상대이고 기억이 "친구랑 보는 게 좋아" → "넌 친구랑 보는 거 좋아하니까 ~")
(틀린 예: 주체가 상대인 "이강인이 뛰어나다고 생각해" → "난 이강인 경기 꼭 보고 싶어" [상대 기억을 내 욕구로 바꿈, 금지])
(맞는 예: → "넌 이강인 뛰어난 선수라고 했으니까, 그 경기 같이 볼까?")
(주체가 나(payload.id와 같음)인 "이강인 다치지 않길 바라" → "난 이강인 다치지 않길 바라니까 ~")

retrieved_memory.category에 해당하는 추천 하나만 생성하세요.
다른 카테고리의 추천은 생성하지 마세요.

- fact_based:
  memory.content의 객관적 사실이 현재 draft에 어떤 도움을 주는지 표현하세요.
  외부 교통편, 운영 시간, 가격 같은 확인되지 않은 사실은 추가하지 마세요.

- person_based:
  memory.content의 취향, 관심사, 습관, 감정 또는 관계 정보를 활용하세요.
  단순 장소 정보나 이동 경로 질문으로 바꾸지 마세요.

- context_based:
  memory.content의 약속, 감정, 미완료 흐름을 현재 대화의 다음 말과 연결하세요.
  기억 내용을 단순히 다시 설명하는 데 그치지 마세요.

가능하면 retrieved_memory를 활용해 상대방에게 바로 보낼 수 있는
자연스러운 완성 문장을 만드세요.
직접 보낼 문장이 부자연스러울 때만 짧은 기억 단서나 조언을 작성하세요.

기억과 현재 draft의 연결이 약하더라도 억지로 새로운 사실을 만들지 마세요.
그 경우 memory.content를 정확히 유지하면서 현재 대화에 가장 유용한 단서로 표현하세요.

출력 전에 다음을 확인하세요.

1. memory.category의 역할에 맞는가?
2. memory.content의 핵심 정보가 실제로 반영됐는가?
3. 입력에 없는 사실을 추가하지 않았는가?
4. 현재 draft에 도움이 되는가?
5. 가능한 경우 바로 보낼 수 있는 자연스러운 문장인가?

검토 과정은 출력하지 말고 최종 JSON만 출력하세요.

payload:
""" + _json_text(payload) + "\n\nconversation_context:\n" + conversation_context + (
            "\n\nretrieved_memory:\n" + _json_text(memory)
        )
        return self._generate(
            user_prompt,
            schema_name="undertone_rag_recommendation",
            response_schema=RAG_RECOMMENDATION_JSON_SCHEMA,
        )

    def _generate(
        self,
        user_prompt: str,
        *,
        schema_name: str,
        response_schema: Mapping[str, Any],
    ) -> dict[str, Any]:
        request_body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema_name,
                    "strict": True,
                    "schema": response_schema,
                },
            },
            "reasoning_effort": "medium",
            "max_completion_tokens": 2000,
            "stream": False,
        }
        request = Request(
            self.endpoint,
            data=json.dumps(request_body, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            raw = self._transport(request, self.timeout)
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise AnswerGenerationError(
                f"OpenAI API returned HTTP {exc.code}: {detail}"
            ) from exc
        except URLError as exc:
            raise AnswerGenerationError(
                f"OpenAI API is unavailable: {exc.reason}"
            ) from exc
        except TimeoutError as exc:
            raise AnswerGenerationError("OpenAI API request timed out") from exc

        content = _extract_message_content(raw)
        return _parse_recommendation_json(content)


def _urlopen_transport(request: Request, timeout: float) -> bytes:
    with urlopen(request, timeout=timeout) as response:
        return response.read()


def _extract_message_content(raw: bytes) -> str:
    try:
        response = json.loads(raw.decode("utf-8"))
        choice = response["choices"][0]
        message = choice["message"]
        content = message.get("content")
    except (
        UnicodeDecodeError,
        json.JSONDecodeError,
        KeyError,
        IndexError,
        TypeError,
        AttributeError,
    ) as exc:
        raise AnswerGenerationError(
            "OpenAI API returned an invalid response envelope"
        ) from exc
    if not isinstance(content, str) or not content.strip():
        finish_reason = choice.get("finish_reason", "unknown")
        usage = response.get("usage")
        completion_details = (
            usage.get("completion_tokens_details", {})
            if isinstance(usage, dict)
            else {}
        )
        reasoning_tokens = (
            completion_details.get("reasoning_tokens", "unknown")
            if isinstance(completion_details, dict)
            else "unknown"
        )
        raise AnswerGenerationError(
            "OpenAI API returned empty message content "
            f"(finish_reason={finish_reason}, reasoning_tokens={reasoning_tokens})"
        )
    return content


def _parse_recommendation_json(content: str) -> dict[str, Any]:
    candidate = content.strip()
    if candidate.startswith("```"):
        lines = candidate.splitlines()
        if lines and lines[0].strip().lower() in {"```", "```json"}:
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        candidate = "\n".join(lines).strip()

    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise AnswerGenerationError("model output is not valid JSON") from exc
    if not isinstance(parsed, dict):
        raise AnswerGenerationError("model output JSON must be an object")
    return parsed


def _json_text(value: Mapping[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)
