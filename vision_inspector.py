"""
노트북 측 검사 프로그램: 아두이노(E18-D80NK)가 물체를 감지하면 카메라로 촬영하고
학습한 YOLO 모델로 물건과 정상/불량을 판정해 결과를 아두이노로 돌려보낸다.
[Wokwi 버전] 아두이노는 VS Code 의 Wokwi 시뮬레이터에서 돌고, 시리얼은 RFC2217
(rfc2217://localhost:4000, 9600bps)로 연결된다. 센서는 시뮬레이터의 칩 슬라이더로 조작한다.

  모델 클래스 → 판정 (common.py 의 CLASS_MAP)
    can_ok    → A_ok  D4(빨강) 켜짐      can_ng    → A_ng  D4 깜빡임
    eraser_ok → B_ok  D6(초록) 켜짐      eraser_ng → B_ng  D6 깜빡임
    pen_ok    → C_ok  D5(파랑) 켜짐      pen_ng    → C_ng  D5 깜빡임
    물체 없음 → D3 켜짐

  아두이노 → 노트북 : DETECTED / CLEAR / ACK ... / ERR ...
  노트북 → 아두이노 : A_ok, A_ng, B_ok, B_ng, C_ok, C_ng  (한 줄)

설치:  pip install pyserial ultralytics opencv-python
실행:  1) pio run 으로 빌드 → VS Code 에서 Wokwi: Start Simulator
       2) python vision_inspector.py              (기본: rfc2217://localhost:4000, models/best.pt)
          python vision_inspector.py --camera 0   (기본 카메라: 1)
          python vision_inspector.py --port COM3  (실물 아두이노)
카메라만 테스트(아두이노 없이):  python vision_inspector.py --no-serial
   → 미리보기 창에서 스페이스바를 누르면 판정

모델: models/best.pt (YOLO 탐지(detect) 또는 분류(cls) 모델 모두 지원)
미리보기 창에서 q 키를 누르면 종료.
"""
import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import serial
from ultralytics import YOLO

from common import CLASS_MAP, IDLE_LED, LABELS, MODEL_PATH, PROJECT_DIR, SERIAL_PORT, open_serial

RESULT_VIEW_SEC = 2.0  # 판정 결과 사진(박스 표시)을 미리보기에 보여 주는 시간
DETECT_CONF = 0.05     # 모델 예측 최소 신뢰도. 낮게 둬야 약한 불량(ng) 박스도 점수에 들어온다
NG_WEIGHT = 1.0        # 불량 점수 가중치 (1.0 = 정상/불량 점수를 그대로 비교. 키우면 불량 판정이 쉬워짐)
CAPTURE_DIR = PROJECT_DIR / "captures"
GROUPS = ["A", "B", "C"]


def parse_args():
    p = argparse.ArgumentParser(description="E18-D80NK + 카메라 불량 검사")
    p.add_argument("--port", default=SERIAL_PORT,
                   help="시리얼 포트 (기본: Wokwi 시뮬레이터 rfc2217://localhost:4000, 실물은 COM3 등)")
    p.add_argument("--baud", type=int, default=9600)
    p.add_argument("--model", default=str(MODEL_PATH), help="YOLO 모델 경로")
    p.add_argument("--camera", type=int, default=1, help="카메라 번호")
    p.add_argument("--frames", type=int, default=5, help="판정에 사용할 프레임 수(평균)")
    p.add_argument("--settle", type=float, default=0.3, help="감지 후 촬영 전 대기(초)")
    p.add_argument("--conf", type=float, default=0.5, help="평균 신뢰도가 이 값 미만이면 판정 보류")
    p.add_argument("--ng-weight", type=float, default=NG_WEIGHT,
                   help="불량 점수 가중치. 불량점수×가중치 ≥ 정상점수 이면 불량 (클수록 불량 판정이 쉬움)")
    p.add_argument("--no-save", action="store_true", help="판정 사진을 captures/ 에 저장하지 않음")
    p.add_argument("--no-serial", action="store_true",
                   help="아두이노 없이 카메라·모델만 테스트 (스페이스바로 판정)")
    return p.parse_args()


def model_class_to_label(name):
    """모델 클래스 이름을 A_ok~C_ng 로 바꾼다. 대응이 없으면 None."""
    key = str(name).strip().lower()
    for src, dst in CLASS_MAP.items():
        if src.lower() == key:
            return dst
    for lbl in LABELS:  # 모델 클래스가 이미 A_ok 형식인 경우
        if lbl.lower() == key:
            return lbl
    return None


def load_model(path):
    if not Path(path).exists():
        sys.exit(f"모델 파일이 없습니다: {path}\n"
                 "학습한 모델을 models/best.pt 로 넣거나 --model 로 경로를 지정하세요.")
    model = YOLO(str(path))
    if model.task not in ("detect", "classify"):
        sys.exit(f"지원하지 않는 모델 종류입니다: {model.task} (detect 또는 classify 만 가능)")

    index_to_label = {}
    print(f"모델 종류: {model.task}")
    for idx, name in model.names.items():
        lbl = model_class_to_label(name)
        if lbl is None:
            print(f"  [경고] '{name}' 은 대응되는 판정이 없어 무시합니다 (common.py 의 CLASS_MAP 확인)")
        else:
            index_to_label[idx] = lbl
            print(f"  {name:<12} → {lbl}")
    missing = set(LABELS) - set(index_to_label.values())
    if missing:
        print(f"  [경고] 모델에 없는 판정: {', '.join(sorted(missing))}")
    if not index_to_label:
        sys.exit("모델 클래스 중 A_ok~C_ng 로 대응되는 것이 하나도 없습니다. common.py 의 CLASS_MAP 을 수정하세요.")
    return model, index_to_label


def frame_scores(model, index_to_label, result):
    """한 프레임의 판정 라벨별 점수(0~1)."""
    scores = dict.fromkeys(LABELS, 0.0)
    if model.task == "classify":
        probs = result.probs.data.cpu().numpy()
        for idx, lbl in index_to_label.items():
            scores[lbl] = max(scores[lbl], float(probs[idx]))
    else:  # detect: 라벨별로 가장 신뢰도 높은 박스의 값
        boxes = result.boxes
        for cls, conf in zip(boxes.cls.cpu().numpy().astype(int), boxes.conf.cpu().numpy()):
            lbl = index_to_label.get(int(cls))
            if lbl:
                scores[lbl] = max(scores[lbl], float(conf))
    return scores


def decide(scores, ng_weight=NG_WEIGHT):
    """라벨별 점수로 최종 판정. (라벨, 물건 점수) / 물건이 없으면 (None, 0).
    1) 물건 종류: A/B/C 중 max(정상, 불량) 점수가 가장 큰 것
    2) 정상/불량: 불량점수 × ng_weight ≥ 정상점수 이면 불량
       → 정상 박스가 더 높게 나와도 불량 박스가 어느 정도 잡히면 불량으로 본다."""
    group = max(GROUPS, key=lambda g: max(scores[f"{g}_ok"], scores[f"{g}_ng"]))
    ok_s, ng_s = scores[f"{group}_ok"], scores[f"{group}_ng"]
    obj = max(ok_s, ng_s)
    if obj <= 0.0:
        return None, 0.0
    label = f"{group}_ng" if ng_s > 0 and ng_s * ng_weight >= ok_s else f"{group}_ok"
    return label, obj


def format_scores(scores):
    return "  ".join(f"{g}: ok {scores[g + '_ok']:.2f} / ng {scores[g + '_ng']:.2f}" for g in GROUPS)


def classify(model, index_to_label, cap, n_frames, ng_weight=NG_WEIGHT):
    """여러 프레임의 점수를 평균해 (라벨, 물건 점수, 박스 그린 프레임, 라벨별 평균 점수)를 돌려준다.
    물건이 하나도 안 잡히면 라벨은 None."""
    # 카메라 내부 버퍼에 남은 예전 프레임을 버린다
    for _ in range(3):
        cap.grab()

    total = dict.fromkeys(LABELS, 0.0)
    used = 0
    best_frame_score, best_view = -1.0, None
    for _ in range(n_frames):
        ok, frame = cap.read()
        if not ok:
            continue
        result = model.predict(frame, conf=DETECT_CONF, verbose=False)[0]
        scores = frame_scores(model, index_to_label, result)
        for lbl, s in scores.items():
            total[lbl] += s
        used += 1
        top = max(scores.values())
        if top > best_frame_score:  # 가장 확실한 프레임을 결과 화면으로 보관
            best_frame_score, best_view = top, result.plot()

    if used == 0:
        return None, 0.0, None, None

    avg = {lbl: s / used for lbl, s in total.items()}
    label, obj = decide(avg, ng_weight)
    return label, obj, best_view, avg


def save_capture(view, label):
    CAPTURE_DIR.mkdir(exist_ok=True)
    path = CAPTURE_DIR / f"{time.strftime('%Y%m%d_%H%M%S')}_{label or 'none'}.jpg"
    ok, buf = cv2.imencode(".jpg", view)
    if ok:
        buf.tofile(str(path))  # 한글 경로 대응
    return path


def main():
    args = parse_args()

    print(f"모델 불러오는 중: {args.model}")
    model, index_to_label = load_model(args.model)

    cap = cv2.VideoCapture(args.camera, cv2.CAP_DSHOW)
    if not cap.isOpened():
        sys.exit(f"카메라 {args.camera} 를 열 수 없습니다.")

    ser = None
    if args.no_serial:
        print("아두이노 없이 테스트: 스페이스바 = 판정, q = 종료")
    else:
        try:
            ser = open_serial(args.port, args.baud, timeout=0)
        except (serial.SerialException, OSError) as e:
            cap.release()
            sys.exit(f"{args.port} 를 열 수 없습니다: {e}\n"
                     "Wokwi: VS Code 에서 시뮬레이터가 실행 중인지 확인하세요 (wokwi.toml 의 rfc2217ServerPort).\n"
                     "실물: 다른 프로그램(시리얼 모니터, 업로드 등)이 포트를 쓰고 있는지 확인하세요.")
        # 실물 UNO 는 포트를 열면 리셋된다. Wokwi 는 이미 실행 중이므로 이후 감지 이벤트부터 받는다
        time.sleep(2)
        if args.port.startswith("rfc2217://"):
            print("시뮬레이터에서 E18-D80NK 칩을 클릭해 Distance 를 Threshold 이하로 내리면 물체 감지")
        print(f"{args.port} @ {args.baud}bps 연결됨. 종료: 미리보기 창에서 q")

    rx = b""
    status = "WAITING"
    pending_detect_at = None  # DETECTED 받은 시각 (settle 후 촬영)
    result_view, result_view_until = None, 0.0

    try:
        while True:
            # ── 시리얼 수신 (논블로킹) ──
            if ser:
                rx += ser.read(ser.in_waiting or 1)
            while b"\n" in rx:
                raw, rx = rx.split(b"\n", 1)
                line = raw.decode("ascii", errors="ignore").strip()
                if not line:
                    continue
                print(f"[아두이노] {line}")
                if line == "DETECTED":
                    pending_detect_at = time.time()
                    status = "DETECTED - classifying"
                elif line == "CLEAR":
                    pending_detect_at = None
                    status = f"NO OBJECT ({IDLE_LED})"

            # ── 감지 후 settle 시간이 지나면 판정 ──
            if pending_detect_at and time.time() - pending_detect_at >= args.settle:
                pending_detect_at = None
                label, conf, view, avg = classify(model, index_to_label, cap, args.frames,
                                                  args.ng_weight)
                if avg is not None:
                    print(f"[점수] {format_scores(avg)}")
                if view is not None:
                    result_view, result_view_until = view, time.time() + RESULT_VIEW_SEC
                    if not args.no_save:
                        print(f"[저장] {save_capture(view, label)}")
                if view is None and label is None:
                    status = "NO CAMERA FRAME"
                    print("[판정] 카메라에서 프레임을 받지 못했습니다.")
                elif label is None:
                    status = "NOTHING FOUND"
                    print("[판정] 물건을 찾지 못했습니다 → 전송 안 함")
                elif conf < args.conf:
                    status = f"UNSURE ({label} {conf:.0%})"
                    print(f"[판정] 신뢰도 낮음: {label} {conf:.2f} → 전송 안 함")
                else:
                    status = f"{label} ({conf:.0%})"
                    if ser:
                        ser.write(f"{label}\n".encode("ascii"))
                        print(f"[판정] {label} {conf:.2f} → 아두이노 전송")
                    else:
                        print(f"[판정] {label} {conf:.2f}")

            # ── 미리보기 (판정 직후에는 박스가 그려진 결과 사진) ──
            if result_view is not None and time.time() < result_view_until:
                frame, ok = result_view.copy(), True
            else:
                ok, frame = cap.read()
            if ok:
                cv2.putText(frame, status,
                            (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
                cv2.imshow("vision inspector", frame)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord(" ") and not ser:  # 테스트 모드: 스페이스바로 판정
                pending_detect_at = time.time() - args.settle
                status = "classifying"
    except KeyboardInterrupt:
        pass
    finally:
        if ser:
            ser.close()
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
