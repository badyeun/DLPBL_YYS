# 제출 압축본 코드

`undertone.zip`에서 복구한 코드입니다. 파일 내용은 아래 제외 항목 외에 수정하지 않았습니다.

- `answer_generator.py`: 제출본 테스트가 실제로 import하는 생성기. 근거 검증과 재생성 처리가 포함됩니다.
- `answer_verifier.py`: LLM 기반 후보 평가기.
- `test_answer_generator.py`: FakeLLM을 사용하는 생성기 테스트.
- `testset/`: 6개 주제의 JSON, 입력 상태 샘플, 보고서. 깨진 한글 파일명을 UTF-8/NFC로 복원했습니다.
- `variants/create_answer.py`: 별도 생성기 변형. 누락된 `utils`를 import하고 import 시 데모를 실행하므로 참고용으로만 보존합니다.
- `requirements-original.txt`: 원래 의존성 목록. 다른 실습 패키지까지 포함하므로 일반 설치에는 루트 `requirements.txt`를 사용합니다.

```bash
# 레포 루트에서 의존성 설치 후
cd submission
python -m unittest discover -p 'test_answer_generator.py' -v
```

웹 코드는 기존 `../front_end/`와 바이트 단위로 동일합니다. 중첩된 `front_end/front_end/`는 추가하지 않았습니다. 통합 서버와 기억관리 코드는 압축본에 없으며, 기존 `../python_backend/`와 자동 연결하지 않았습니다.

원본 `.env`, 캐시, macOS 메타데이터는 제외했습니다. `create_answer 2.py`는 `create_answer.py`에서 API 키 한 줄만 하드코딩한 변형이므로 제외했습니다. 원본 압축파일에 들어 있던 키는 재사용하지 말고 해당 서비스에서 폐기·재발급하는 것이 좋습니다.
