# UnderTone Web DOM/CSS 구조 보고서

이 문서는 웹 UI 오류 추적을 쉽게 하기 위한 DOM, CSS 책임, 이벤트 흐름 설명입니다.

## 1. 전체 DOM 트리

```text
body
└─ main.app-shell
   ├─ section.info-panel
   │  ├─ p.eyebrow
   │  ├─ h1
   │  ├─ p
   │  ├─ div.controls-card
   │  │  ├─ input#debounceMs
   │  │  ├─ input#recommendK
   │  │  └─ select#senderSelect
   │  └─ div.status-list
   └─ section.phone-shell
      └─ div.phone
         ├─ header.chat-header
         │  ├─ div.chat-title
         │  ├─ div#serverStatus.chat-subtitle
         │  └─ button#refreshBtn.ghost-button
         ├─ div#recommendPanel.recommend-panel
         │  ├─ div.panel-head
         │  │  ├─ strong#recommendTitle
         │  │  └─ span#recommendMeta
         │  └─ div.recommend-grid
         │     ├─ section
         │     │  ├─ h3 "사실 기반"
         │     │  └─ div#factList.recommend-list
         │     ├─ section
         │     │  ├─ h3 "인물/관계"
         │     │  └─ div#personList.recommend-list
         │     └─ section
         │        ├─ h3 "최근 맥락"
         │        └─ div#contextList.recommend-list
         ├─ div#chatScroller.chat-scroller
         │  ├─ div#olderLoader.older-loader
         │  └─ div#messageList.message-list
         └─ form#messageForm.composer
            ├─ label.image-picker
            │  └─ input#imageInput[type=file]
            ├─ div.input-wrap
            │  ├─ textarea#draftInput
            │  └─ div#imagePreview.image-preview
            └─ button[type=submit]
```

## 2. 추천 패널 DOM과 스크롤 책임

추천 패널은 다음 3단 구조입니다.

```text
#recommendPanel.recommend-panel       고정 높이 262px, absolute overlay
└─ .recommend-grid                    패널 헤더 제외 영역 height: calc(100% - 48px)
   └─ section                         각 추천 카테고리 열, flex column
      ├─ h3                           열 제목, flex: 0 0 auto
      └─ .recommend-list              실제 독립 스크롤 영역, flex: 1 1 auto; overflow-y: auto
```

### 이번 수정 포인트

스크롤이 안 되던 원인은 grid/flex 자식의 기본 `min-height: auto` 때문에 `.recommend-list`가 남은 높이 안에 갇히지 않고 콘텐츠 높이만큼 커지려 했기 때문입니다. 부모 패널은 `overflow: hidden`이라 아래 데이터가 잘리지만, 리스트 자체에는 스크롤 컨테이너가 생기지 않았습니다.

수정된 핵심 CSS:

```css
.recommend-grid {
  height: calc(100% - 48px);
  min-height: 0;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.recommend-grid section {
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.recommend-grid h3 {
  flex: 0 0 auto;
}

.recommend-list {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  align-content: start;
}
```

이제 `#factList`, `#personList`, `#contextList`가 각각 독립적인 세로 스크롤 컨테이너입니다. `k=4` 이상으로 추천 문구가 많아져도 각 열 내부에서 따로 스크롤됩니다.

## 3. 주요 CSS 클래스별 책임

| 선택자 | 책임 |
| --- | --- |
| `.app-shell` | 소개 패널과 휴대폰 UI를 2열 레이아웃으로 배치. |
| `.info-panel` | 프로젝트 설명, 실행 상태, 파라미터 컨트롤 영역. |
| `.controls-card` | 디바운스 시간, 추천 k, 발신자 선택 UI. |
| `.phone-shell` | 검은 휴대폰 외곽 프레임. |
| `.phone` | 실제 앱 화면 기준 컨테이너. `position: relative`라 내부 absolute 요소의 기준. |
| `.chat-header` | 채팅방 제목과 서버 상태 표시. |
| `.chat-scroller` | 메시지 목록 스크롤 영역. 상단 근처 도달 시 이전 대화 페이지 요청. |
| `.message-list` | 메시지 DOM row들을 담는 컨테이너. |
| `.message-row.mine` | 내 메시지 오른쪽 정렬. |
| `.message-row.theirs` | 상대 메시지 왼쪽 정렬. |
| `.bubble` | 메시지 말풍선. 텍스트와 이미지 포함. |
| `.recommend-panel` | 입력창 위 추천 오버레이. 고정 높이, 내부 초과분 숨김. |
| `.panel-head` | 추천 패널 제목과 k/meta 표시. |
| `.recommend-grid` | 추천 3열 배치. 헤더 제외 영역 전체 높이 차지. |
| `.recommend-grid section` | 추천 카테고리 한 열. flex column으로 제목/리스트 분리. |
| `.recommend-list` | 실제 독립 스크롤 리스트. `#factList`, `#personList`, `#contextList`에 적용. |
| `.recommend-item` | 개별 추천 문구 카드. 클릭하면 입력창에 문구 추가. |
| `.composer` | 하단 입력창, 이미지 버튼, 전송 버튼. |
| `.image-preview` | 선택된 이미지 파일명 표시. |

## 4. JavaScript 이벤트와 DOM 연결

| 이벤트/함수 | 관련 DOM | 동작 |
| --- | --- | --- |
| `loadMessages()` | `#messageList`, `#chatScroller` | 최신 메시지 페이지 로드 후 하단으로 스크롤. |
| `loadMessages({ older: true })` | `#olderLoader`, `#messageList` | 이전 메시지를 prepend하고 스크롤 위치 보정. |
| `#chatScroller scroll` | `#chatScroller` | `scrollTop < 80`이면 이전 페이지 요청. |
| `#draftInput input` | `#draftInput`, `#recommendPanel` | textarea 높이 자동 조절, 추천 디바운스 예약. |
| `scheduleRecommendations()` | `#recommendTitle`, `#recommendMeta`, 3개 `.recommend-list` | 입력 대기 상태 표시 후 설정된 ms 뒤 추천 호출. |
| `fetchRecommendations()` | `#factList`, `#personList`, `#contextList` | `/api/recommendations` 호출 결과를 3열에 렌더링. |
| `.recommend-item click` | `#draftInput` | 클릭한 추천 문구를 입력창에 추가. |
| `#messageForm submit` | `#draftInput`, `#imageInput`, `#messageList` | 메시지 저장 API 호출 후 새 말풍선 추가. |
| `#imageInput change` | `#imagePreview` | 이미지를 base64 data URL로 읽고 전송 대기 상태 표시. |
| `#refreshBtn click` | `#messageList` | 메시지 목록 새로고침. |

## 5. 추천 패널 오류 추적 체크리스트

추천 데이터가 있는데 화면/스크롤이 이상하면 아래를 확인합니다.

1. API 응답에 카테고리별 배열이 있는지 확인
   - `recommendations.fact_based`
   - `recommendations.person_based`
   - `recommendations.context_based`
2. DOM에 카드가 들어갔는지 확인
   - `document.querySelectorAll('#factList .recommend-item').length`
3. 실제 스크롤 컨테이너 높이와 콘텐츠 높이 확인
   - `document.querySelector('#factList').clientHeight`
   - `document.querySelector('#factList').scrollHeight`
   - `scrollHeight > clientHeight`이면 스크롤 가능해야 정상
4. CSS 필수값 확인
   - `.recommend-grid { min-height: 0 }`
   - `.recommend-grid section { min-height: 0 }`
   - `.recommend-list { flex: 1 1 auto; min-height: 0; overflow-y: auto }`
5. 부모 패널 높이 확인
   - `.recommend-panel`은 현재 `height: 262px`
   - 너무 작거나 크면 이 값을 조정

## 6. 추천 패널 관련 API 응답과 DOM 매핑

Python 백엔드 응답:

```json
{
  "recommendations": {
    "fact_based": [],
    "person_based": [],
    "context_based": []
  }
}
```

DOM 매핑:

| API 필드 | DOM 컨테이너 | 표시 열 |
| --- | --- | --- |
| `recommendations.fact_based` | `#factList.recommend-list` | 사실 기반 |
| `recommendations.person_based` | `#personList.recommend-list` | 인물/관계 |
| `recommendations.context_based` | `#contextList.recommend-list` | 최근 맥락 |

각 배열 원소의 `text`가 `.recommend-item` 텍스트로 표시됩니다.
