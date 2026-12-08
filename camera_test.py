"""
센서·아두이노 없이 카메라 + 학습 모델만 실시간으로 확인하는 도구.
매 프레임 탐지 결과(박스, 클래스, 신뢰도)와, 검사 프로그램과 같은 방식(불량 우선)으로 낸
판정(A_ok 등)·LED, 그리고 그 물건의 정상(ok)/불량(ng) 점수를 화면에 표시한다.

실행:  python camera_test.py               (기본 카메라 1)
       python camera_test.py --camera 0
키:    + / -  : 박스 표시 기준 신뢰도 올리기/내리기 (0.05 단위)
       s      : 현재 화면(박스 포함)을 captures/ 폴더에 저장
       q      : 종료
"""
import argparse
import sys
import time

import cv2

from common import MODEL_PATH, PROJECT_DIR
from vision_inspector import DETECT_CONF, NG_WEIGHT, decide, frame_scores, load_model

LED_TEXT = {
    "A_ok": "D8 RED ON",    "A_ng": "D8 RED BLINK",
    "B_ok": "D7 GREEN ON",  "B_ng": "D7 GREEN BLINK",
    "C_ok": "D5 BLUE ON",   "C_ng": "D5 BLUE BLINK",
}


def main():
    p = argparse.ArgumentParser(description="카메라 + 모델 실시간 확인")
    p.add_argument("--camera", type=int, default=1, help="카메라 번호")
    p.add_argument("--model", default=str(MODEL_PATH))
    p.add_argument("--conf", type=float, default=0.25, help="박스 표시 기준 신뢰도")
    p.add_argument("--ng-weight", type=float, default=NG_WEIGHT, help="불량 점수 가중치")
    args = p.parse_args()

    model, index_to_label = load_model(args.model)

    cap = cv2.VideoCapture(args.camera, cv2.CAP_DSHOW)
    if not cap.isOpened():
        sys.exit(f"카메라 {args.camera} 를 열 수 없습니다.")

    conf = args.conf
    save_dir = PROJECT_DIR / "captures"
    last_print = ""
    t_prev = time.time()
    fps = 0.0
    print("+/- = 기준 신뢰도 조절, s = 화면 저장, q = 종료")

    while True:
        ok, frame = cap.read()
        if not ok:
            print("카메라 프레임을 읽지 못했습니다.")
            break

        # 약한 불량 박스까지 점수에 넣기 위해 낮은 기준으로 예측하고, 화면에는 conf 이상만 그린다
        result = model.predict(frame, conf=DETECT_CONF, verbose=False)[0]
        if model.task == "detect":
            keep = [i for i, c in enumerate(result.boxes.conf.tolist()) if c >= conf]
            view = result[keep].plot() if keep else frame.copy()
        else:
            view = result.plot()

        # 검사 프로그램과 같은 방식(불량 우선)으로 판정
        scores = frame_scores(model, index_to_label, result)
        label, obj = decide(scores, args.ng_weight)
        if label:
            g = label[0]
            line1 = (f"{label} -> {LED_TEXT[label]}   "
                     f"ok {scores[g + '_ok']:.2f} / ng {scores[g + '_ng']:.2f}")
            line2 = "" if obj >= conf else "(UNSURE)"
        else:
            line1, line2 = "nothing found -> D11", ""

        now = time.time()
        fps = 0.9 * fps + 0.1 * (1.0 / max(now - t_prev, 1e-6))
        t_prev = now

        h = view.shape[0]
        cv2.rectangle(view, (0, h - 70), (view.shape[1], h), (0, 0, 0), -1)
        cv2.putText(view, line1, (10, h - 42), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        cv2.putText(view, f"{line2}   conf>={conf:.2f}   {fps:.0f} fps", (10, h - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        cv2.imshow("camera test (+/- conf, s save, q quit)", view)

        # 판정이 바뀔 때만 터미널에 출력
        summary = label or "nothing"
        if summary != last_print:
            print(line1 + (f"  {line2}" if line2 else ""))
            last_print = summary

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        elif key in (ord("+"), ord("=")):
            conf = min(0.95, round(conf + 0.05, 2))
        elif key in (ord("-"), ord("_")):
            conf = max(0.05, round(conf - 0.05, 2))
        elif key == ord("s"):
            save_dir.mkdir(exist_ok=True)
            path = save_dir / time.strftime("%Y%m%d_%H%M%S.jpg")
            ok_enc, buf = cv2.imencode(".jpg", view)
            if ok_enc:
                buf.tofile(str(path))  # 한글 경로 대응
                print(f"저장: {path}")

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
