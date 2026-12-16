# 작업 현황

마지막 갱신: 2026-12-16

## 현재 상태

MVP와 공개 전 설치·경로·보안 개선, Whisper 용량·모델 상태·중복 설치 방지를 구현했다. 최신 로컬 자동 검사는 50개 중 49개 통과, localhost 포트 제한으로 실제 소켓 검사 1개 건너뜀. 실제 Homebrew 설치·YouTube 다운로드·Whisper 추론은 미검증이다. 소스코드는 GitHub 공개 저장소 exp-ahn/tube-extract에서 관리하며 Pages·공개 추출 서버는 배포하지 않는다. 원격 CI 결과는 해당 커밋의 Actions에서 확인한다. 사용자가 요청한 이 Mac의 Whisper 환경·설치 캐시 정리는 완료했다.

## 다음 작업

일반 Mac 환경에서 [QA.md](QA.md)의 신규 설치·실제 영상·Whisper 종단 시나리오를 확인한다. GitHub 업로드 후 arm64/Intel CI 결과를 확인하고 실제 Intel Mac의 CPU STT를 확인한다.

## 작업 목록

- [x] 프로젝트 기본 구조와 로컬 Git 저장소 생성
- [x] 기획 초안과 도구·UI 비교 및 선택
- [x] Apple Silicon·Python·yt-dlp·ffmpeg·Deno 환경 확인
- [x] URL 정규화 및 영상 미리보기 API/화면
- [x] 수동/자동·한국어/영어/번역 자막 선택, JSON3/SRT 정리
- [x] TXT/SRT/MP3 다중 추출, 고유 폴더·안전한 이름·ZIP·다운로드
- [x] 로컬 Whisper 선택 설치와 Apple MLX / CPU worker, fallback·모델 선택
- [x] Whisper 설치 전 용량·추후 설치 권장, 모델별 용량·다운로드 상태·최초 준비 안내
- [x] Setup의 Whisper 설치 여부 선확인, 준비된 환경의 설치 질문·venv/pip 생략
- [x] 요청에 따라 로컬 Whisper 실행 환경·전용 설치 캐시 삭제 및 자막·MP3 기능용 도구 유지
- [x] Tube Extract 로고의 띄어쓰기·굵기·색 개선
- [x] 단계별 진행·추정 시간·취소·오류 복구·부분 결과 유지
- [x] 한국어 도움말 모달, 저장 폴더 선택·Finder 열기
- [x] 더블클릭 런처 실행 권한, 중복 실행 방지·자동 포트·환경 안내
- [x] README·기획·결정·QA 문서 동기화
- [x] 자동 테스트 확대, 실제 ffmpeg MP3 변환, 기존 브라우저 정적 화면 확인
- [x] Setup 설치 → 실행 흐름, Start 설치 분리, 선택 Whisper 설치
- [x] 공통 CPU·Homebrew 탐색, Rosetta 재실행, 공백·한글·다른 cwd 경로
- [x] Whisper 가상환경 호환성 검사·백업·import 확인·wheel-only 설치
- [x] 개인 경로 제거, Git 제외 패턴과 공개 전 검사·SECURITY 문서
- [x] 파일별 만료 서명, 런타임 파일 권한·링크 검사
- [x] arm64/Intel × Python 3.10/3.12/3.13 GitHub Actions 설정
- [x] 로컬·GitHub Pages·공개 서버 비교 검토. 로컬 처리 유지와 필요 시 Pages 안내 사이트 추가를 권고, 배포는 수행하지 않음. 상세: DEPLOYMENT_REVIEW.md.
- [x] GitHub 공개 저장소에 소스 업로드, 로컬·원격 트리 및 이력 일치, 실행 권한·개인 파일 제외 확인
- [ ] 신규 Mac에서 실제 Homebrew·패키지 설치 후 자동 실행 확인
- [x] 기존 공개 커밋의 GitHub CI 6개 조합 성공 확인 (248e131)
- [x] Whisper 용량·모델 상태 개선 커밋의 GitHub CI 성공 확인 (6981504)
- [ ] 실제 localhost 서버로 전체 브라우저/API 흐름 확인
- [ ] 공개 영상의 실제 자막·오디오 추출 종단 확인
- [x] 사용자가 설치한 MLX Whisper 실행 환경 감지 확인 (모델 없음)
- [ ] MLX Whisper 실제 모델 다운로드·GPU 추론 확인
- [ ] Intel Mac의 faster-whisper 설치·CPU 추론 확인

## 최근 검증

- 중복 설치 방지: 실제 설치된 상태에서 터미널의 `Setup.command --no-start`와 설치 본문을 실행해 질문·용량 경고·pip 호출 없이 설치됨 안내로 종료 확인. 모의 환경으로 미설치/설치됨 분기, 잘못된 CPU·Python·누락 패키지 및 링크 환경 검사.
- 최신 `python3.12 -m unittest discover -v`: **50개 중 49개 통과, 1개 건너뜀**. Node UI 검사, Python/런처 문법 검사 통과. 아래 46개·39개 결과는 이전 기록.
- 사용자 요청으로 유휴 앱 종료 후 `.venv-stt/`와 `.cache/pip/` 삭제. 삭제 대상의 할당량 합계 **1,697,103,872바이트(약 1.70GB)**. 모델·HF 캐시와 가상환경 백업은 없었음. exports의 파일 4개 및 크기·수정 시각 유지 확인. 이후 Whisper 설치 여부는 false, 설치 전용 --check는 설치 필요(종료 코드 1)를 반환.
- 정리 후 실제 터미널 Setup --no-start에서 미설치 안내·용량 경고·설치 질문이 표시되고 N 선택으로 재설치 없이 종료. Start --check에서 기본 도구 준비 완료 확인.
- 설치 확인은 GPU를 초기화하지 않는다. 이 작업 환경의 실제 MLX import는 Metal 장치 접근 제한으로 실패했으며 이를 패키지 미설치로 오인해 재설치하지 않도록 했다.

- Whisper 용량·상태 안내 개선: Setup 선택 전 약 1.7GB 패키지·설치 캐시 참고값과 추후 설치 권장, 앱 설치 안내창 추가. 모델별 실제 캐시 상태·용량·첫 다운로드/재개/재사용 안내 구현. 로고를 Tube Extract로 변경.
- 최신 `python3.12 -m unittest discover -v`: **46개 중 45개 통과, 1개 건너뜀**. localhost bind 제한으로 실제 소켓 검사만 건너뜀. 아래 39개 결과는 이전 공개 버전 기록.
- `node tests/test_ui.cjs`: 3개 모델의 상태·용량, 선택 문구, 설치 미루기/확정 분기 통과. CI에도 추가.
- 가중치 구조 검사: 설정 파일만 있는 캐시, 잘린 NPZ/Safetensors, 미완료 링크, CPU 필수 파일 누락을 구분. 완료 snapshot은 Hub 요청 없이 재사용하는 모의 worker 검사 통과. 실제 모델은 다운로드하지 않음.
- Chrome 게스트의 로컬 HTML에서 Tube Extract 로고, Whisper 용량 목록과 설치 안내창·나중에 설치 닫기 확인. 실제 서버와 연결한 종단 검사는 아님.
- 이전 용량 안내 개선 시에는 환경 API에서 MLX 패키지 준비됨, small/medium/turbo 모델은 모두 미다운로드로 확인. 이후 사용자가 요청한 삭제 결과는 위 최신 기록을 따른다.

- `python3.12 -m unittest discover -v`: **39개 중 38개 통과, 1개 건너뜀** (2026-12-16). 건너뛴 항목은 sandbox의 localhost bind 금지로 인한 실제 소켓 검사.
- 기존 공개 커밋 248e131의 GitHub CI가 arm64/Intel × Python 3.10/3.12/3.13의 6개 조합에서 성공했고 실제 loopback 인증 검사도 통과했다. ffmpeg 없는 runner에서 모의 Whisper fallback 테스트가 실패한 원인을 확인하고, 이 단위 테스트의 도구 경로를 모의 값으로 격리했다. 실제 ffmpeg 변환 검사는 별도로 유지한다. 이후 변경의 CI 결과는 해당 커밋의 Actions에서 별도로 확인한다.
- 실제 Setup/Start --check 실행 통과. 기본 설치 도구는 준비되어 있다. 당시 Whisper는 미설치였으며 현재 패키지 상태는 위 최신 결과를 따른다. --check는 설치·서버 실행을 하지 않는다.
- 모의 설치 도구로 누락 항목 설치 → Start 호출, 실패 시 Start 미호출, 모든 도구 수동 설치 시 Homebrew 미설치 분기 확인. 실제 Homebrew 설치를 실행한 검사는 아니다.
- 공백·한글 경로와 다른 현재 폴더에서 프로젝트 루트 탐색, Python 후보 거부, 사용자 지정 prefix의 실행 파일 탐색 확인.
- 가상환경의 다른 CPU·지원 범위 밖 Python·누락 패키지 거부와 모의 Rosetta 감지 확인.
- 파일별 다운로드 서명의 정상·변조·다른 파일·만료 검사. 앱 연결 키 query 사용 거부 확인.
- 런타임 700/600 권한, 잠금 파일 심볼릭 링크·하드 링크 거부, 원자적 JSON 저장 확인.
- 공개 검사에서 주요 비밀 값 비출력, 개인 경로·런타임·쿠키 검출, 이미 추적된 ignored 파일 포함 확인. 실제 Git 업로드 후보 검사 통과.
- URL 변형/외부 도메인 차단, UTF-8 파일명 길이, JSON3 롤링 중복, 실제 반복 대사 보존, SRT 왕복·TXT 문단 확인.
- 실제 HTTP Handler에 메모리 요청을 보내 연결 키·Host/Origin·경로 검증, 다운로드 헤더, 입력 오류·자막 부재·미설치 안내 확인. 소켓을 사용한 검사는 아님.
- 실제 ffmpeg로 짧은 테스트 음원을 MP3로 변환하고 ffprobe에서 mp3 코덱 확인. YouTube 오디오는 사용하지 않음.
- TXT/SRT/ZIP 생성과 다운로드, 단일 작업·취소·무출력 프로세스 종료·timeout·오류 후 복구 확인.
- 모의 Whisper 엔진으로 한국어 전달, CPU int8 선택, 120초 구간의 전체 타임코드·마지막 구간 길이·진행 이벤트 확인. 모델 정확도나 GPU 성능 검사는 아님.
- `python3.12 -m compileall -q tube_extract scripts launch.py`: 통과.
- `node --check static/app.js`: 통과. `zsh -n Setup.command Start.command Install-Whisper.command scripts/common.zsh`: 통과.
- `Setup.command`, `Start.command`, `Install-Whisper.command`: 실행 권한 포함.
- Chrome 게스트 창에서 로컬 HTML의 레이아웃·TXT/SRT 다중 선택·Whisper 옵션 표시·도움말 열기/닫기 확인. 검증용 창은 정리함. 서버에 연결한 UI 종단 검사는 아님.
- 설치된 yt-dlp에서 사용한 progress/sub-format/sub-langs/ignore-config 옵션 지원 확인.
- 최초 환경 점검에서는 기본 도구 누락 없음, Whisper 패키지와 모델 미설치 확인. 이후 사용자가 패키지를 설치한 상태는 위 최신 결과를 따른다.

## 막힌 일과 확인할 내용

- PyPI 설치와 공개 YouTube 조회를 시도했으나 외부 DNS 해석이 차단되었다. Whisper 대형 패키지·모델은 다운로드하지 않았다.
- 로컬 서버 시작을 시도했으나 socket.bind가 `Operation not permitted`로 차단되었다. 이 제약을 우회하지 않고 메모리 HTTP 검사와 정적 브라우저 검사로 대체했다.
- 기본 FastAPI 후보는 패키지 설치 제약과 실행 단순성을 고려해 Python 표준 라이브러리로 변경했다. 기본 앱 실행에는 pip 설치가 필요 없다.
- 실제 영상의 YouTube 차단 여부, STT 품질·속도·메모리, Finder 네이티브 폴더 선택과 더블클릭의 OS 종단 흐름은 일반 Mac 환경에서 추가 확인해야 한다.
- Homebrew의 현재 Intel/구형 macOS 지원 등급과 ML wheel 제공에 따라 자동 설치가 제한될 수 있다. 특정 M 시리즈나 모든 macOS 조합에서 실제 검증한 것으로 설명하지 않는다.
