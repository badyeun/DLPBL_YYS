# 스포츠_및_e스포츠 전처리 보고서

## 원본 메타데이터
- 원본 파일: `selected_samples_raw/스포츠_및_e스포츠/스포츠_및_e스포츠.json`
- raw id: `038372`
- topic: 스포츠 및 e스포츠
- keyword: 이강인 아시안게임 '황선홍호' 합류 확정
- session_id: `default-1to1`
- speaker mapping:
  - speakerA -> `0062` (여자, 30대)
  - speakerB -> `0119` (남자, 30대)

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
