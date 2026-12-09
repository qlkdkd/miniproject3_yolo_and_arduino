# 분류기(classifier.py) 구조 설명

예전에는 `classifier.py` 한 파일에 모델·카메라·화면·시리얼·메인 루프가 모두 들어 있었습니다.
지금은 **기능별 모듈 8개(`inspection/` 패키지)** 로 나뉘어 있고, `classifier.py` 는 명령행 인자를 읽고 모듈들을 조립하는 **진입점**만 남았습니다.

실행: `run.bat`, `py python\classifier.py --port COM4`, `--test` (아두이노 없이)

- 아두이노 코드와 회로는 팀원이 만든 **`src/main.cpp`** 를 그대로 씁니다 (과제 문서와 일부러 다르게 설계됨). 파이썬은 이 펌웨어의 통신 방식에 맞춥니다.
- 파이썬 쪽은 과제 문서의 요구사항 중 펌웨어와 상관없는 부분(판정 기록 CSV, 종료 시 집계, 대기 중 판정 안 함 등)을 따릅니다 (7절).

---

## 1. 전체 시스템 한눈에 보기

```
 [E18 광센서] ──D2──▶ ┌──────────────┐   "DETECT\n" / "CLEAR\n"     ┌───────────────────────────┐
                      │ Arduino Uno  │ ─────────────────────────▶   │ PC: python/classifier.py   │
 [LED 9개] ◀─D3~D13── │ src/main.cpp │ ◀─────────────────────────   │  웹캠 → YOLO → 라벨 결정    │
                      └──────────────┘   "cup_ok\n" 등 라벨 한 줄      │  → CSV 기록                │
                                                                     └───────────────────────────┘
                              9600bps 시리얼 (실물: COM 포트 / Wokwi: rfc2217://localhost:4000)
```

| 단계 | 아두이노 (`src/main.cpp`) | 파이썬 |
|---|---|---|
| 대기 | ABSENT LED(D12) 켜짐 | 카메라 화면만 표시, **판정(추론) 안 함** |
| 감지 | 물체가 0.3초 이상 감지되면 PRESENT LED(D13) ON, D12 OFF, `DETECT` 전송 | — |
| 판정 | — | `DETECT` 받았을 때만 0.3초 뒤 프레임 5장 판정 |
| 결과 전송 | — | 라벨 한 줄 전송 (아무것도 검출 안 되면 `unknown`), **CSV 한 줄 기록** |
| 표시 | 라벨에 해당하는 LED 하나 켜고 `RESULT <label>` 회신 | 화면에 `eraser_ng 불량 (0.88)` |
| 초기화 | 물체가 0.8초 이상 없으면 결과 LED 끄고 D12 ON, `CLEAR` 전송 | 화면을 `waiting...` 으로 |
| 종료 | — | q / 창 닫기 / Ctrl+C → **정상·불량 개수 출력** |

아두이노는 `DETECT` 후 5초 안에 답이 없거나 모르는 라벨을 받으면 UNKNOWN LED(D11)를 켭니다.

### 라벨과 LED (`src/main.cpp` 의 `LABELS[]`)

| CSV 번호 (data.yaml 순서) | 라벨 | 판정 | LED |
|---|---|---|---|
| 0 | `cup_ok` | 정상 | D10 |
| 1 | `cup_ng` | 불량 | D9 |
| 2 | `eraser_ok` | 정상 | D7 |
| 3 | `eraser_ng` | 불량 | D6 |
| 4 | `snack_ok` | 정상 | D4 |
| 5 | `snack_ng` | 불량 | D3 |
| - | `unknown` | 판정불가 | D11 |
| | (물체 있음 / 없음) | | D13 / D12 |

## 2. 폴더 구성

```
src/main.cpp                 아두이노 코드 (팀원 작성, PlatformIO 로 빌드)
python/
├── classifier.py            진입점: 인자 파싱 → 카메라 → 모델 → CSV 기록 시작 → 실행 모드 → 종료 시 집계 출력
├── inspection/
│   ├── config.py            상수: 라벨 목록(data.yaml 순서), 메시지, 학습 모델 기준값, class_number()/verdict()
│   ├── model.py             모델 로딩 + 사진 한 장 추론
│   ├── voting.py            여러 프레임 결과 → 최종 라벨 (없으면 unknown)
│   ├── camera.py            웹캠 / 사진 폴더 가짜 카메라, 학습 사진 모양(640×480 흑백)으로 맞추기
│   ├── display.py           OpenCV 창, 상태 글자, 결과 색
│   ├── serial_link.py       포트 찾기·열기, 줄 단위 수신, 라벨 인코딩
│   ├── recorder.py          판정 기록 CSV + 정상·불량 집계
│   └── runner.py            메인 루프 2종 (테스트 모드 / 시리얼 모드)
├── tests/
│   ├── fakes.py             가짜 카메라·모델·시리얼
│   ├── test_logic.py        하드웨어 없이 도는 단위 테스트 27개
│   └── test_model_integration.py   실제 best.pt + 검증 사진 60장 정확도 테스트
├── logs/                    판정 기록 CSV (실행할 때마다 judgments_날짜_시간.csv)
└── model/best.pt            학습된 YOLO 모델 (model/README.md)
```

## 3. 모듈 의존 관계

화살표는 "가져다 쓴다(import)" 입니다. 아래쪽 모듈일수록 다른 모듈을 모르므로 따로 테스트하기 쉽습니다.

```
                          classifier.py  (진입점)
        ┌──────────┬──────────┬───┴──────┬───────────┬──────────────┐
        ▼          ▼          ▼          ▼           ▼              ▼
    camera.py   model.py  recorder.py  runner.py  display.py  serial_link.py
        │          │          │      ┌───┼───────────┐  │              │
        │          │          │      ▼   ▼           ▼  │              │
        │          │          │ voting.py display.py serial_link.py    │
        │          │          │      │                  │              │
        └──────────┴──────────┴──────┴────────┬─────────┴──────────────┘
                                              ▼
                                          config.py
```

| 모듈 | 하는 일 | 주요 함수/클래스 |
|---|---|---|
| `config.py` | 모든 상수 + 변환 | `CLASSES`, `class_number(label)` → 0~5/None, `verdict(label)` → 정상/불량/판정불가 |
| `model.py` | 모델 파일을 찾아 로딩, 한 장 추론 | `Model(model_dir, conf).predict(frame)` → `(label, conf, 박스 그린 프레임)` |
| `voting.py` | 여러 장 결과를 하나로 | `vote(predictions, n, th)` (순수 함수), `classify(model, cap, n, th)` |
| `camera.py` | 영상 입력 | `open_camera(index)`, `ImageFolderCamera(folder)`, `to_training_shape(frame)` |
| `display.py` | 화면 출력 | `open_window`, `draw`, `show_result`, `show_for`, `poll_key`, `result_color` |
| `serial_link.py` | 아두이노와 바이트 주고받기 | `find_arduino_port`, `open_serial`, `LineBuffer`, `read_lines`, `encode_result` |
| `recorder.py` | 판정 기록 | `ResultLog(path).record(label, conf)`, `summary()`, `close()` |
| `runner.py` | 메인 루프 | `run_test`, `run_serial`, `SerialController.handle(msg)`, `judge()` |

## 4. 실행 흐름

### 4-1. 시작과 종료 (`classifier.py: main`)

```
인자 파싱
  └─ --test 가 아니고 --port 도 없으면 → find_arduino_port() 로 CH340/Arduino 포트 자동 선택
카메라 열기   open_camera(--camera) 또는 ImageFolderCamera(--images)
              (read() 할 때마다 capture.py 와 같게 4:3 가운데 자르기 → 640×480 → 흑백)
창 띄우기     "loading model..." 표시 (모델 로딩 몇 초 동안 빈 화면 방지)
모델 로딩     Model(--model-dir, conf=--threshold)
CSV 기록 시작 ResultLog(--csv 또는 python/logs/judgments_YYYYMMDD_HHMMSS.csv)
실행 모드     --test → run_test   /   그 외 → run_serial
종료          카메라 해제, 창 닫기, log.close() → "[집계] 정상 N개, 불량 N개, 판정불가 N개" 출력
              (q, 창 닫기, Ctrl+C, 오류 모두 finally 로 실행)
```

### 4-2. 모델 로딩과 추론 (`model.py`)

| 우선순위 | 파일 | `kind` | `predict` 동작 |
|---|---|---|---|
| 1 | `*.pt` (가장 최근 수정본) | `yolo-detect` | `conf=threshold` 이상 박스 중 **신뢰도 최고 박스**의 클래스. 없으면 `(None, 0.0)` |
| 1 | `*.pt` (classify 모델) | `yolo-classify` | top-1 클래스와 확률 |
| 2 | `model.tflite` / `model.onnx` + `labels.txt` | `dnn` | 예비 경로 (현재 미사용) |

현재 `model/best.pt` 는 YOLO detect 모델입니다. 로딩 직후 한 번 워밍업 추론을 하고,
6개 라벨 중 모델에 없는 것이 있으면 경고합니다. 모델 상세와 임계값 0.4 근거는 `model/README.md`.

### 4-3. 판정 (`voting.py`)

`classify()` 는 `DETECT` 를 받았을 때만 호출됩니다. 카메라 버퍼에 쌓인 오래된 프레임 5장을 버린 뒤(물체가 놓이기 전 화면 제거)
`--frames`(5)장을 읽어 `model.predict` 하고 `vote()` 에 넘깁니다.

`vote()` 규칙 (과제 요구사항: 6클래스 중 하나로 판정, 아무것도 검출되지 않을 때만 판정불가):

1. 박스가 없거나, 신뢰도가 `--threshold` 미만이거나, 6클래스 밖인 프레임은 버림
2. 남은 프레임이 **하나도 없으면** `unknown`
3. 있으면 **가장 많이 나온 라벨**, 동률이면 평균 신뢰도가 높은 쪽

예) `cup_ok ×3, cup_ng ×2` → `cup_ok` / `없음 ×4, snack_ng ×1` → `snack_ng` / `없음 ×5` → `unknown`

### 4-4. 시리얼 모드 메인 루프 (`runner.py: run_serial`)

```
open_serial(--port)              COM4 와 rfc2217://... 둘 다 serial_for_url 로 연다 (timeout=0: 기다리지 않음)
show_for(2초)                    포트를 연 뒤 2초 기다린 다음 통신 시작 (포트를 열면 우노가 리셋됨)
반복:
  ① 카메라 1프레임 읽기 → 상태 글자와 함께 표시 (추론 안 함. --live 를 켰을 때만 탐지 박스)
  ② 마지막 판정 프레임을 "last result" 창에 표시
  ③ 키 확인: q 또는 창 닫기 → 종료 / (사진 모드) n·p → 사진 넘기기
  ④ read_lines: 도착한 바이트를 LineBuffer 에 쌓고 '\n' 으로 끝난 줄만 꺼냄
  ⑤ 줄마다 SerialController.handle(msg)
        "DETECT" → delay 대기 → classify → 라벨 전송 → CSV 기록 → 화면 "eraser_ng 불량 (0.88)"
        "CLEAR"  → 화면 "waiting..."
        READY, RESULT ... → 콘솔 출력만
```

루프가 한 스레드에서 돌기 때문에 판정하는 동안(약 0.5~2초)은 화면이 멈춥니다.
아두이노는 5초까지 기다리므로 문제없지만, 5초를 넘기면 아두이노가 먼저 UNKNOWN LED를 켭니다 (`--frames 3` 으로 완화).

`--test` 모드(`run_test`)는 ④⑤ 대신 **스페이스바**가 `DETECT` 역할을 하고, 판정은 똑같이 CSV에 기록됩니다.

### 4-5. 판정 기록 (`recorder.py`)

```csv
time,class_no,class,verdict,confidence
2026-12-09 15:02:11,3,eraser_ng,불량,0.881
2026-12-09 15:02:40,0,cup_ok,정상,0.902
2026-12-09 15:03:05,-,unknown,판정불가,0.000
```

- `class_no` 는 data.yaml names 순서 번호입니다 (판정불가는 `-`).
- 판정할 때마다 한 줄 쓰고 바로 저장(flush)하므로 프로그램이 비정상 종료돼도 기록이 남습니다.
- 엑셀에서 한글이 깨지지 않도록 UTF-8 BOM 으로 저장합니다.
- 실행할 때마다 새 파일(`logs/judgments_날짜_시간.csv`). `--csv 경로` 를 주면 그 파일에 이어 씁니다.
- 종료 시 출력 예: `[집계] 정상 4개, 불량 3개, 판정불가 1개 (총 8회)`

### 4-6. 아두이노 펌웨어와의 약속 (`src/main.cpp`)

| 항목 | 값 | 어긋나면 |
|---|---|---|
| 통신 속도 | 9600bps | 글자 깨짐 |
| 줄 끝 | `\n` (아두이노는 `\r` 무시, 파이썬은 앞뒤 공백 제거) | 메시지 인식 불가 |
| 아두이노 → 파이썬 | `READY`, `DETECT`, `CLEAR`, `RESULT <label>` | — |
| 파이썬 → 아두이노 | 라벨 문자열 (`config.CLASSES` + `unknown` ↔ main.cpp `LABELS[]`, 테스트로 확인) | 아두이노가 모르는 라벨 → UNKNOWN LED |
| 라벨 길이 | 31자 이하 (`rxBuf[32]`) | 잘림 |
| 응답 제한 | DETECT 후 5초 (`RESULT_TIMEOUT_MS`) | UNKNOWN LED |
| 물체 없을 때 받은 라벨 | 무시 (`objectPresent` 검사) | — |

## 5. 검증 방법

하드웨어 없이 (python 폴더에서):

```powershell
py -m unittest tests.test_logic -v
```

| 테스트 | 확인 내용 |
|---|---|
| `TestClassNumbers` | `CLASSES` 가 data.yaml names 순서와 같음, 번호·정상/불량 변환 |
| `TestVote`, `TestClassify` | 검출 없으면 unknown, 한 장이라도 검출되면 그 클래스, 다수결·동률, 오래된 프레임 버림 |
| `TestSerialProtocol` | 조각난 바이트 줄 분리, 라벨 인코딩, **보낼 라벨이 main.cpp `LABELS[]` 에 모두 있는지**, 포트 자동 선택 |
| `TestResultLog` | CSV 열·값·한글, 이어 쓰기 시 헤더 한 번, 정상·불량 집계 |
| `TestSerialController` | DETECT → 라벨 회신 + 기록, READY/CLEAR/RESULT 에서는 판정 안 함, 무검출 → `unknown` |
| `TestPreprocess`, `TestLoadLabels`, `TestResultColor` | 640×480 흑백 변환, labels.txt 파싱, 화면 색 |

실제 모델로 (ultralytics 필요, 약 5초):

```powershell
py -m unittest tests.test_model_integration -v
```

검증 사진 60장을 가짜 카메라로 넣어 파일 이름의 정답과 비교합니다. 작성 시점 결과 **58/60 (96.7%)**,
틀린 2장(`eraser_ok_10`, `snack_ok_10`)은 오분류가 아니라 박스가 안 잡혀 `unknown` 이 된 경우입니다.

아두이노 코드 빌드:

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -e uno
```

아두이노까지 포함한 전체 흐름은 실물이 없으면 `wokwi/README.md` 의 Wokwi 버전으로 확인합니다.

## 6. 명령행 옵션

| 옵션 | 기본값 | 설명 |
|---|---|---|
| `--port` | 자동 탐색 | `COM4`, Wokwi는 `rfc2217://localhost:4000` |
| `--camera` | 1 | 웹캠 번호 |
| `--images DIR` | — | 웹캠 대신 사진 폴더 (`n`/`p` 로 넘김) |
| `--threshold` | 0.4 | 이보다 낮은 신뢰도 박스는 버림 (근거: `model/README.md`) |
| `--frames` | 5 | 판정에 쓸 프레임 수 |
| `--delay` | 0.3 | DETECT 후 촬영까지 대기(초) |
| `--model-dir` | `python/model` | 모델 폴더 |
| `--csv` | `python/logs/judgments_날짜_시간.csv` | 판정 기록 파일 |
| `--test` | — | 아두이노 없이 스페이스바로 판정 |
| `--live` | 꺼짐 | 대기 중에도 매 프레임 탐지 박스 표시 (디버그용, 요구사항상 기본 꺼짐) |

## 7. 과제 요구사항 대조 (파이썬 쪽)

| 요구사항 | 구현 위치 |
|---|---|
| 대기: 카메라 연결만, 판정 안 함 | `runner.show_frame` (`--live` 기본 꺼짐) |
| 판정: `DETECT` 받았을 때만 웹캠 + YOLO | `SerialController.handle` → `voting.classify` |
| 아무것도 검출되지 않을 때만 판정불가 | `voting.vote` |
| 기록: 판정마다 시간·클래스·정상/불량 CSV, 종료 시 개수 출력 | `recorder.ResultLog`, `classifier.main` finally |
| 포트 연 뒤 2초 대기 | `run_serial` (`PORT_OPEN_WAIT`) |

아두이노 쪽(LED 개수·핀·깜빡임, 결과를 번호 `0`~`5`/`X` 로 주고받기)은 과제 문서와 다르게 **팀원이 일부러 바꾼 설계**를 따릅니다.
그래서 파이썬도 번호 대신 라벨 문자열을 보냅니다.

## 8. 변경 이력

1. **기능별 분리**: 한 파일을 `inspection/` 모듈로 분리. 시리얼을 `serial_for_url` 로 열어 Wokwi `rfc2217://` 지원, `--images` 가짜 카메라 추가.
2. **학습 모델 기준 맞춤**: 임계값 0.5 → 0.4, YOLO 에 `conf`/`imgsz=640` 명시, 카메라 입력을 640×480 흑백으로 맞춤, `model/README.md` 재작성.
3. **과제 요구사항 (파이썬 쪽)**
   - **판정 기록 CSV + 종료 시 정상·불량 개수 출력** 추가 (`recorder.py`)
   - 대기 중 판정 안 함: 실시간 탐지 박스(`--no-live` 로 끄던 기능)를 기본 꺼짐 `--live` 로 바꿈
   - 판정 규칙: 과반 미만이면 판정불가 → **아무것도 검출되지 않을 때만 판정불가**
   - 통신(라벨 문자열)과 펌웨어 `src/main.cpp` 는 처음 받은 그대로
