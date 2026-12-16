# 주요 결정

현재 유효한 제품 기획은 `PLAN.md`에서 관리한다. 이 문서에는 중요한 선택의 이유와 영향을 기록한다. 기술 스택 등 아직 정하지 않은 사항을 결정한 것처럼 적지 않는다.

## D-001 · 문서와 코드의 관리 위치

- 날짜: 2026-12-16
- 상태: 적용
- 결정: 기획과 코드를 한 프로젝트 폴더 및 Git 저장소에서 관리한다. 초기 문서는 `PLAN.md`, `TASKS.md`, `DECISIONS.md`로 시작한다.
- 이유: 기획 변경과 구현 변경을 함께 추적하고, 다른 세션이나 에이전트가 프로젝트 맥락을 이어받을 수 있도록 한다.
- 영향: 조사가 쌓이거나 화면·지표·QA가 복잡해지면 필요한 문서만 추가하고 기존 문서에서 연결한다.

## D-002 · 설치된 yt-dlp와 ffmpeg를 재사용

- 날짜: 2026-12-16
- 상태: 적용
- 결정: yt-dlp CLI로 메타데이터·자막·오디오를 가져오고 ffmpeg로 MP3·자막 변환을 처리한다. 사용자 전역 yt-dlp 설정은 `--ignore-config`로 격리한다.
- 이유: youtube-transcript-api는 자막에는 간편하지만 오디오 경로가 별도로 필요하다. 기존 Homebrew 도구를 재사용하는 편이 설치·오류 진단 경로를 단순하게 한다.
- 영향: YouTube 변경이나 봇·로그인 제한은 앱에서 해결을 보장할 수 없다. 업데이트·오류 안내를 제공한다. 자동 쿠키 읽기나 외부 프록시를 추가하지 않는다.
- 근거: [yt-dlp](https://github.com/yt-dlp/yt-dlp), [youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api), [EJS](https://github.com/yt-dlp/yt-dlp/wiki/EJS).

## D-003 · 기본 패키지 설치가 필요 없는 로컬 웹 UI

- 날짜: 2026-12-16
- 상태: 적용 (초기 FastAPI 후보를 대체)
- 결정: Python 표준 ThreadingHTTPServer + 정적 HTML/CSS/JS + .command 런처. 서버는 127.0.0.1의 자동 선택 포트에서만 실행한다.
- 이유: FastAPI 설치를 시도했으나 개발 환경에서 PyPI DNS 연결이 차단되었다. 개인용 로컬 API의 범위에서는 표준 라이브러리로 충분하며, 기본 앱의 설치 실패 지점을 줄일 수 있다. Streamlit/Gradio보다 세밀한 진행·다운로드·모달 UI를 만들 수 있고 네이티브 앱 서명·패키징이 필요 없다.
- 영향: 공개 서버로 배포하는 구조가 아니다. 연결 키, Host/Origin 검사, 고정 정적 경로, 요청 크기 제한을 구현한다. 새 프레임워크를 도입할 때는 개인 로컬 사용 범위를 재검토한다.

## D-004 · Whisper는 선택 설치·별도 프로세스

- 날짜: 2026-12-16
- 상태: 구현, 실제 모델 실행 미검증
- 결정: Apple Silicon은 mlx-whisper, Intel은 faster-whisper CPU int8. small 기본값과 medium/turbo 선택. 별도 .venv-stt와 프로젝트 내 모델 캐시를 사용한다.
- 이유: 기본 자막·MP3 기능이 대형 ML 패키지 설치에 묶이지 않도록 한다. Python 3.15 대신 설치된 3.12를 우선 사용한다. whisper.cpp도 좋은 macOS 대안이지만 이번에는 Python 엔진의 반환 세그먼트를 직접 처리한다.
- 영향: 첫 설치·모델 다운로드는 네트워크와 저장 공간이 필요하다. 모델 준비와 실제 추론을 별도 단계로 표시하며, 120초 구간 처리 후 실측 ETA를 제공한다. 구간 경계와 Whisper 오인식은 검토가 필요하다.
- 근거: [MLX Whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper), [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [whisper.cpp](https://github.com/ggml-org/whisper.cpp), [모델 비교](https://github.com/openai/whisper#available-models-and-languages).

## D-005 · 작업별 폴더와 부분 완료 파일 유지

- 날짜: 2026-12-16
- 상태: 적용
- 결정: 안전한 제목·영상 ID·시각·작업 ID로 결과 폴더를 만들고 개별 파일과 ZIP을 제공한다. 한 번에 한 작업만 실행하며 취소 시 실행한 프로세스 그룹을 종료한다.
- 이유: 기존 파일 덮어쓰기와 동시 STT 메모리 급증을 피하고, TXT/SRT 실패로 먼저 완성한 MP3까지 잃지 않도록 한다.
- 영향: 출력은 exports/ 또는 지정 폴더에 유지한다. 다운로드 URL은 메모리 작업 기록의 수명 동안 유효하며 재실행 후에는 Finder에서 기존 파일을 연다.

## D-006 · 공개 배포용 설치·실행 분리

- 날짜: 2026-12-16
- 상태: 구현, 실제 신규 Mac 설치 미검증
- 결정: Setup.command가 필요한 Python·yt-dlp·ffmpeg·Deno를 설치하고 Start.command를 호출한다. Start는 설치하지 않는다. Whisper는 첫 설치 선택 또는 별도 설치로 유지한다. Node와 MacWhisper는 의존성이 아니므로 설치하지 않는다.
- 이유: 새 사용자에게 CLI 설치 명령을 반복 입력하게 하지 않으면서 평소 실행의 변경 범위를 예측할 수 있게 한다.
- 영향: Homebrew가 없고 도구 설치가 필요할 때에만 공식 HTTPS 설치 프로그램을 실행한다. 확인·관리자 인증은 Homebrew가 직접 처리한다. 이미 있는 도구는 재사용하고 설치 실패 시 실행으로 넘어가지 않는다. --check는 설치와 서버 실행을 하지 않는다.

## D-007 · 칩 모델 대신 CPU·프로세스·실제 설치 경로 탐색

- 날짜: 2026-12-16
- 상태: 구현, 다중 Mac 실기기 미검증
- 결정: 공통 zsh 함수에서 Homebrew prefix와 versioned Python bin을 탐색한다. Rosetta 셸이면 arm64 런처로 재실행하고 Python의 아키텍처를 검사한다. 프로젝트 자신의 위치를 기준으로 동작하며 개인 계정 경로를 문서에서 제거한다.
- 이유: Homebrew의 기본 위치·사용자 지정 prefix·Finder PATH·Rosetta 차이를 특정 M 시리즈의 파일 트리로 오인하지 않도록 한다.
- 영향: 다른 CPU/Python의 Whisper 가상환경은 백업 후 다시 생성하고 호환 wheel만 설치한다. 모든 구형 macOS 지원을 약속하지 않으며 현재 Homebrew 지원 정책을 문서에 연결한다. arm64/Intel × Python 3.10/3.12/3.13의 CI 설정을 추가한다. 실제 GitHub 실행 전에는 통과로 보고하지 않는다.
- 근거: [Homebrew 설치](https://docs.brew.sh/Installation), [지원 등급](https://docs.brew.sh/Support-Tiers), [GitHub macOS runner](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

## D-008 · 공개 파일 검사와 만료되는 파일 다운로드 서명

- 날짜: 2026-12-16
- 상태: 적용 (D-005의 다운로드 URL 유효 기간 설명 대체)
- 결정: 파일별 15분 HMAC 서명 URL을 발급하고 클릭할 때 갱신한다. 앱 연결 키는 다운로드 주소에 포함하지 않는다. 런타임 파일은 owner-only로 열고 링크·파일 종류를 검사한다. Git 업로드 후보에 대한 개인 경로·주요 비밀·생성 파일 검사 스크립트를 둔다.
- 이유: 다운로드 기록에 앱 전체 접근 키가 남는 범위를 줄이고 런타임 파일이 public repo에 섞이지 않도록 한다.
- 영향: 링크가 만료되어도 앱 안에서 다시 누르면 새 서명을 받는다. 앱 종료 후 기존 결과는 Finder에서 확인한다. 공개 검사 스크립트는 과거 Git 이력이나 모든 비밀 형태를 보증하지 않는다.

## D-009 · 로컬 처리 유지와 Pages의 역할

- 날짜: 2026-12-16
- 상태: 검토 권고, 배포 미수행
- 권고: 실제 추출은 현재 로컬 구조를 유지한다. GitHub Pages는 소개·설치 안내 사이트로 필요 시 추가하고 공개 추출 서버는 보류한다.
- 이유: Pages는 Python 작업을 실행하지 못하며 현재 앱은 로컬 한 사용자·한 작업·Finder 통합 전제다. 서버형 전환은 설치 편의와 맞바꾸어 연산비·사용자 격리·작업 제한·데이터 관리 운영을 추가한다.
- 영향: 코드·배포 설정은 변경하지 않는다. 설치 없는 사용이 핵심 요구가 되면 별도 서버형 제품으로 다시 평가한다.
- 상세 근거: [배포 방식 검토](DEPLOYMENT_REVIEW.md).

## D-010 · Whisper 설치 비용을 패키지와 모델로 구분

- 날짜: 2026-12-16
- 상태: 구현, 실제 모델 다운로드·추론 미검증
- 결정: 설치 선택 전에 약 1.7GB의 패키지·설치 캐시 실측 참고값과 추후 설치 권장을 표시한다. 모델별 엔진·용량 정보를 공통 카탈로그로 관리하고 UI·첫 다운로드 단계·worker 기록에서 공유한다. 상단 표기는 Tube Extract로 띄우고 굵기·색을 조정한다.
- 이유: 모델을 받지 않아도 큰 실행 환경이 설치되며, 용량과 다운로드 여부를 알고 선택할 수 있어야 한다. 설정 파일만으로 모델 다운로드 완료를 판단하면 중단된 다운로드를 완료로 오인할 수 있다.
- 영향: 캐시의 필수 파일과 가중치 구조를 가벼운 오프라인 검사로 확인하며 미완료 상태를 구분한다. 완료된 로컬 snapshot은 네트워크 조회 없이 재사용한다. 용량은 근사값이며 패키지 실측은 모든 Mac의 보장값이 아니다. 대형 모델을 자동 검사에서 내려받지 않는다.
