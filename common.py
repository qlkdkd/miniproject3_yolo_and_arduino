"""여러 스크립트가 같이 쓰는 경로와 클래스 이름."""
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent

# Wokwi 시뮬레이터 시리얼 (wokwi.toml 의 rfc2217ServerPort 와 같아야 한다)
# 실물 아두이노를 쓸 때는 각 스크립트에 --port COM3 처럼 넘기면 된다.
SERIAL_PORT = "rfc2217://localhost:4000"

# 판정 결과별 LED (diagram.json 회로 기준)
LED_TEXT = {
    "A_ok": "D4 RED ON",    "A_ng": "D4 RED BLINK",
    "B_ok": "D6 GREEN ON",  "B_ng": "D6 GREEN BLINK",
    "C_ok": "D5 BLUE ON",   "C_ng": "D5 BLUE BLINK",
}
IDLE_LED = "D3"  # 물체 없음 표시


def open_serial(port, baud=9600, timeout=0):
    """COM 포트와 rfc2217://host:port (Wokwi) 를 모두 여는 공통 함수."""
    import serial  # pyserial
    return serial.serial_for_url(port, baudrate=baud, timeout=timeout)


# 판정 클래스 (아두이노로 보내는 문자열과 같아야 한다)
LABELS = ["A_ok", "A_ng", "B_ok", "B_ng", "C_ok", "C_ng"]

# 학습 모델의 클래스 이름 → 아두이노 판정 라벨
#   A = can(캔)  → D4 빨강     B = eraser(지우개) → D6 초록     C = pen(펜) → D5 파랑
#   _ok = 정상(켜짐)            _ng = 불량(깜빡임)
# 모델을 바꾸면 여기만 수정하면 된다. (모델 클래스가 이미 A_ok 형식이면 그대로 쓰인다)
CLASS_MAP = {
    "can_ok": "A_ok",
    "can_ng": "A_ng",
    "eraser_ok": "B_ok",
    "eraser_ng": "B_ng",
    "pen_ok": "C_ok",
    "pen_ng": "C_ng",
}

RAW_DIR = PROJECT_DIR / "datas" / "raw"      # collect_images.py 로 찍은 원본 (클래스별 폴더)
SPLIT_DIR = PROJECT_DIR / "datas" / "split"  # train/val/test 로 나눈 학습용 데이터
RUNS_DIR = PROJECT_DIR / "runs"              # 학습 기록
MODEL_DIR = PROJECT_DIR / "models"

BASE_MODEL = MODEL_DIR / "yolo26n-cls.pt"    # 사전학습 모델 (학습 시작점)
MODEL_PATH = MODEL_DIR / "best.pt"           # 학습 완료 모델 (vision_inspector.py 가 사용)

IMG_SIZE = 224
IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
