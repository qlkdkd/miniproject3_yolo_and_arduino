"""학습한 YOLO 모델의 판정 신뢰도 임계값(threshold) 정하기.

사진마다 '신뢰도가 가장 높은 박스' 하나로 판정하는 classifier.py 방식 그대로,
임계값별로 정답 / 오분류 / 판정불가(unknown) 개수를 센다. 정답 라벨은 파일 이름에서 읽는다 (cup_ok_12.jpg -> cup_ok).

사용법 (프로젝트 최상위에서):
    py training_model/threshold_sweep.py
    py training_model/threshold_sweep.py --model training_model/runs/train_v2/weights/best.pt --split val train

고르는 기준: '오답 클래스 박스 최고 신뢰도' < threshold < '정답 박스 최저 신뢰도' 구간의 가운데쯤.
정한 값은 python/inspection/config.py 의 DEFAULT_THRESHOLD 에 반영한다.
"""

import argparse
import glob
import os

import numpy as np
from ultralytics import YOLO

HERE = os.path.dirname(os.path.abspath(__file__))
THRESHOLDS = (0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.7)


def measure(model, folder):
    """사진마다 (정답, 최고박스 클래스, 최고박스 신뢰도, 정답 아닌 클래스 박스 중 최고 신뢰도)"""
    names = model.names
    rows = []
    for p in sorted(glob.glob(os.path.join(folder, "*.jpg"))):
        truth = os.path.basename(p).rsplit("_", 1)[0]
        r = model.predict(p, conf=0.001, imgsz=640, verbose=False)[0]
        if len(r.boxes) == 0:
            rows.append((truth, None, 0.0, 0.0))
            continue
        c = r.boxes.conf.cpu().numpy()
        k = r.boxes.cls.cpu().numpy().astype(int)
        i = int(c.argmax())
        other = max((float(c[j]) for j in range(len(c)) if names[k[j]] != truth), default=0.0)
        rows.append((truth, names[k[i]], float(c[i]), other))
    return rows


def report(split, rows):
    print(f"\n== {split} ({len(rows)}장)")
    right = sorted(r[2] for r in rows if r[1] == r[0] and r[2] >= 0.1)  # 0.1 미만은 사실상 '못 찾음'
    print(f"정답 박스 신뢰도   최저 {right[0]:.3f} / 중앙값 {np.median(right):.3f}  (0.1 미만 = 못 찾음, 제외)")
    print(f"오답 클래스 박스   최고 {max(r[3] for r in rows):.3f}")
    print("  th    정답 오분류 판정불가")
    for t in THRESHOLDS:
        cor = sum(1 for r in rows if r[1] == r[0] and r[2] >= t)
        wr = sum(1 for r in rows if r[1] not in (None, r[0]) and r[2] >= t)
        print(f"  {t:.2f} {cor:6d} {wr:6d} {len(rows) - cor - wr:6d}")
    low = sorted((r[2], r[0]) for r in rows if r[1] == r[0])[:5]
    print("신뢰도 낮은 정답:", ", ".join(f"{n} {c:.3f}" for c, n in low))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.path.join(HERE, "..", "python", "model", "best.pt"))
    ap.add_argument("--data", default=os.path.join(HERE, "yolo_dataset", "images"))
    ap.add_argument("--split", nargs="+", default=["val", "train"])
    args = ap.parse_args()

    model = YOLO(args.model)
    for split in args.split:
        report(split, measure(model, os.path.join(args.data, split)))


if __name__ == "__main__":
    main()
