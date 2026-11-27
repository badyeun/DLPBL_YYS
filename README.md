# UnderTone / 사이기억

1:1 대화의 현재 입력과 과거 기억을 바탕으로 사실·인물/관계·대화 맥락별 답변을 추천하는 프로젝트입니다.

## 어디서 시작하나요?

| 목적 | 위치 |
| --- | --- |
| 제출 압축본의 답변 생성·검증 코드 | [submission/](submission/README.md) |
| 최종 발표 슬라이드·결과보고서·시연 영상 | [docs/final/](docs/final/README.md) |
| 기존 통합 백엔드·기억관리·답변 생성 | `python_backend/` |
| 웹 UI 및 로컬 웹 서버 | `front_end/` |
| 기존 통합 코드 테스트 | `tests/` |
| 기획서와 UI 초안 | `docs/planning/` |
| API·데이터 형식·아키텍처 문서 | `docs/architecture/` |
| 이전 구현 보고서·요구사항·원래 README | `docs/history/` |
| 정리 기준과 원본 추적 | [docs/REPOSITORY.md](docs/REPOSITORY.md) |

**제출 압축본과 기존 통합 코드는 서로 다른 버전입니다.** 압축본에는 기억관리 모듈과 통합 백엔드 서버가 없으므로 완전한 최종 실행본이라고 단정하지 않습니다. 기존 통합 코드를 덮어쓰지 않고 두 버전의 용도를 구분했습니다. 웹 UI 5개 파일은 압축본과 기존 레포가 동일하여 `front_end/` 하나만 유지합니다.

## 기존 통합 앱 실행

레포 루트에서 실행합니다. Python 3.12 이상 환경을 권장하며, 의존성 버전은 원본에도 고정되어 있지 않아 재현성이 보장되지는 않습니다.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
# .env에 필요한 API 키 입력
python python_backend/app.py --host 127.0.0.1 --port 8001
```

다른 터미널에서 가상환경을 활성화하고:

```bash
python front_end/server.py --host 127.0.0.1 --port 8000
```

브라우저에서 <http://127.0.0.1:8000>에 접속합니다. 기억 추출·임베딩에는 OpenAI API가 필요합니다. 기존 답변 생성기는 기본적으로 template 모드이며, 실제 LLM 생성은 `ANSWER_GENERATOR_MODE=openai`로 선택합니다.

`run_pipeline.py`는 JSONL 대화 폴더를 입력받는 터미널 실행기입니다. 기존 `data/`에는 설명 문서만 있고 데모 JSONL이 빠져 있어 기본 예제를 바로 재현할 수 없습니다. 제출본의 `submission/testset/` JSON은 별도 형식이므로 그대로 대체할 수 없습니다.

## 검증

```bash
python -m unittest discover -s tests -v
(cd submission && python -m unittest discover -p 'test_answer_generator.py' -v)
```

정리 전 기존 테스트는 26개 중 16개 통과, 실패 1개·오류 9개였습니다. 누락된 JSONL fixture와 현재 환경의 Chroma 네이티브 모듈 문제로 전체 통과 상태가 아닙니다. 상세 검증 결과는 [정리 기록](docs/REPOSITORY.md)을 확인하세요.

실제 대화와 이미지, 로컬 벡터 DB, `.env`는 Git에 포함하지 않습니다. 과거 문서는 당시 설계를 기록한 것으로 현재 구현과 다를 수 있습니다.
