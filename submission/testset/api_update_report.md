# testset API 업데이트 전처리 보고서

## 기준 문서
- `verifier_implementaion/answer_verifier_report.md`: `AnswerVerifier`는 전달받은 후보와 근거 안에서만 추천 후보를 재순위화하며, 최소 `recommendations.fact_based`, `recommendations.person_based`, `recommendations.context_based`를 반환해야 한다.
- `verifier_implementaion/INPUT.md`: 입력은 `draft`, 발화자 `id`, 대화 문맥 문자열, 카테고리별 추천 후보 배열을 포함한다.
- `verifier_implementaion/OUTPUT.md`: 출력은 카테고리별 상위 추천의 `text` 중심 구조이며, 추천 후보의 `metadata`는 내부 해석 없이 전달되어야 한다.

## BEFORE
- `경제_및_사회_input_state_sample.json`만 새 API에 가까운 `draft/id/recent_messages/recommendations` 형식을 갖고 있었다.
- 나머지 5개 카테고리의 `_input_state_sample.json`은 `recommendations`만 있어 verifier 입력으로 단독 사용하기 어려웠다.
- 6개 `{category}.json`의 `payload`는 `draft/k/metadata/recent_messages`였고, `recent_messages`가 직전 발화 1개짜리 객체 배열이었다.
- 카테고리별 `*_report.md`도 예전 payload 기준으로 `recent_messages: 1개`만 설명했다.

## AFTER
- 6개 `_input_state_sample.json`을 모두 새 API 입력 상태로 통일했다: `draft`, `id`, `recent_messages`, `recommendations`.
- 6개 `{category}.json`의 `payload`도 동일한 4개 필드로 맞춰, 정답 데이터와 실제 verifier 입력 샘플이 같은 입력 계약을 공유하게 했다.
- `recent_messages`는 `data/{category}/2026_07_14.jsonl`에서 질의 발화 index까지 복원한 `id: text` 줄 단위 문자열이며, 마지막 줄은 `draft`와 동일하다.
- `recommendations`는 카테고리별로 non-RAG 후보 1개와 RAG 후보 2개를 유지했고, 각 후보의 `metadata` 객체는 해석하지 않고 보존했다.
- 6개 `*_report.md`를 새 API 입력 상태와 전체 current-day 문맥 기준으로 갱신했다.

## 카테고리별 처리 결과
| 카테고리 | case_type | id | recent_messages 줄 수 | 추천 후보 수(fact/person/context) | GT 수(fact/person/context) |
| --- | --- | --- | ---: | --- | --- |
| 경제_및_사회 | `rag_required_07_13` | `0142` | 8 | 3/3/3 | 3/2/1 |
| 문화_생활_및_여가 | `rag_required_07_13` | `0141` | 10 | 3/3/3 | 3/2/1 |
| 미용과_패션 | `same_day_07_14` | `0107` | 8 | 3/3/3 | 3/2/1 |
| 스포츠_및_e스포츠 | `rag_required_07_13` | `0119` | 8 | 3/3/3 | 3/2/1 |
| 여행_관광_및_명소 | `same_day_07_14` | `0119` | 8 | 3/3/3 | 3/2/1 |
| 정치 | `same_day_07_14` | `0113` | 8 | 3/3/3 | 3/2/1 |

## 필드 변환 요약
| 카테고리 | BEFORE `_input_state_sample` 필드 | BEFORE `{category}.json payload` 필드 | AFTER 입력 필드 |
| --- | --- | --- | --- |
| 경제_및_사회 | `draft, id, recent_messages, recommendations` | `draft, k, metadata, recent_messages` | `draft, id, recent_messages, recommendations` |
| 문화_생활_및_여가 | `recommendations` | `draft, k, metadata, recent_messages` | `draft, id, recent_messages, recommendations` |
| 미용과_패션 | `recommendations` | `draft, k, metadata, recent_messages` | `draft, id, recent_messages, recommendations` |
| 스포츠_및_e스포츠 | `recommendations` | `draft, k, metadata, recent_messages` | `draft, id, recent_messages, recommendations` |
| 여행_관광_및_명소 | `recommendations` | `draft, k, metadata, recent_messages` | `draft, id, recent_messages, recommendations` |
| 정치 | `recommendations` | `draft, k, metadata, recent_messages` | `draft, id, recent_messages, recommendations` |

## 검증 체크리스트
- 모든 JSON 파일은 `python -m json.tool`로 파싱 가능해야 한다.
- 각 `_input_state_sample.json`과 대응 `{category}.json.payload`는 완전히 동일해야 한다.
- 각 `recent_messages` 마지막 줄의 발화자는 `id`와 같고, 텍스트는 `draft`와 같아야 한다.
- `ground_truth`와 `ground_truth_labels`는 기존 평가 기준을 유지한다.
