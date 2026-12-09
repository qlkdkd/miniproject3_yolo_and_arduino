"""공용 상수: 경로, 클래스 번호, 통신 메시지, 기본 실행값.

아두이노(src/main.cpp)는 라벨 문자열을 받아 LABELS[] 표에서 LED 핀을 찾으므로
CLASSES 의 이름이 그 표와 정확히 같아야 한다. 번호는 data.yaml names 순서이며 CSV 기록에 쓴다.
"""

import os

# python/ 폴더 (이 파일의 한 단계 위)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE_DIR, "model") # 모델 경로
LOG_DIR = os.path.join(BASE_DIR, "logs") # 기록 경로

# 번호 = data.yaml names 순서 (0=A_ok 1=A_ng 2=B_ok 3=B_ng 4=C_ok 5=C_ng)
#   A = cup(컵)   B = eraser(지우개)   C = snack(과자)
CLASSES = ["cup_ok", "cup_ng", "eraser_ok", "eraser_ng", "snack_ok", "snack_ng"]
VALID_LABELS = set(CLASSES)
# 판정불가 (아두이노 D11 LED)
UNKNOWN = "unknown"

# 시리얼 통신 (모든 메시지는 한 줄 + '\n')
BAUDRATE = 9600
MSG_DETECT = "DETECT"   # 아두이노 -> PC : 물체 도착, 이때만 촬영·판정
MSG_CLEAR = "CLEAR"     # 아두이노 -> PC : 물체 빠짐
# PC -> 아두이노 : 라벨 한 줄 (cup_ok ... snack_ng, 판정불가는 unknown)
PORT_OPEN_WAIT = 2.0    # 포트를 연 뒤 통신 시작 전 대기(초)

# ---- 학습 모델(training_model/runs/train_v2, yolo11s) 기준 값 ----
# 학습 사진은 capture.py 로 찍은 640x480 흑백 사진 -> 분류할 때도 같은 모양으로 맞춘다
FRAME_W, FRAME_H = 640, 480
IMGSZ = 640          # 학습 imgsz
GRAYSCALE = True     # 흑백 카메라로 학습 (hsv_h/hsv_s 증강 끔)

# 판정 신뢰도 기준. 검증/학습 사진에서 측정 (training_model/threshold_sweep.py):
#   정답 박스 최저 신뢰도 0.549, 다른 클래스 박스 최고 신뢰도 0.335
#   -> 그 사이(0.34~0.54)면 오분류 0건, 가운데쯤인 0.4 사용
DEFAULT_THRESHOLD = 0.4

# 명령행 기본값
DEFAULT_CAMERA = 1
DEFAULT_FRAMES = 5
DEFAULT_DELAY = 0.3

# 분류 직전에 버리는 카메라 버퍼 프레임 수
STALE_FRAMES = 5


def class_number(label):
    """라벨 -> 클래스 번호(0~5), 판정불가면 None"""
    return CLASSES.index(label) if label in VALID_LABELS else None


def verdict(label):
    """라벨 -> '정상' / '불량' / '판정불가'  (번호 % 2: 0 정상, 1 불량)"""
    n = class_number(label)
    if n is None:
        return "판정불가"
    return "정상" if n % 2 == 0 else "불량"
