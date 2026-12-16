# Tube Extract

YouTube 링크를 넣으면 **TXT · SRT · MP3**를 저장하는 macOS 로컬 웹 앱입니다. 무료 로컬 Whisper 받아쓰기를 선택할 수 있습니다. 기본 UI에는 별도 Python 패키지나 Node 빌드가 필요하지 않습니다.

## 처음 설치하고 실행하기

1. 저장소를 내려받아 **쓰기 가능한 로컬 폴더**에 둡니다. 폴더 이름과 위치는 자유롭고 공백·한글 경로도 지원합니다.
2. **`Setup.command`를 더블클릭**합니다. 필요한 경우 Homebrew의 공식 설치 프로그램을 실행하고, Python·yt-dlp·ffmpeg/ffprobe·Deno 중 누락된 항목만 설치합니다.
3. 기존 Whisper 실행 환경의 CPU·Python 호환성과 패키지 존재를 먼저 확인합니다. 준비되어 있으면 설치 질문과 재설치를 건너뜁니다. 없거나 호환되지 않으면 용량 안내를 읽고 설치할지 선택합니다. **당장 받아쓰기를 사용하지 않는다면 나중에 설치하는 것을 권장합니다.** 기본값은 설치하지 않기이며 모델은 첫 받아쓰기 때 받습니다.
4. 설치가 끝나면 **앱을 자동으로 실행**하고 기본 브라우저를 엽니다.
5. 다음부터는 **`Start.command`만 더블클릭**합니다. 이 파일은 환경 확인과 앱 실행만 담당하며 패키지를 설치하거나 업데이트하지 않습니다.

**Node와 MacWhisper는 필요하지 않습니다.** 화면은 빌드가 필요 없는 HTML/JS이며, 받아쓰기는 자체 오픈소스 Whisper 엔진을 사용합니다. MacWhisper는 추출한 MP3를 가져갈 수 있는 별도 앱의 예시입니다.

Homebrew 최초 설치에는 인터넷과 관리자 확인·암호가 필요할 수 있습니다. 공식 설치 프로그램이 변경 내용을 표시합니다. Homebrew나 다른 전역 도구를 제거하지 않으며, 설치 실패 시 앱 실행으로 넘어가지 않습니다. 이미 수동 설치한 도구가 모두 있으면 Homebrew 없이도 재사용합니다.

설치 옵션은 터미널이나 자동화에서 사용할 수 있습니다. 명령을 실행할 때는 프로젝트 폴더를 현재 위치로 사용하세요.

```sh
./Setup.command                           # 첫 설치 → Whisper 선택 → 앱 실행
./Setup.command --with-whisper             # Whisper 준비 (이미 설치된 호환 환경 재사용) → 앱 실행
./Setup.command --without-whisper          # 기본 도구만 설치 → 앱 실행
./Setup.command --without-whisper --no-start # 설치만 수행
./Setup.command --check                    # 설치 없이 기본 환경 확인
./Start.command --check                    # 설치·서버 실행 없이 기본 환경 확인
python3.12 scripts/setup_whisper.py --check # 설치 없이 Whisper 호환 환경·패키지 확인 (준비됨 0, 설치 필요 1)
```

Git으로 받은 런처에는 실행 권한을 포함합니다. ZIP 다운로드·복사 중 권한이 사라졌다면 프로젝트 위치에 맞게 다음 예시를 수정해 한 번만 실행하세요. `$HOME`은 각 사용자의 홈 폴더로 자동 확장됩니다.

```sh
# Downloads에 ZIP을 풀었다고 가정한 예시. 실제 폴더 이름에 맞게 수정하세요.
cd "$HOME/Downloads/tube-extract-main"
chmod +x Setup.command Start.command Install-Whisper.command
```

`static/index.html`을 직접 여는 것은 화면 미리보기용입니다. 실제 추출에는 런처를 사용하세요. Gatekeeper 등 macOS 보안 경고가 나오면 파일의 출처와 macOS 안내를 확인하세요. 보안 설정이나 격리를 자동으로 해제하지 않습니다.

## 평소 사용하기

1. Start.command 실행 → 링크 입력 → **영상 확인**.
2. 제목·썸네일·길이·자막 언어를 확인합니다.
3. TXT/SRT/MP3를 하나 이상 고르고 **파일 추출하기**.
4. 완료 후 **Finder에서 폴더 열기**, 파일별 다운로드 또는 ZIP 다운로드를 사용합니다.

터미널 창은 서버 실행 중 열려 있습니다. 종료는 화면의 **앱 종료** 또는 실행 창에서 **Ctrl+C**를 누릅니다. 브라우저 탭만 닫으면 서버는 계속 실행됩니다. 런처를 다시 열면 기존 서버를 사용하며 포트는 자동으로 선택합니다.

## Mac 호환성과 실행 파일 탐색

M1·M2·M3 등 칩 모델별 폴더 이름을 가정하지 않습니다. 다음 기준으로 탐색합니다.

- **Apple Silicon arm64**: 기본 Homebrew 위치를 우선 사용합니다.
- **Intel x86_64**: Intel Homebrew 위치를 우선 사용합니다.
- **Rosetta 셸**: 런처를 Apple Silicon 기본 아키텍처로 다시 실행해 Intel Python과 MLX가 섞이지 않도록 합니다.
- **Homebrew 사용자 지정 위치**: PATH와 `HOMEBREW_PREFIX`에서 찾은 brew에 `brew --prefix`를 질의합니다. 버전별 Python formula의 bin 폴더도 탐색합니다.
- **다른 설치 경로**: PATH에 있는 실행 파일을 재사용합니다. Python은 버전뿐 아니라 현재 프로세스의 아키텍처가 같은지 확인합니다.

Python은 3.12 → 3.13 → 3.11 → 3.10 → python3 순서로 검사합니다. 기본 앱은 3.10 이상, Whisper 설치는 3.10~3.13을 사용하며 **3.12를 권장**합니다. 런처는 프로젝트 자신의 위치를 기준으로 동작합니다. 다른 폴더에서 호출해도 개인 계정 이름이나 고정 프로젝트 위치에 의존하지 않습니다.

| 범위 | 지원 방침 |
| --- | --- |
| 기본 앱 | macOS에서 호환 Python 3.10+와 실행 가능한 외부 도구가 있어야 함 |
| 신규 자동 설치 권장 | 현재 Homebrew가 공식 지원하는 Apple Silicon/macOS 환경 |
| Intel Mac | x86_64 경로·CPU STT 구현. 현재 Homebrew 지원 수준과 개별 패키지 wheel 제공에 따라 설치가 제한될 수 있음 |
| 구형 macOS | 도구를 이미 갖춘 환경은 사용할 수 있지만 최신 Homebrew·Python/ML wheel의 설치 성공을 보장하지 않음 |
| Windows/Linux | macOS 런처와 Finder 통합의 지원 대상에서 제외 |

2026-12-16 확인 기준 Homebrew 공식 설치 문서는 macOS 15 이상을 요구하며 Intel은 Tier 3로 분류합니다. 이는 앱의 Python 문법 요구와 별개의 설치 정책입니다. 최신 기준은 [Homebrew 설치 문서](https://docs.brew.sh/Installation)와 [지원 등급](https://docs.brew.sh/Support-Tiers)을 확인하세요. 특정 M 시리즈·모든 OS 조합에서 실제 검증했다고 주장하지 않습니다.

프로젝트를 다른 Mac으로 복사하거나 Python이 교체되어 Whisper 가상환경을 실행할 수 없으면 선택 설치 시 기존 환경을 `.venv-stt-backup-.../`로 보관하고 다시 준비합니다. 모델 캐시는 재사용할 수 있지만 가상환경 자체는 Mac 간 배포물로 포함하지 않습니다.

실행 화면 하단의 **환경 및 설치 안내**에서 현재 Mac의 CPU·버전·도구 상태를 확인할 수 있습니다. 수동 설치/업데이트가 필요하면 다음을 사용합니다.

```sh
brew install python@3.12 yt-dlp ffmpeg deno
brew upgrade yt-dlp ffmpeg deno
```

`ffmpeg`는 Python 패키지가 아닌 실행 파일이 필요하며 `ffprobe`가 함께 설치됩니다. yt-dlp의 YouTube 지원에는 Deno와 EJS 구성도 중요합니다. [공식 의존성 안내](https://github.com/yt-dlp/yt-dlp#dependencies), [EJS 안내](https://github.com/yt-dlp/yt-dlp/wiki/EJS)

## 파일과 자막 선택

| 선택 | 쓰임 |
| --- | --- |
| TXT | 타임코드 없는 UTF-8 텍스트. 글로 읽기, ChatGPT/AI 요약, 메모 |
| SRT | UTF-8 대사와 타임코드. 편집기 자막 가져오기, 시간대별 대사 찾기 |
| MP3 | VBR 고품질 오디오(libmp3lame q=2). 감상, MacWhisper 입력 |
| Whisper | YouTube 자막 대신 또는 자막 부재·다운로드 실패 시 Mac에서 직접 받아쓰기 |

일반 watch 링크, Shorts, youtu.be 공유 링크, mobile/music/embed/live 링크를 받습니다. 한 번에 영상 하나만 처리하며 재생목록 파라미터는 제거합니다. 진행 중이거나 예정된 라이브는 제외합니다.

기본 언어는 **한국어 → 영어 → 다른 언어**입니다. 같은 언어군에서 원본·수동 자막을 우선하고, 다음으로 자동 생성 자막을 사용합니다. YouTube 자동 번역 트랙은 **자동 번역**으로 구분합니다. 드롭다운에서 언어와 수동/자동 트랙을 직접 선택할 수도 있습니다.

TXT는 자막 태그·시간 표시를 제거하고, 겹치는 자동 자막의 반복을 정리하며, 발화 간격과 문장 길이에 따라 문단을 나눕니다. 실제로 연속 반복된 대사를 과하게 삭제하지 않도록 시간대가 겹칠 때만 반복을 정리합니다. 문장 재작성·번역·AI 요약은 하지 않습니다.

Whisper 토글의 사용 방식:

- **YouTube 자막 대신 받아쓰기**: 항상 오디오를 내려받아 로컬 모델로 TXT/SRT를 생성합니다.
- **자막이 없거나 실패할 때만**: 우선 YouTube 자막을 사용하고, 없거나 다운로드에 실패하면 Whisper로 전환합니다. 전환에 대비해 Whisper를 미리 설치해 두세요.

MP3만 선택하면 Whisper가 켜져 있어도 받아쓰기를 수행하지 않습니다.

## 무료 로컬 Whisper 준비

첫 설치에서 함께 선택하거나, 이후 화면의 **Whisper 준비** 또는 **`Install-Whisper.command`**를 사용하세요. 프로젝트의 `.venv-stt/`에만 패키지를 설치합니다. 기본 자막/MP3 기능은 이 설치와 무관하게 사용할 수 있습니다.

Setup 재실행은 준비된 Whisper를 감지하면 설치 질문을 생략합니다. `--with-whisper`, `Install-Whisper.command`, 앱의 설치 요청도 이미 호환 패키지가 있으면 venv/pip 설치 없이 재사용합니다. 설치 여부 점검은 GPU를 초기화하지 않는 가벼운 검사이며 실제 모델 추론 성공과는 별개입니다. 새 패키지를 설치한 뒤에는 실제 import 검사도 수행합니다.

**모델 없이도 실행 패키지와 설치 캐시가 약 1.7GB를 사용할 수 있습니다.** Apple Silicon에서 실행 환경 약 1.4GB + pip 설치 캐시 약 0.3GB를 측정한 참고값이며, OS·CPU·패키지 버전에 따라 달라집니다. 아래 모델 용량은 여기에 추가됩니다. 지금 받아쓸 계획이 없다면 설치를 미루세요. 터미널 설치 선택 전에 이 안내를 표시하고, 앱에서는 용량 안내창의 **나중에 설치 / 지금 패키지 설치**로 선택합니다.

- **Apple Silicon**: `mlx-whisper`가 Apple GPU/MLX를 사용합니다.
- **Intel 또는 다른 CPU 환경**: `faster-whisper`가 CPU int8을 사용합니다. Intel Mac에서의 실제 실행은 아직 검증하지 않았습니다.
- 선택한 모델은 첫 받아쓰기에서 Hugging Face 공개 저장소로부터 받습니다. 모델 다운로드와 YouTube 접근에는 인터넷이 필요합니다.
- 모델은 `.cache/models/`, Hugging Face 보조 캐시는 `.cache/huggingface/`에 저장합니다. 이후 같은 모델의 로컬 캐시를 재사용합니다.
- 호환 wheel이 있는 패키지만 설치합니다. OS/CPU용 wheel이 없으면 임의의 소스 빌드를 시작하지 않고 안내합니다. 설치 후 실제 import를 확인합니다.
- 음성은 외부 STT API로 업로드하지 않습니다. API 키·유료 서비스·구독이 필요하지 않습니다.

| 모델 | MLX 다운로드 용량 | CPU 다운로드 용량 | 참고 메모리 | 추천 |
| --- | --- | --- | --- | --- |
| small | 약 481MB | 약 486MB | 약 2GB 이상 + OS·앱 여유 | 기본값. 메모리 절약과 빠른 시작 |
| medium | 약 1.52GB | 약 1.53GB | 약 5GB 이상 + 여유 | 느려도 품질을 비교하고 싶을 때 |
| large-v3-turbo | 약 1.61GB | 약 1.62GB | 약 6GB 이상 + 여유 | Apple Silicon에서 속도·품질 균형 후보 |

용량은 아래 연결한 공개 모델 저장소의 2026-12-16 확인 기준 근사값(십진 MB/GB)입니다. 모델 변경·보조 파일·파일시스템에 따라 실제 디스크 사용량은 달라집니다. 다운로드 용량과 추론 메모리는 별개이며 CPU int8 실행이 다운로드 파일을 같은 비율로 줄이지는 않습니다. 참고 메모리는 실행 엔진, 언어와 오디오 길이에 따라 다릅니다. OpenAI의 VRAM 표를 Mac의 총 RAM 사용량이나 Mac 속도 보장으로 해석하지 마세요. 8GB Mac은 small부터, 메모리에 여유가 있으면 turbo를 비교하는 방식을 권장합니다. [Whisper 모델 비교](https://github.com/openai/whisper#available-models-and-languages)

Whisper를 켜면 **모델별 용량과 다운로드 상태**를 한눈에 볼 수 있습니다. `미다운로드 / 다운로드 미완료 / 다운로드 완료`를 구분하고, 선택한 모델의 첫 다운로드·재개·재사용 안내를 표시합니다. **상태 새로고침**으로 다시 확인할 수 있습니다. 완료 상태는 프로젝트 캐시의 설정·필수 파일·가중치 파일 구조를 확인한 결과이며 실제 추론 성공 보증은 아닙니다. 첫 실행의 모델 준비 단계와 상세 기록에도 모델 용량을 표시합니다.

앱은 영상 길이와 엔진·모델에 따른 **넓은 범위의 초기 예상 시간**을 표시합니다. 실제 추론은 120초 구간으로 나누고, 첫 구간 처리 후 실측 속도로 남은 시간을 갱신합니다. 진행률은 현재 단계 기준이며 전체 작업의 확정된 남은 시간은 아닙니다. 모델 다운로드 단계는 정확한 퍼센트 대신 준비 상태를 표시합니다.

Whisper가 YouTube 자막보다 항상 정확한 것은 아닙니다. 무음, 잡음, 고유명사, 다국어 혼합에서 오인식·환각이 생길 수 있습니다. 120초 구간 경계의 단어·자막 연결도 검토하세요. 언어를 알면 음성 언어를 한국어/영어로 지정해 보세요.

현재 연결한 모델:

- MLX: [small](https://huggingface.co/mlx-community/whisper-small-mlx), [medium](https://huggingface.co/mlx-community/whisper-medium-mlx), [turbo](https://huggingface.co/mlx-community/whisper-large-v3-turbo)
- CPU: [small](https://huggingface.co/Systran/faster-whisper-small), [medium](https://huggingface.co/Systran/faster-whisper-medium), [turbo](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo)

## 저장 위치와 개인정보

기본 위치는 이 프로젝트의 **`exports/`**입니다. 폴더 선택 버튼으로 macOS 폴더 선택 창을 열거나 `~/Downloads`를 확장한 절대 경로를 직접 입력할 수 있습니다. 마지막 저장 폴더는 해당 브라우저의 로컬 저장소에 기억합니다.

각 추출은 `안전한 제목 [영상ID] - 날짜-시각-작업ID/` 폴더에 저장하므로 기존 결과를 덮어쓰지 않습니다. 제목을 NFC로 정규화하고 경로 구분자·제어 문자·macOS에서 문제가 될 문자를 정리하며 UTF-8 바이트 길이도 제한합니다. 여러 파일을 선택하면 ZIP도 만듭니다. 중간 실패 시 이미 완성한 MP3 등은 유지됩니다.

새 작업 폴더는 현재 사용자만 접근하도록 700 권한으로 생성합니다. 이미 선택한 상위 저장 폴더의 권한은 변경하지 않습니다.

서버는 **127.0.0.1**에만 열립니다. 매 실행마다 연결 키를 만들고, API 연결 키와 Host·Origin을 검사합니다. 연결 키는 브라우저 URL fragment로 전달한 뒤 주소에서 제거합니다. `.runtime/`의 연결 정보는 현재 사용자만 읽을 수 있도록 제한합니다. 다운로드 주소에는 앱 연결 키 대신 해당 파일에만 유효한 15분 서명을 사용하고, 다운로드를 누를 때 갱신합니다. 런타임 폴더는 700, 연결 정보·잠금 파일은 600 권한을 사용하며 잠금 파일의 심볼릭 링크·하드 링크를 거부합니다. 외부 CDN·분석 스크립트·클라우드 저장은 없습니다.

메타데이터·자막·오디오는 YouTube에서, 썸네일은 YouTube 이미지 서버에서 가져옵니다. Whisper 설치·모델 준비 시 PyPI/Hugging Face와 통신합니다. 로컬 실행이 모든 기능의 완전한 오프라인 실행을 의미하지는 않습니다. 작업 내역은 메모리에만 두고 최근 40개를 유지합니다. 앱을 종료해도 추출 파일은 남습니다.

## 도구와 UI를 이렇게 선택했습니다

| 추출 도구 | 장점과 제약 | 선택 |
| --- | --- | --- |
| yt-dlp + ffmpeg | 영상 정보·수동/자동 자막·오디오를 한 경로에서 처리. YouTube 변경에 맞춘 업데이트 필요 | 채택, 설치된 CLI 재사용 |
| youtube-transcript-api | 자막 전용 Python API가 간단함. 오디오·썸네일 등 별도 처리 필요, YouTube 차단 가능 | 초기 의존성에 추가하지 않음 |
| mlx-whisper | Apple Silicon GPU 활용, Python 연동 용이 | Apple Silicon STT |
| faster-whisper | CTranslate2 CPU int8, Python 연동 | Intel STT |
| whisper.cpp | Metal/Core ML·CPU, 독립 바이너리와 양자화 모델에 장점 | 추후 앱 번들 배포의 대안. 이번에는 Python 작업 제어와 통합 |

| UI | 더블클릭 실행 관점 | 선택 |
| --- | --- | --- |
| Python 표준 HTTP 서버 + HTML | 별도 기본 패키지 설치 없이 실행, UI·작업 제어 가능. localhost 개인 사용 범위 | 최종 채택 |
| FastAPI/Flask + HTML | API 개발 편의와 검증 생태계. 추가 설치 필요 | 최초 후보. 개발 환경의 패키지망 제약과 배포 단순성을 고려해 표준 서버로 조정 |
| Streamlit/Gradio | 빠른 기본 UI, Python 의존성과 프레임워크의 갱신 방식 존재 | 세밀한 진행·저장·모달 UI 때문에 미채택 |
| SwiftUI / PySide / 웹뷰 데스크톱 | 앱 아이콘·네이티브 통합. 패키징·서명·업데이트 비용 증가 | 현재는 실행 가능한 .command 제공 |

## 구조

```text
tube-extract/
├── Setup.command                # 누락 도구 설치 후 앱 실행
├── Start.command                # 설치 없는 평소 실행, 기본 도구 점검
├── Install-Whisper.command       # 선택 설치 런처
├── launch.py                    # 중복 실행 방지, 포트 선택, 브라우저 열기
├── tube_extract/
│   ├── server.py                # 로컬 HTTP API·다운로드
│   ├── extractor.py             # yt-dlp·ffmpeg·Whisper 연결
│   ├── jobs.py                  # 작업 상태·취소·에러 안내
│   ├── media.py                 # URL·파일명·자막 파싱/정리
│   ├── environment.py           # 설치 도구·CPU·모델 캐시 점검
│   ├── whisper_models.py        # 모델별 용량·실제 가중치 캐시 상태
│   └── private_files.py         # 런타임 파일 권한·안전한 저장
├── static/                      # 한국어 HTML/CSS/JS, 도움말 모달
├── scripts/                     # 공통 런처·Whisper 설치/추론·공개 전 검사
├── .github/workflows/checks.yml # arm64/Intel macOS 자동 검사 설정
├── requirements-whisper-*.txt    # 선택 패키지 호환 버전 범위
├── tests/                       # 기본 패키지 없이 unittest 실행
├── docs/                        # 기획·결정·검증 정본
├── exports/                     # 실행 시 생성되는 추출 결과 (Git 제외)
├── .venv-stt/                   # 선택 설치 가상환경 (Git 제외)
├── .cache/                      # 모델·작업 캐시 (Git 제외)
└── .runtime/                    # 로컬 연결 정보 (Git 제외)
```

## 개발·검증

```sh
python3.12 launch.py                  # 개발 실행, 브라우저 자동 열기
python3.12 launch.py --no-browser     # 자동 열기 생략
python3.12 -m unittest discover -v
python3.12 -m compileall -q tube_extract scripts launch.py
node --check static/app.js            # 개발용 문법 검사, 실행에는 Node 불필요
node tests/test_ui.cjs               # 용량·상태 표시, 설치 선택 동작
zsh -n Setup.command Start.command Install-Whisper.command scripts/common.zsh
python3.12 scripts/check_release.py
```

검증 내용과 제약은 [TASKS.md](docs/TASKS.md), 수동 확인 절차는 [QA.md](docs/QA.md)에 기록합니다. 현재 개발 샌드박스는 외부 DNS·localhost bind를 차단하므로 실제 YouTube 다운로드와 모델 설치·GPU/CPU 추론은 완료 검증하지 못했습니다. HTTP 요청은 메모리에서, MP3는 실제 ffmpeg로 검증했습니다. 기본 화면·다중 포맷 선택·Whisper 펼치기·도움말은 Chrome에서 로컬 HTML로 확인했습니다.

## GitHub 공개 전 점검

```sh
python3.12 -m unittest discover -v
python3.12 scripts/check_release.py
```

검사 스크립트는 Git의 현재 추적 파일과 무시되지 않은 새 파일을 확인합니다. 개인 홈 경로, 주요 토큰·개인 키 패턴, 쿠키, 모델·가상환경·캐시·런타임·결과 파일을 검사하며 일치한 비밀 값은 출력하지 않습니다. `.gitignore`에 나중에 추가한 파일도 이미 추적 중이면 검사 대상입니다. 모든 비밀 형태와 과거 커밋 이력을 검사하는 도구는 아니므로 공개할 변경 내용도 검토하세요.

`.github/workflows/checks.yml`은 macOS 15의 arm64/Intel과 Python 3.10·3.12·3.13 조합에 기본 테스트·소켓 smoke 검사·문법·공개 파일 검사를 설정합니다. 기본 검사에서 Homebrew를 설치하거나 대형 Whisper 모델을 받지 않습니다. 워크플로 실행 결과는 GitHub 업로드 후 Actions에서 확인할 수 있으며, 설정을 추가한 것과 실제 통과한 결과는 구분합니다.

개인 추출물, `.runtime/`, `.cache/`, `.venv-stt*/`, `.env`, 쿠키·키 파일은 업로드 대상에서 제외합니다. 버그 보고에 실행 로그나 화면을 첨부할 때에는 개인 영상 제목·폴더 경로·연결 키·서명 URL을 제거하세요. 자세한 범위는 [SECURITY.md](SECURITY.md)에 있습니다.

## 문제 해결

| 현상 | 다음 행동 |
| --- | --- |
| 자막 없음 | MP3 또는 Whisper를 선택 |
| 연결 키 없음·만료 | 주소를 직접 입력하는 대신 Start.command로 다시 열기 |
| DNS/연결 실패 | 인터넷·VPN·방화벽 확인 후 재시도 |
| 403/서명 처리 오류 | yt-dlp와 Deno 업데이트, [EJS 설치 안내](https://github.com/yt-dlp/yt-dlp/wiki/EJS) 확인 |
| 429 요청 제한 | 잠시 기다린 뒤 재시도 |
| 로그인·연령·비공개 제한 | 브라우저에서 공개 접근 가능한지 확인. 쿠키 자동 수집·인증 우회는 지원하지 않음 |
| Whisper 설치 실패 | Python 3.12와 인터넷 확인, Install-Whisper.command 재실행, 상세 진행 기록 확인 |
| 폴더 선택 창이 안 보임 | 다른 창 뒤의 macOS 폴더 선택 창 확인 또는 절대 경로 입력 |
| 폴더 접근 실패 | 쓰기 가능한 폴더 지정, macOS의 터미널 파일 접근 권한 확인 |
| 메모리 부족·STT 느림 | small로 변경, 다른 앱을 닫고 짧은 영상부터 시도 |

## 사용한 오픈소스와 라이선스

모두 무료 오픈소스이며 이 앱에서 사용하는 처리는 로컬입니다. 설치한 실행 파일·휠·모델의 실제 버전 및 동봉 라이선스가 기준입니다. 이 저장소는 외부 바이너리나 모델을 재배포하지 않습니다.

| 구성 요소 | 역할 | 라이선스 / 출처 |
| --- | --- | --- |
| Python | 기본 서버·작업 제어 | [PSF License](https://docs.python.org/3/license.html) |
| yt-dlp | YouTube 정보·자막·음성 취득 | 소스 [Unlicense](https://github.com/yt-dlp/yt-dlp/blob/master/LICENSE), 배포 바이너리는 포함된 구성의 라이선스도 적용 |
| ffmpeg / ffprobe | MP3 변환·오디오 구간 생성·길이 확인 | [LGPL-2.1-or-later / 옵션에 따라 GPL](https://ffmpeg.org/legal.html). 현재 Mac 빌드는 enable-gpl, enable-version3 |
| Deno | yt-dlp JavaScript challenge 실행 | [MIT](https://github.com/denoland/deno/blob/main/LICENSE.md) |
| yt-dlp-ejs | yt-dlp YouTube challenge solver | [Unlicense](https://github.com/yt-dlp/ejs/blob/master/LICENSE) |
| mlx-whisper / MLX | Apple Silicon STT (선택) | [MIT](https://github.com/ml-explore/mlx-examples/blob/main/LICENSE), [MLX MIT](https://github.com/ml-explore/mlx/blob/main/LICENSE) |
| faster-whisper / CTranslate2 | CPU STT (선택) | [MIT](https://github.com/SYSTRAN/faster-whisper/blob/master/LICENSE), [CTranslate2 MIT](https://github.com/OpenNMT/CTranslate2/blob/master/LICENSE) |
| OpenAI Whisper | 원본 모델·토크나이저 | [MIT, 코드 및 가중치](https://github.com/openai/whisper#license) |
| Hugging Face Hub | 공개 모델 다운로드·캐시 (선택) | [Apache-2.0](https://github.com/huggingface/huggingface_hub/blob/main/LICENSE) |

선택 패키지에는 NumPy, PyTorch, PyAV 등 엔진별 추가 의존성이 설치될 수 있으며 각 패키지의 라이선스가 적용됩니다. 실제 설치 목록은 `.venv-stt/bin/python -m pip list`로 확인할 수 있습니다. 후보만 비교한 FastAPI, Flask, youtube-transcript-api, whisper.cpp는 앱 실행 의존성에 포함하지 않았습니다.

## 프로젝트 문서

- [PLAN.md](docs/PLAN.md): 현재 기획과 완료 조건
- [TASKS.md](docs/TASKS.md): 진행 상태와 실제 검증 결과
- [DECISIONS.md](docs/DECISIONS.md): 선택한 기술과 근거
- [QA.md](docs/QA.md): 수동 검증 절차
- [AGENTS.md](AGENTS.md): 프로젝트 작업 지침
