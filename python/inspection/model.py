"""모델 로딩과 한 장 추론.

Model(model_dir).predict(frame) -> (label | None, conf, annotated_frame)

모델 선택 우선순위
  1) model_dir/*.pt  (가장 최근 수정 파일, ultralytics YOLO detect/classify)
  2) model_dir/model.tflite 또는 model.onnx + labels.txt  (OpenCV DNN, Teachable Machine)
"""

import glob
import os
import sys

import cv2
import numpy as np

from .config import CLASSES, DEFAULT_THRESHOLD, IMGSZ, VALID_LABELS


def load_labels(path):
    """labels.txt 읽기. Teachable Machine 형식 "0 cup_ng" 의 번호는 떼어낸다."""
    labels = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split(maxsplit=1)
            if len(parts) == 2 and parts[0].isdigit():
                line = parts[1]
            labels.append(line.strip())
    return labels


def softmax_if_needed(y):
    """출력이 확률 분포(0 이상, 합 1)가 아니면 softmax 적용."""
    y = np.asarray(y, dtype=np.float32).reshape(-1)
    if y.min() < 0 or abs(float(y.sum()) - 1.0) > 0.05:
        e = np.exp(y - y.max())
        y = e / e.sum()
    return y


def center_square(frame):
    """가운데 정사각형 크롭 (Teachable Machine 입력 방식)."""
    h, w = frame.shape[:2]
    s = min(h, w)
    y0, x0 = (h - s) // 2, (w - s) // 2
    return frame[y0:y0 + s, x0:x0 + s]


class Model:
    """predict(frame) -> (label, conf, annotated_frame)"""

    def __init__(self, model_dir, conf=DEFAULT_THRESHOLD):
        # YOLO 가 박스를 남기는 최소 신뢰도. 판정 임계값과 같게 두어 화면의 박스 = 판정에 쓰는 박스
        self.conf = conf
        pts = sorted(glob.glob(os.path.join(model_dir, "*.pt")), key=os.path.getmtime, reverse=True)
        tfl = os.path.join(model_dir, "model.tflite")
        onx = os.path.join(model_dir, "model.onnx")

        if pts:
            self._load_yolo(pts[0])
        elif os.path.exists(tfl) or os.path.exists(onx):
            self._load_dnn(tfl if os.path.exists(tfl) else onx, model_dir)
        else:
            sys.exit(f"[오류] 모델 파일이 없습니다. {model_dir} 에 *.pt 또는 model.tflite 를 넣으세요.")

        print(f"[모델] {self.kind} 로드 완료: {os.path.basename(self.path)}")
        print(f"[모델] 클래스 {self.labels}")
        missing = VALID_LABELS - set(self.labels)
        if missing:
            print(f"[경고] 모델에 없는 클래스: {sorted(missing)} (해당 LED는 켜지지 않음)")
        elif self.labels != CLASSES:
            # 아두이노에는 이름을 보내므로 동작엔 지장 없음. CSV 의 class_no 만 data.yaml 순서를 따른다
            print(f"[참고] 모델 클래스 순서가 data.yaml 순서 {CLASSES} 와 다릅니다. CSV 번호는 data.yaml 순서를 따릅니다.")

    # ---- YOLO (ultralytics) ----
    def _load_yolo(self, path):
        from ultralytics import YOLO

        self.path = path
        self.net = YOLO(path)
        self.task = self.net.task  # "detect" 또는 "classify"
        names = self.net.names
        self.labels = [names[i] for i in sorted(names)]
        self.kind = f"yolo-{self.task}"
        self.net.predict(np.zeros((480, 640, 3), np.uint8), imgsz=IMGSZ, verbose=False)  # 워밍업

    # ---- OpenCV DNN (Teachable Machine tflite/onnx) ----
    def _load_dnn(self, path, model_dir):
        lbl = os.path.join(model_dir, "labels.txt")
        if not os.path.exists(lbl):
            sys.exit(f"[오류] labels.txt가 없습니다: {lbl}")
        self.path = path
        self.labels = load_labels(lbl)
        self.net = cv2.dnn.readNetFromTFLite(path) if path.endswith(".tflite") else cv2.dnn.readNetFromONNX(path)
        self.kind = "dnn"
        self.size = 224

    # ---- 추론 ----
    def predict(self, frame):
        if self.kind == "yolo-detect":
            return self._predict_detect(frame)
        if self.kind == "yolo-classify":
            return self._predict_classify(frame)
        return self._predict_dnn(frame)

    def _predict_detect(self, frame):
        """박스 여러 개 중 신뢰도 가장 높은 박스의 클래스."""
        r = self.net.predict(frame, conf=self.conf, imgsz=IMGSZ, verbose=False)[0]
        vis = r.plot()
        if r.boxes is None or len(r.boxes) == 0:
            return None, 0.0, vis
        i = int(r.boxes.conf.argmax())
        return self.labels[int(r.boxes.cls[i])], float(r.boxes.conf[i]), vis

    def _predict_classify(self, frame):
        r = self.net.predict(frame, conf=self.conf, imgsz=IMGSZ, verbose=False)[0]
        return self.labels[int(r.probs.top1)], float(r.probs.top1conf), frame

    def _predict_dnn(self, frame):
        """가운데 정사각형 크롭 -> 224 -> RGB -> [-1, 1]"""
        img = cv2.resize(center_square(frame), (self.size, self.size), interpolation=cv2.INTER_AREA)
        blob = cv2.dnn.blobFromImage(img, 1 / 127.5, (self.size, self.size), (127.5, 127.5, 127.5), swapRB=True)
        self.net.setInput(blob)
        y = softmax_if_needed(self.net.forward())
        i = int(np.argmax(y))
        return (self.labels[i] if i < len(self.labels) else None), float(y[i]), frame
