# 학습 모델 (best.pt)

`classifier.py` 가 쓰는 모델은 이 폴더의 **`best.pt`** (YOLO11s 물체 탐지, ultralytics) 입니다.
학습 과정 전체는 `training_model/` 에 있습니다.

## 모델 정보

| 항목 | 값 |
|---|---|
| 원본 | `training_model/runs/train_v2/weights/best.pt` |
| 베이스 | `yolo11s.pt` (사전학습 가중치에서 미세조정) |
| 작업 | detect (박스 + 클래스) |
| 입력 | 640×480 흑백 사진, `imgsz=640` |
| 데이터 | train 242장 / val 60장 (`training_model/yolo_dataset`, `capture.py` 로 촬영) |
| 학습 | 100 epoch, batch 16, patience 30, 증강: 밝기(hsv_v 0.4)·회전 15°·이동·크기·좌우/상하 뒤집기·mosaic, 색상·채도 증강 없음 |
| 검증 성능 (val) | best.pt = epoch 95: mAP50 1.000, mAP50-95 0.973, precision 0.993, recall 1.000 (`results.csv`) |

### 클래스 (번호 = 학습 데이터 `data.yaml` 순서)

| 번호 | 클래스 | 과제 표기 | 아두이노 LED (`src/main.cpp`) |
|---|---|---|---|
| 0 | `cup_ok` | A_ok | D10 |
| 1 | `cup_ng` | A_ng | D9 |
| 2 | `eraser_ok` | B_ok | D7 |
| 3 | `eraser_ng` | B_ng | D6 |
| 4 | `snack_ok` | C_ok | D4 |
| 5 | `snack_ng` | C_ng | D3 |
| — | `unknown` (아무것도 검출 안 됨) | 판정 불가 | D11 |

아두이노에는 클래스 **이름**(라벨 문자열)을 보내므로, 이름이 펌웨어의 `LABELS[]` 표와 정확히 같아야 합니다
(`tests/test_logic.py` 가 확인). 번호는 판정 기록 CSV 의 `class_no` 에만 쓰입니다.

## 분류기가 모델을 쓰는 방식

1. **입력 맞추기** (`inspection/camera.py`): 카메라를 640×480으로 요청하고, 다른 해상도면 `capture.py` 와 똑같이
   가운데를 4:3으로 잘라 640×480으로 줄입니다. 학습 카메라가 흑백이므로 흑백으로 바꿔 넣습니다.
2. **한 장 판정** (`inspection/model.py`): 신뢰도 `threshold` 이상인 박스 중 **가장 신뢰도 높은 박스 하나**의 클래스.
   박스가 없으면 '표 없음'.
3. **최종 판정** (`inspection/voting.py`): 5장 중 가장 많이 나온 클래스. 5장 모두 검출이 없으면 판정불가(`unknown`).

## 판정 임계값 0.4 를 고른 이유

`training_model/threshold_sweep.py` 로 사진마다 최고 신뢰도 박스를 보고 임계값별 결과를 셌습니다.

| 측정값 | val 60장 | train 242장 |
|---|---|---|
| 정답 박스 신뢰도 중앙값 | 0.886 | 0.890 |
| 정답 박스 신뢰도 최저 (못 찾은 사진 제외) | 0.842 | **0.549** |
| 정답이 아닌 클래스 박스 최고 신뢰도 | 0.219 | **0.335** |

| threshold | val 정답 / 오분류 / 판정불가 | train 정답 / 오분류 / 판정불가 |
|---|---|---|
| 0.10 | 58 / 0 / 2 | 235 / **1** / 6 |
| 0.25 (ultralytics 기본, 노트북 혼동행렬 기준) | 58 / 0 / 2 | 235 / 0 / 7 |
| **0.40 (기본값)** | 58 / 0 / 2 | 235 / 0 / 7 |
| 0.50 (이전 기본값) | 58 / 0 / 2 | 235 / 0 / 7 |
| 0.60 | 58 / 0 / 2 | 233 / 0 / **9** |

- 0.335(오답 박스 최고)보다 높고 0.549(정답 박스 최저)보다 낮으면 결과가 똑같이 가장 좋습니다. **0.4는 이 구간의 가운데쯤**입니다.
- 실제 카메라는 조명·위치가 학습 사진과 달라 신뢰도가 조금 낮게 나오기 쉬우므로, 구간 위쪽(0.5)보다 아래쪽에 여유를 두었습니다.
  동시에 오답 박스(0.335)와도 거리를 두어 물체 일부만 보일 때 엉뚱한 클래스가 뽑히는 것을 막습니다.
- 어느 임계값에서도 남는 판정불가(val 2장: `eraser_ok_10`, `snack_ok_10`)는 모델이 박스를 아예 못 찾은 사진이라 임계값으로는 해결되지 않습니다
  (학습 데이터 보강 대상).
- YOLO 추론 자체에도 같은 값(`conf=threshold`)을 넘기므로, 화면에 그려지는 박스 = 판정에 쓰는 박스입니다.

현장 카메라에서 판정불가(unknown)가 너무 많으면 `--threshold 0.3`, 오판이 보이면 `--threshold 0.5` 로 조절해 보세요.

## 모델을 다시 학습했다면

1. `training_model/model_train_with_argumentation.ipynb` 로 학습 → `runs/<이름>/weights/best.pt`
2. 이 폴더에 `best.pt` 로 복사 (`*.pt` 가 여러 개면 **가장 최근 수정된 파일**을 씁니다)
3. 임계값 다시 측정 → 결과를 보고 `python/inspection/config.py` 의 `DEFAULT_THRESHOLD` 수정
   ```powershell
   py training_model\threshold_sweep.py
   ```
4. 정확도 확인
   ```powershell
   cd python; py -m unittest tests.test_model_integration -v
   ```
5. 학습 사진 해상도나 흑백/컬러가 바뀌었다면 `config.py` 의 `FRAME_W`, `FRAME_H`, `IMGSZ`, `GRAYSCALE` 도 맞추기

## (참고) YOLO 대신 Teachable Machine 모델

`*.pt` 가 없으면 `model.tflite`(또는 `model.onnx`) + `labels.txt` 를 OpenCV DNN으로 읽는 예비 경로가 남아 있습니다.
현재 프로젝트는 쓰지 않습니다. 이 경우 `threshold` 는 박스 신뢰도가 아니라 분류 확률에 적용되므로 따로 측정해야 합니다.
