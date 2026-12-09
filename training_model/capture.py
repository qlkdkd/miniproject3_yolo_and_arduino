"""640x480 웹캠 학습 사진 촬영 도구.

사용법:
    python capture.py                 # 0번 카메라, raw_640/ 에 저장
    python capture.py --cam 1         # 다른 카메라
    python capture.py --interval 0.2  # 연속 촬영 간격(초)

키:
    1~6     클래스 선택 (1=cup_ok 2=cup_ng 3=eraser_ok 4=eraser_ng 5=snack_ok 6=snack_ng)
    SPACE   한 장 찍기
    B       연속 촬영 켜기/끄기 (물체를 조금씩 움직이며 찍기)
    U       방금 찍은 사진 지우기
    Q/ESC   종료

저장: raw_640/<클래스>/<클래스>_<번호>.jpg  (화면 글씨 없는 원본 프레임)
다음 단계: 라벨링(박스) + train/val 분할 → yolo_dataset/ (YOLO 형식) → model_train_with_argumentation.ipynb
"""

import argparse
import time
from pathlib import Path

import cv2

# 문제지 표 순서 = 데이터셋 yaml names 순서 (0=A_ok ... 5=C_ng)
CLASSES = ["cup_ok", "cup_ng", "eraser_ok", "eraser_ng", "snack_ok", "snack_ng"]
W, H = 640, 480


def next_index(folder: Path, cls: str) -> int:
    nums = [int(p.stem.rsplit("_", 1)[1]) for p in folder.glob(f"{cls}_*.jpg") if p.stem.rsplit("_", 1)[1].isdigit()]
    return max(nums, default=-1) + 1


def to_640x480(frame):
    """비율이 4:3이 아니면 가운데를 4:3으로 잘라낸 뒤 640x480으로 축소 (찌그러짐 방지)."""
    h, w = frame.shape[:2]
    if w * 3 > h * 4:  # 가로가 더 김 (예: 16:9)
        nw = h * 4 // 3
        frame = frame[:, (w - nw) // 2:(w - nw) // 2 + nw]
    elif w * 3 < h * 4:
        nh = w * 3 // 4
        frame = frame[(h - nh) // 2:(h - nh) // 2 + nh]
    return cv2.resize(frame, (W, H), interpolation=cv2.INTER_AREA)


def open_camera(index: int) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)  # Windows에서 빨리 열림
    if not cap.isOpened():
        cap = cv2.VideoCapture(index)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, H)
    return cap


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cam", type=int, default=0)
    ap.add_argument("--out", default="raw_640")
    ap.add_argument("--interval", type=float, default=0.3)
    args = ap.parse_args()

    out = Path(args.out)
    for c in CLASSES:
        (out / c).mkdir(parents=True, exist_ok=True)
    counts = {c: len(list((out / c).glob("*.jpg"))) for c in CLASSES}

    cap = open_camera(args.cam)
    if not cap.isOpened():
        raise SystemExit(f"카메라 {args.cam}번을 열 수 없습니다. --cam 값을 바꿔 보세요.")

    cls_i, burst, last_shot, history, flash = 0, False, 0.0, [], 0.0
    warned = False
    win = "capture (1-6 class, SPACE shot, B burst, U undo, Q quit)"

    while True:
        ok, frame = cap.read()
        if not ok:
            print("프레임을 읽지 못했습니다.")
            break
        if frame.shape[1] != W or frame.shape[0] != H:
            if not warned:
                print(f"카메라가 {frame.shape[1]}x{frame.shape[0]}로 동작 → 4:3 가운데 자르기 후 {W}x{H}로 저장합니다.")
                warned = True
            frame = to_640x480(frame)

        cls = CLASSES[cls_i]
        key = cv2.waitKey(1) & 0xFF
        shoot = key == ord(" ") or (burst and time.time() - last_shot >= args.interval)

        if shoot:
            path = out / cls / f"{cls}_{next_index(out / cls, cls)}.jpg"
            cv2.imwrite(str(path), frame)
            history.append(path)
            counts[cls] += 1
            last_shot = flash = time.time()

        # ---- 화면 표시 (저장되는 사진에는 안 들어감) ----
        view = frame.copy()
        if time.time() - flash < 0.08:
            cv2.rectangle(view, (0, 0), (W - 1, H - 1), (255, 255, 255), 8)
        cv2.rectangle(view, (0, 0), (W, 28 + 20 * len(CLASSES)), (0, 0, 0), -1)
        mode = "BURST ON" if burst else "single"
        cv2.putText(view, f"[{cls_i + 1}] {cls}   {mode}", (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        for i, c in enumerate(CLASSES):
            color = (0, 255, 255) if i == cls_i else (200, 200, 200)
            cv2.putText(view, f"{i + 1} {c:<10} {counts[c]:>4}", (8, 44 + 20 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        if burst:
            cv2.circle(view, (W - 20, 20), 8, (0, 0, 255), -1)
        cv2.imshow(win, view)

        if key in (ord("q"), 27):
            break
        if ord("1") <= key <= ord(str(len(CLASSES))):
            cls_i, burst = key - ord("1"), False  # 클래스 바꾸면 연속촬영 자동 정지
        elif key in (ord("b"), ord("B")):
            burst = not burst
        elif key in (ord("u"), ord("U")) and history:
            p = history.pop()
            if p.exists():
                p.unlink()
                counts[p.parent.name] -= 1
                print(f"삭제: {p}")

    cap.release()
    cv2.destroyAllWindows()
    print("\n촬영 결과:")
    for c in CLASSES:
        print(f"  {c:<10} {counts[c]:>4}장")


if __name__ == "__main__":
    main()
