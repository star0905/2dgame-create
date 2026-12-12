# Windows 배포판 만들기

대상은 Windows 64비트입니다. 받는 사람은 Python 설치 없이 ZIP의 압축을 모두 풀고
`CrimeGame/CrimeGame.exe`를 실행합니다. `_internal` 폴더와 실행파일은 함께 보관합니다.

## GitHub에서 자동 제작

1. 저장소의 **Actions → Windows portable build**를 엽니다.
2. 최신 `main`의 실행이 성공했는지 확인합니다. 필요하면 **Run workflow**를 누릅니다.
3. 해당 실행의 **Artifacts → CrimeGame-Windows-x64**를 다운로드합니다.
4. 다운로드한 아티팩트 안의 `CrimeGame-Windows-x64.zip`을 플레이어에게 전달합니다.

Python 코드·에셋·설정·빌드 설정을 main에 반영하면 다시 제작합니다.
자동 빌드는 Windows에서 실제 exe를 실행한 검사를 통과해야 ZIP을 업로드합니다.
아티팩트는 30일간 보관하므로 필요한 ZIP은 따로 내려받아 보관하세요.

## 내 Windows PC에서 제작

1. **64비트 Python 3.12**를 설치합니다. Python Launcher(`py`)도 함께 설치합니다.
2. GitHub에서 프로젝트 전체를 다운로드하고 압축을 풉니다.
3. 프로젝트 최상위의 `build_windows.bat`를 더블클릭합니다. 최초 제작 시 인터넷이 필요합니다.
4. 완료 후 `dist/CrimeGame-Windows-x64.zip`을 전달합니다.

스크립트가 프로젝트의 `.venv-build`에 빌드 전용 환경을 만들고 `requirements-build.txt`의
검증된 버전을 설치합니다. 게임 제작에 쓰던 다른 Python 환경을 바꾸지 않습니다.
명령줄로 직접 실행할 때는 다음과 같습니다.

```bat
py -3.12 -m venv .venv-build
.venv-build\Scripts\python.exe -m pip install -r requirements-build.txt
.venv-build\Scripts\python.exe tools\build_distribution.py
```

## 포함 항목과 검사

- 게임 실행 환경, SDL2·이미지·오디오·글꼴 라이브러리
- `assets` 전체: 이미지, 한글 글꼴, 잔잔한/긴박한 음악과 원래 라이선스
- `data` 전체: 대사, 월·일 단서, NPC 배치, 난이도 설정
- `사용법.txt`, 제작 커밋·라이브러리 버전이 담긴 `BUILD_INFO.json`, 외부 라이브러리 라이선스

실행파일 제작 후 원본 프로젝트와 다른 임시 작업 폴더에서 실행해 타이틀·도입부·9개 방,
한글 글꼴, 두 음악, 현장 조사, 금고 키패드, 카메라 선택창과 임시 저장을 검사합니다.
검사는 개발자나 플레이어의 실제 누적 기록에 영향을 주지 않습니다.
통과 결과는 `dist/smoke-test.json`, ZIP의 SHA-256은 `.zip.sha256`에 남습니다.

이는 그래픽·리소스·저장 기능의 자동 실행 검사입니다. 친구에게 전달하기 전 실제 Windows에서
키보드·마우스로 한 번 플레이해 화면·소리·엔딩도 확인하세요.

## 오류가 나면

실행 오류 기록은 `%LOCALAPPDATA%/CrimeGame/launch.log`에 남습니다.
제작자에게 해당 파일, `BUILD_INFO.json`과 어떤 동작에서 오류가 났는지 전달하면 됩니다.
누적 기록은 `%LOCALAPPDATA%/CrimeGame/player_records.json`에 별도로 저장됩니다.
ZIP에는 플레이어의 저장 기록을 포함하지 않습니다.

Windows exe는 Windows에서 제작해야 합니다. Linux에서 같은 스크립트를 돌리면 검증용
Linux 배포본이 만들어지며 Windows exe가 생기지 않습니다.
