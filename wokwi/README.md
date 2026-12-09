# Wokwi 시뮬레이터 버전

실물 아두이노와 회로가 없어도 **같은 펌웨어(`src/main.cpp`)와 같은 파이썬 분류기**로 전체 흐름을 돌려 보는 버전입니다.
펌웨어 코드는 한 줄도 바꾸지 않았고, 회로만 Wokwi로 옮겼습니다.

```
┌──────────── Wokwi (VS Code) ─────────────┐        TCP 4000 (RFC2217)       ┌──────── PC 파이썬 ────────┐
│ Arduino Uno + src/main.cpp (firmware.hex)│  ── "DETECT" / "CLEAR" ──────▶  │ classifier.py             │
│ 슬라이드 스위치(D2) = E18-D80NK 대신       │  ◀── "cup_ok" 등 라벨 한 줄 ──   │ 웹캠 또는 --images 사진    │
│ LED 9개 (D3~D13)                          │                                 │ + YOLO(best.pt) + CSV 기록 │
└──────────────────────────────────────────┘                                 └───────────────────────────┘
```

## 파일

| 파일 | 내용 |
|---|---|
| `diagram.json` | 회로도. 우노 + LED 9개(220Ω) + 슬라이드 스위치 |
| `wokwi.toml` | 펌웨어 위치(`../.pio/build/uno/firmware.hex`)와 시리얼 TCP 포트(`rfc2217ServerPort = 4000`) |
| `../run_wokwi.bat` | 분류기를 `--port rfc2217://localhost:4000` 으로 실행 |

## 실물 회로와의 차이

| 실물 | Wokwi | 비고 |
|---|---|---|
| E18-D80NK 적외선 센서 (D2, 물체 있으면 LOW) | 슬라이드 스위치 `sensor` | 공통핀(2) → D2, 3번핀 → GND. **오른쪽으로 밀면 물체 있음(LOW)**, 왼쪽이면 물체 없음(풀업 HIGH). 펌웨어의 `INPUT_PULLUP` + LOW=감지 로직이 그대로 동작 |
| USB 시리얼 (COM 포트) | RFC2217 TCP 서버 `localhost:4000` | 파이썬은 `serial.serial_for_url()` 로 둘 다 연다 |
| 포트를 열면 우노가 리셋됨 | 리셋 없음 | 시뮬레이션 시작 직후의 `READY` 는 파이썬이 접속하기 전이라 안 보일 수 있음 (정상) |
| 웹캠 + 실제 물체 | 웹캠, 또는 `--images` 로 사진 폴더 | 물체가 없으면 학습 검증 사진으로 대신 |

LED 핀 (`src/main.cpp` 와 동일)

| 핀 | LED | 핀 | LED |
|---|---|---|---|
| D13 | PRESENT (물체 있음, 노랑) | D12 | ABSENT (물체 없음, 흰색) |
| D10 | CUP OK (초록) | D9 | CUP NG (빨강) |
| D7 | ERASER OK (초록) | D6 | ERASER NG (빨강) |
| D4 | SNACK OK (초록) | D3 | SNACK NG (빨강) |
| D11 | UNKNOWN (주황, 판정불가/5초 응답 없음) | D2 | 센서(스위치) 입력 |

## 실행 순서

준비물: VS Code + **Wokwi Simulator** 확장 + **PlatformIO IDE** 확장 (둘 다 이 PC에 설치되어 있음). Wokwi 확장은 처음 한 번 라이선스(무료) 활성화가 필요합니다.

1. **펌웨어 빌드** — VS Code에서 프로젝트 폴더를 열고 PlatformIO `Build` (또는 터미널에서 아래 명령)
   ```powershell
   & "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -e uno
   ```
2. **설정 파일 선택** — `F1` → `Wokwi: Select Config File` → `wokwi/wokwi.toml`
   (wokwi.toml 이 프로젝트 최상위가 아니라 `wokwi/` 폴더에 있어서 한 번 골라 줘야 함)
3. **시뮬레이션 시작** — `F1` → `Wokwi: Start Simulator`. 회로가 뜨고 흰색 ABSENT LED가 켜지면 정상
4. **분류기 실행** — 시뮬레이션을 켜 둔 채로
   ```powershell
   .\run_wokwi.bat
   ```
   웹캠/실물이 없으면 검증 사진으로:
   ```powershell
   .\run_wokwi.bat --images training_model\yolo_dataset\images\val
   ```
   (카메라 창에서 `n` / `p` 로 다음/이전 사진, `q` 로 종료)
5. **동작 확인**
   1. Wokwi 화면에서 스위치를 **오른쪽**으로 → 0.3초 뒤 PRESENT LED, 파이썬 콘솔에 `[아두이노] DETECT`
   2. 파이썬이 판정 → `[결과] cup_ok 정상 (0.91) -> 아두이노 cup_ok` → Wokwi의 해당 LED 점등, 콘솔에 `[아두이노] RESULT cup_ok`
   3. 스위치를 **왼쪽**으로 → 0.8초 뒤 ABSENT LED, 결과 LED 소등, `[아두이노] CLEAR`
   4. `n` 으로 다른 사진을 고르고 1~3 반복
   5. 파이썬을 끄면 → `[집계] 정상 N개, 불량 N개, 판정불가 N개` 출력, `python/logs/judgments_*.csv` 확인
   6. 파이썬을 끈 상태로 스위치를 오른쪽으로 → 5초 뒤 UNKNOWN LED (응답 타임아웃)

## 파이썬 없이 펌웨어만 확인하기 (wokwi.com 웹)

1. https://wokwi.com 에서 새 Arduino Uno 프로젝트
2. `diagram.json` 탭에 이 폴더의 `diagram.json` 내용을 붙여넣기
3. `sketch.ino` 에 `src/main.cpp` 내용을 붙여넣기
4. 실행 후 스위치를 오른쪽으로 → 시리얼 모니터에 `DETECT` → 입력창에 `snack_ng` 입력 후 Enter → SNACK NG LED 점등
   (사람이 PC 역할을 대신하는 것. 시리얼 모니터 줄바꿈 설정이 LF 또는 Both NL & CR 이어야 함)

## 문제 해결

| 증상 | 확인할 것 |
|---|---|
| `[오류] rfc2217://localhost:4000 를 열 수 없습니다 ... 연결을 거부` | Wokwi 시뮬레이션이 실행 중인지, 2번에서 `wokwi/wokwi.toml` 을 골랐는지 |
| 시뮬레이터가 펌웨어를 못 찾음 | 1번 빌드를 했는지 (`.pio/build/uno/firmware.hex` 존재) |
| DETECT 후 바로 UNKNOWN | 판정이 5초를 넘김 → `--frames 3` 으로 빠르게 |
| 스위치를 움직여도 반응 없음 | 펌웨어 디바운스: 물체 있음 0.3초, 없음 0.8초 동안 유지되어야 바뀜 |
