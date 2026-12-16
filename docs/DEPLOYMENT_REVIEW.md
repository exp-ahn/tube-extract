# 로컬 앱과 GitHub Pages·공개 서버 비교

검토일: 2026-12-16 · 상태: 권고안, 배포 작업 미수행

## 판단

현재 제품은 **GitHub에서 코드 배포 + 사용자의 Mac에서 실제 추출**을 유지하는 것을 권고한다. GitHub Pages는 필요할 때 소개·설치 안내·스크린샷·FAQ·Releases 링크를 제공하는 정적 사이트로 추가한다. 현재 단계에서는 별도의 공개 추출 서버를 운영하지 않는다.

GitHub 저장소 공개와 앱의 서버 운영은 독립된 선택이다. macOS 로컬 도구를 배포하기 위해 공개 처리 서버를 함께 열 필요는 없다.

## Pages가 할 수 있는 일

GitHub Pages는 HTML/CSS/JavaScript를 제공하는 정적 호스팅이다. 현재 앱의 Python 서버·yt-dlp·ffmpeg·Python Whisper worker를 실행하는 호스트가 아니다. 화면 파일만 올리면 기존 /api 요청을 처리하는 서버가 없으므로 실제 추출 기능은 동작하지 않는다. [Pages 개요](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages), [Python 등 서버 언어 미지원](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site)

브라우저 전용 엔진으로 새로 구현하는 가능성과 현재 Python 앱을 그대로 Pages에 올리는 것은 구분한다. 이번 검토는 현재 구현을 기준으로 한다.

## 비교

| 항목 | 현재 로컬 앱 | Pages 안내 사이트 + 로컬 앱 | 별도 공개 처리 서버 |
| --- | --- | --- | --- |
| 처음 사용 | 도구 설치 필요 | 안내·다운로드 접근 개선, 설치는 필요 | 브라우저 접속만으로 사용하도록 만들 수 있음 |
| 실제 추출·STT | 사용자 Mac | 사용자 Mac | 운영자 서버 |
| 서버 운영 부담 | 없음 | 정적 안내 사이트 관리 | 연산·저장·트래픽·장애·업데이트 관리 |
| 데이터 처리 | URL·오디오·결과를 Mac에서 처리 | 앱 사용은 동일 | 운영자 서버가 URL·오디오·결과를 처리 |
| 처리 자원 | 각 사용자의 CPU/GPU | 동일 | 동시 작업을 위한 공유 자원·대기열 필요 |
| 현재 코드와의 차이 | 현 구조 | 안내 사이트 별도 작성 | 다중 사용자 서비스 설계 필요 |
| 현 단계 권고 | 유지 | 필요 시 추가 | 보류 |

로컬 실행에도 YouTube 접근과 최초 패키지·모델 다운로드에는 인터넷이 필요하다. 완전 오프라인 도구라는 의미는 아니다. 공개 서버가 항상 더 빠르거나 추출 안정성이 더 높다고 보장할 수 없다.

## 코드에서 확인한 전환 비용

- launch.py는 127.0.0.1에 바인딩한다. server.py는 해당 로컬 Host·Origin만 허용한다.
- 앱 연결 키와 작업 기록은 한 사용자·한 서버 프로세스 기준이다. jobs.py는 한 번에 한 작업만 허용한다.
- Finder 열기·네이티브 폴더 선택은 서버를 실행하는 Mac에 적용된다. 원격 사용자의 Finder나 저장 경로로 그대로 옮길 수 없다.
- Whisper 설치와 앱 종료 API는 로컬 소유자를 위한 기능이다. 공개 서비스에서는 노출 범위를 다시 설계해야 한다.
- 공개 서비스에는 사용자 인증·작업 소유권·다운로드 권한, 작업별 격리, 영상 길이/동시성/저장 용량 제한, 결과 삭제 정책, 서버 자원 관리가 필요하다. 단순히 바인딩 주소를 바꾸어 배포할 구조가 아니다.

한 서버로 요청을 모으면 IP 단위 제한도 운영상 고려해야 한다. yt-dlp FAQ는 과도한 요청에 따른 IP 차단을 설명하며, youtube-transcript-api도 클라우드 IP 차단 사례를 명시한다. 후자는 다른 도구의 근거이므로 이 앱의 실패율로 일반화하지 않는다. [yt-dlp FAQ](https://github.com/yt-dlp/yt-dlp/wiki/FAQ#http-error-429-too-many-requests-or-402-payment-required), [자막 API의 클라우드 IP 설명](https://github.com/jdepoix/youtube-transcript-api#working-around-ip-bans-requestblocked-or-ipblocked-exception)

## 권장 순서와 재검토 조건

1. 현재 설치·실행 흐름을 일반 Mac에서 검증하고 저장소로 배포한다.
2. 방문자가 제품을 쉽게 이해하도록 Pages 소개·설치 안내 사이트를 필요 시 만든다. 실제 추출 버튼과 안내·예시 화면을 혼동시키지 않는다.
3. 설치 부담을 줄이는 다음 개선으로 Mac 앱 패키징을 검토한다.
4. 설치 없는 사용이 핵심 요구가 되고, Mac 외 기기 지원·운영 예산·사용자 수·데이터 처리 정책이 정해지면 별도 서버형 제품을 다시 평가한다.

이 문서는 검토 결과이며 Pages 생성이나 공개 서버 배포의 실행 승인을 의미하지 않는다. 코드·배포 설정은 변경하지 않았다.
