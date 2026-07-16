# 경제_및_사회 전처리 보고서

## 원본 메타데이터
- 원본 파일: `selected_samples_raw/경제_및_사회/경제_및_사회.json`
- raw id: `002569`
- topic: 경제 및 사회
- keyword: 라면 가격 일부 인하
- session_id: `default-1to1`
- speaker mapping:
  - speakerA -> `0005` (남자, 20대)
  - speakerB -> `0142` (여자, 20대)

## 생성 결과
- 전체 발화 수: 16
- `2026_07_13.jsonl`: 8 messages
- `2026_07_14.jsonl`: 8 messages

## 변환 규칙
- 원본 발화 순서를 유지했다.
- 전체 발화를 절반으로 나누어 앞 절반은 `2026-07-13`, 뒤 절반은 `2026-07-14`로 저장했다.
- 각 날짜 파일 안에서 `index`는 1부터 다시 시작한다.
- `id`는 원본 speaker별 ID를 사용하고, `content.image`는 이미지가 없으므로 `null`로 채웠다.
- `created_at`은 날짜별 15:00부터 3분 간격의 KST ISO-8601 값으로 생성했다.
