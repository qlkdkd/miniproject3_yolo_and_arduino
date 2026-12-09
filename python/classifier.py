"""
카메라1 + 학습 모델 분류기 (아두이노 우노와 시리얼 9600bps 통신) - 실행 진입점

아두이노가 "DETECT"를 보냈을 때만 카메라 프레임 여러 장을 YOLO 로 판정해
라벨 한 줄(cup_ng, cup_ok, eraser_ng, eraser_ok, snack_ng, snack_ok, unknown)을 회신한다.
판정할 때마다 시간·클래스·정상/불량을 CSV(python/logs/)에 기록하고, 끝낼 때 정상·불량 개수를 출력한다.
실제 기능은 inspection/ 패키지에 나뉘어 있다 (python/ARCHITECTURE.md 참고).

실행:
  py python\\classifier.py --port COM4
  py python\\classifier.py --port COM4 --camera 1 --threshold 0.4
  py python\\classifier.py --test          (아두이노 없이 카메라+모델만 테스트, 스페이스바로 분류)

  Wokwi 시뮬레이터와 연결 (wokwi/README.md 참고):
  py python\\classifier.py --port rfc2217://localhost:4000
  py python\\classifier.py --port rfc2217://localhost:4000 --images training_model\\yolo_dataset\\images\\val
"""

import argparse

from inspection import display
from inspection.camera import ImageFolderCamera, open_camera
from inspection.config import (DEFAULT_CAMERA, DEFAULT_DELAY, DEFAULT_FRAMES,
                               DEFAULT_THRESHOLD, MODEL_DIR)
from inspection.recorder import ResultLog, default_csv_path
from inspection.model import Model
from inspection.runner import run_serial, run_test
from inspection.serial_link import find_arduino_port


def build_parser():
    p = argparse.ArgumentParser()
    p.add_argument("--port", help="아두이노 시리얼 포트 (예: COM4, Wokwi: rfc2217://localhost:4000)")
    p.add_argument("--camera", type=int, default=DEFAULT_CAMERA, help="카메라 번호 (기본 1)")
    p.add_argument("--images", metavar="DIR",
                   help="카메라 대신 이 폴더의 사진을 사용 (n/p 키로 넘김)")
    p.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD, help="이 신뢰도보다 낮은 박스는 무시 (기본 0.4)")
    p.add_argument("--frames", type=int, default=DEFAULT_FRAMES, help="다수결에 쓸 프레임 수")
    p.add_argument("--delay", type=float, default=DEFAULT_DELAY, help="감지 후 촬영까지 대기(초)")
    p.add_argument("--model-dir", default=MODEL_DIR)
    p.add_argument("--test", action="store_true", help="아두이노 없이 카메라+모델만 테스트")
    p.add_argument("--csv", help="판정 기록 CSV 경로 (기본: python/logs/judgments_날짜_시간.csv)")
    p.add_argument("--live", action="store_true",
                   help="대기 중에도 매 프레임 탐지 박스 표시 (디버그용. 요구사항상 대기 중엔 판정하지 않으므로 기본 꺼짐)")
    return p


def main():
    p = build_parser()
    args = p.parse_args()

    if not args.test and not args.port:
        args.port = find_arduino_port()
        if not args.port:
            p.error("아두이노 포트를 찾지 못했습니다. --port COM? 로 지정하거나 --test 로 실행하세요.")
        print(f"[시리얼] 아두이노 포트 자동 선택: {args.port}")

    # 1) 카메라 창부터 띄우기
    cap = ImageFolderCamera(args.images) if args.images else open_camera(args.camera)
    display.open_window()
    ok, frame = cap.read()
    if ok:
        display.draw(frame, "loading model...", display.YELLOW)
    display.poll_key()

    # 2) 모델 로딩 (몇 초 걸림)
    model = Model(args.model_dir, conf=args.threshold)

    # 3) 판정 기록 CSV
    log = ResultLog(args.csv or default_csv_path())
    try:
        if args.test:
            run_test(model, cap, args, log)
        else:
            run_serial(model, cap, args, log)
    except KeyboardInterrupt:
        print("[종료] Ctrl+C")
    finally:
        cap.release()
        display.close_all()
        log.close()  # 종료 시 정상·불량 개수 출력


if __name__ == "__main__":
    main()
