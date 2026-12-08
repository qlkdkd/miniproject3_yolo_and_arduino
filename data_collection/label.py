"""OpenCV 자동 바운딩 박스 라벨링 (흑백 산업용 카메라 사진용).

배경(노트북·케이블·손)이 복잡하므로 물체 종류별 특징을 이용한다.
    eraser : 회색 매트 위의 '밝은' 덩어리
    pen    : '어둡고 가늘고 긴' 덩어리 (화면 가장자리에 닿는 케이블·노트북 테두리는 제외)
    can    : 화면 가운데 큰 물체 → 세로 방향 경계(edge)가 몰린 영역

box_for(path, cls) -> (x1, y1, x2, y2) 픽셀 좌표 또는 None(실패)
"""

from pathlib import Path

import cv2
import numpy as np


def _touches(x, y, w, h, W, H, m=3):
    return [x <= m, y <= m, x + w >= W - m, y + h >= H - m]  # 좌, 상, 우, 하


def _center_dist(x, y, w, h, W, H):
    cx, cy = x + w / 2, y + h / 2
    return np.hypot((cx - W / 2) / W, (cy - H / 2) / H)  # 0(가운데) ~ 0.7(모서리)


def box_bright(gray):
    """지우개: 밝은 영역 중 크기·위치가 그럴듯한 덩어리."""
    H, W = gray.shape
    g = cv2.GaussianBlur(gray, (7, 7), 0)
    mat = np.median(g)
    thr = max(mat + 45, cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0])
    m = (g > thr).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    best, best_s = None, 0
    for c in cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        a = cv2.contourArea(c)
        x, y, w, h = cv2.boundingRect(c)
        if a < 0.004 * W * H or a > 0.35 * W * H:
            continue
        t = _touches(x, y, w, h, W, H)
        if t[1] or sum(t) >= 2:  # 위쪽(모니터·종이)에 닿거나 두 변 이상 닿으면 배경
            continue
        fill = a / (w * h)  # 지우개는 꽉 찬 직사각형에 가까움
        s = a * fill * (1 - _center_dist(x, y, w, h, W, H))
        if s > best_s:
            best, best_s = (x, y, x + w, y + h), s
    return _grow(g, best, mat) if best else None


def _grow(g, seed, mat):
    """밝은 부분(seed) 주변으로 매트와 다른 영역(종이 케이스 등)까지 박스를 넓힌다."""
    H, W = g.shape
    x1, y1, x2, y2 = seed
    bw, bh = x2 - x1, y2 - y1
    rx1, ry1 = max(0, int(x1 - 1.3 * bw)), max(0, int(y1 - 1.3 * bh))
    rx2, ry2 = min(W, int(x2 + 1.3 * bw)), min(H, int(y2 + 1.3 * bh))
    roi = g[ry1:ry2, rx1:rx2]
    diff = (np.abs(roi.astype(int) - mat) > 22).astype(np.uint8) * 255
    edge = cv2.dilate(cv2.Canny(roi, 40, 110), np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(diff | edge, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    sx, sy = (x1 + x2) // 2 - rx1, (y1 + y2) // 2 - ry1
    k = lab[sy, sx]
    if k == 0:
        return seed
    x, y, w, h = stats[k, :4]
    rh, rw = roi.shape
    # 배경으로 새어 나가면(ROI 테두리에 닿거나 너무 커지면) 원래 박스 유지
    if x <= 1 or y <= 1 or x + w >= rw - 1 or y + h >= rh - 1 or w * h > 6 * bw * bh:
        return seed
    return (rx1 + x, ry1 + y, rx1 + x + w, ry1 + y + h)


def box_dark_long(gray):
    """펜: 어둡고 길쭉한 덩어리. 가장자리에 닿는 것(케이블·노트북)은 제외."""
    g = cv2.GaussianBlur(gray, (5, 5), 0)
    dark = (g < np.median(g) * 0.55).astype(np.uint8) * 255
    # 펜이 매트 테두리(검은 선)에 붙어 있으면 한 덩어리가 되므로,
    # 점점 큰 커널로 깎아(open) 얇은 연결을 끊어 가며 다시 찾는다.
    for k in (3, 7, 11, 15):
        m = cv2.morphologyEx(dark, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
        b = _pen_from_mask(m)
        if b:
            return b
    return None


def _pen_from_mask(m):
    H, W = m.shape
    best, best_s = None, 0
    for c in cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        (cx, cy), (rw, rh), ang = cv2.minAreaRect(c)
        long, short = max(rw, rh), max(1.0, min(rw, rh))
        x, y, w, h = cv2.boundingRect(c)
        if long < 0.15 * W or long / short < 4 or short > 0.12 * H:
            continue
        n_touch = sum(_touches(x, y, w, h, W, H))
        solidity = cv2.contourArea(c) / (rw * rh + 1e-6)  # 펜은 꽉 찬 막대, 케이블은 휘어서 낮음
        if n_touch >= 2 or solidity < 0.45:
            continue
        if n_touch == 1 and (solidity < 0.6 or long / short < 6):  # 화면 끝에 걸친 펜은 더 엄격하게
            continue
        s = long * solidity * (1 - _center_dist(x, y, w, h, W, H))
        if s > best_s:
            best_s = s
            # 펜 끝(투명·은색 부분)은 어둡지 않아 잘리므로 긴 축 방향으로 8% 늘림
            box = cv2.boxPoints(((cx, cy), (rw * 1.08, rh) if rw >= rh else (rw, rh * 1.08), ang))
            x1, y1 = box.min(0)
            x2, y2 = box.max(0)
            best = (max(0, x1), max(0, y1), min(W - 1, x2), min(H - 1, y2))
    return best


_coco = None
# 캔이 COCO에서 주로 잡히는 이름들 (원통형·세로로 긴 물체)
CAN_LIKE = {"cup", "bottle", "vase", "cell phone", "remote", "wine glass", "fire hydrant", "toilet", "parking meter"}


def box_can(path, weights="yolo11n.pt"):
    """캔: 배경이 복잡해 규칙 기반 분리가 안 되므로 COCO 사전학습 YOLO의 박스를 후보로 쓴다.
    캔과 비슷한 클래스 중 '세로로 길고, 가운데에 가깝고, 큰' 박스를 고른다."""
    global _coco
    if _coco is None:
        from ultralytics import YOLO
        _coco = YOLO(weights)
    r = _coco(str(path), conf=0.1, verbose=False)[0]
    H, W = r.orig_shape
    best, best_s = None, 0
    for b in r.boxes:
        name = _coco.names[int(b.cls)]
        x1, y1, x2, y2 = b.xyxy[0].tolist()
        w, h = x2 - x1, y2 - y1
        if name not in CAN_LIKE or h < 0.3 * H or w > 0.6 * W or h / w < 1.0:
            continue
        s = float(b.conf) * h * (1 - abs((x1 + x2) / 2 / W - 0.5))
        if s > best_s:
            best, best_s = (x1, y1, x2, y2), s
    return best


def box_for(path, cls):
    kind = cls.split("_")[0]
    if kind == "can":
        b = box_can(path)
    else:
        gray = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        b = {"eraser": box_bright, "pen": box_dark_long}[kind](gray)
    return None if b is None else tuple(int(round(v)) for v in b)


def to_yolo(box, W=640, H=480):
    x1, y1, x2, y2 = box
    return ((x1 + x2) / 2 / W, (y1 + y2) / 2 / H, (x2 - x1) / W, (y2 - y1) / H)


def preview(items, out_path, cols=6, size=(320, 240)):
    """items: [(path, box or None, title)] → 박스를 그린 모아보기 이미지 저장."""
    if not items:
        return
    tiles = []
    for p, b, title in items:
        im = cv2.imread(str(p))
        if b is not None:
            cv2.rectangle(im, b[:2], b[2:], (0, 255, 0), 3)
        else:
            cv2.putText(im, "NO BOX", (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 3)
        im = cv2.resize(im, size)
        cv2.putText(im, title, (5, size[1] - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        tiles.append(im)
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_path), np.vstack(rows))
