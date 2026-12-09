"""실행 모드 (메인 루프).

  run_test   : 아두이노 없이 카메라 + 모델. 스페이스바 = 판정
  run_serial : 아두이노와 연결. DETECT 를 받았을 때만 판정해서 라벨(cup_ok ... / unknown) 회신

루프 한 바퀴 = (카메라 1프레임 표시) -> (키 입력 확인) -> (시리얼 확인)
대기 중에는 카메라 화면만 보여 주고 판정(모델 추론)은 하지 않는다 (--live 를 켜면 예외).
메시지 처리 로직은 SerialController 에 모아 두어 카메라/창 없이도 테스트할 수 있다.
"""

import time

from . import display
from .config import MSG_CLEAR, MSG_DETECT, PORT_OPEN_WAIT, class_number, verdict
from .serial_link import LineBuffer, encode_result, open_serial, read_lines
from .voting import classify

WAITING = ("waiting...", display.WHITE)


def handle_image_keys(cap, key):
    """가짜 카메라(ImageFolderCamera)일 때 n/p 로 사진 넘기기"""
    if not hasattr(cap, "next_image"):
        return
    if key == ord("n"):
        cap.next_image()
    elif key == ord("p"):
        cap.prev_image()


def show_frame(model, cap, args, status, color, shot):
    ok, frame = cap.read()
    if ok:
        display.draw(frame, status, color, model if args.live else None)
    display.show_result(shot)


def status_text(label, conf):
    """화면/콘솔 표시: 'eraser_ng 불량 (0.88)' / 'unknown 판정불가'"""
    if class_number(label) is None:
        return f"{label} 판정불가"
    return f"{label} {verdict(label)} ({conf:.2f})"


def judge(model, cap, args, log):
    """한 번 판정 + CSV 기록. (label, conf, shot) 반환"""
    label, conf, shot = classify(model, cap, args.frames, args.threshold)
    if log is not None:
        log.record(label, conf)
    return label, conf, shot


# --------------------------------------------------------------------------- 테스트 모드
def run_test(model, cap, args, log=None):
    print("[테스트] 스페이스바: 판정, q: 종료" + (", n/p: 다음/이전 사진" if hasattr(cap, "next_image") else ""))
    status, color, shot = "SPACE = classify", display.WHITE, None
    while True:
        show_frame(model, cap, args, status, color, shot)
        key = display.poll_key()
        if key == ord("q") or display.window_closed():
            break
        handle_image_keys(cap, key)
        if key == ord(" "):
            label, conf, shot = judge(model, cap, args, log)
            status, color = status_text(label, conf), display.result_color(label)
            print("[결과]", status)


# --------------------------------------------------------------------------- 시리얼 모드
class SerialController:
    """아두이노 메시지 한 줄을 받아 처리하고 화면 상태를 갱신한다."""

    def __init__(self, model, cap, ser, args, log=None, sleep=time.sleep):
        self.model, self.cap, self.ser, self.args, self.log = model, cap, ser, args, log
        self.sleep = sleep
        self.status, self.color = WAITING
        self.shot = None
        self.last_label = None

    def handle(self, msg):
        print("[아두이노]", msg)
        if msg == MSG_DETECT:
            self.sleep(self.args.delay)  # 물체가 자리 잡을 때까지 잠깐 대기
            label, conf, self.shot = judge(self.model, self.cap, self.args, self.log)
            reply = encode_result(label)
            self.ser.write(reply)
            self.last_label = label
            self.status, self.color = status_text(label, conf), display.result_color(label)
            print(f"[결과] {self.status} -> 아두이노 {reply.decode().strip()}")
        elif msg == MSG_CLEAR:
            self.status, self.color = WAITING
            self.shot = None
        # READY, RESULT ... 등은 출력만 한다


def run_serial(model, cap, args, log=None):
    import serial

    try:
        ser = open_serial(args.port)
    except (serial.SerialException, ValueError) as e:
        print(f"[오류] {args.port} 를 열 수 없습니다: {e}")
        if "://" in args.port:
            print("       Wokwi 시뮬레이션이 실행 중인지, wokwi.toml 의 rfc2217ServerPort 와 같은지 확인하세요.")
        else:
            print("       아두이노 IDE 시리얼 모니터 등 다른 프로그램이 포트를 쓰고 있는지 확인하세요.")
        display.show_for(cap, 5, f"SERIAL ERROR: {args.port}")
        return

    # 요구사항: 포트를 연 뒤 2초 기다린 다음 통신 시작 (포트를 열면 우노가 리셋됨)
    display.show_for(cap, PORT_OPEN_WAIT, f"connecting {args.port}...")
    print(f"[시리얼] {args.port} 연결됨. 아두이노 DETECT 대기 중... (q 또는 창 닫기: 종료)")

    ctl = SerialController(model, cap, ser, args, log)
    buffer = LineBuffer()
    try:
        while True:
            show_frame(model, cap, args, ctl.status, ctl.color, ctl.shot)
            key = display.poll_key()
            if key == ord("q") or display.window_closed():
                break
            handle_image_keys(cap, key)

            for msg in read_lines(ser, buffer):
                ctl.handle(msg)
    finally:
        ser.close()
