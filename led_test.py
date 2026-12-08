"""
LED 동작 확인 (카메라 없이). 판정 결과 6가지를 차례로 아두이노에 보내 LED를 확인한다.
아두이노는 물체가 감지된 동안에만 결과를 받으므로, 테스트 내내 물체가 감지된 상태여야 한다.
[Wokwi 버전] 시뮬레이터에서 E18-D80NK 칩을 클릭해 Distance 를 Threshold 이하로 내려 두면 된다.

실행:  python led_test.py            (Wokwi: rfc2217://localhost:4000)
       python led_test.py COM3       (실물 아두이노)
"""
import sys
import time

from common import IDLE_LED, LED_TEXT, SERIAL_PORT, open_serial

PORT = sys.argv[1] if len(sys.argv) > 1 else SERIAL_PORT
STEPS = list(LED_TEXT.items())  # [("A_ok", "D4 RED ON"), ...]
HOLD_SEC = 3


def read_lines(ser):
    lines = []
    while ser.in_waiting:
        line = ser.readline().decode("ascii", errors="ignore").strip()
        if line:
            lines.append(line)
    return lines


def wait_detected(ser, sec=60):
    """sec 초 동안 DETECTED 를 기다린다."""
    end = time.time() + sec
    while time.time() < end:
        for line in read_lines(ser):
            print(f"[아두이노] {line}")
            if line == "DETECTED":
                return True
        time.sleep(0.05)
    return False


def main():
    with open_serial(PORT, 9600, timeout=0.2) as ser:
        time.sleep(2)  # 실물 UNO 는 포트를 열면 리셋
        present = False
        for line in read_lines(ser):
            print(f"[아두이노] {line}")
            present = line == "DETECTED" or (present and line != "CLEAR")

        print(f"{PORT} 연결됨.")
        if not present:
            # Wokwi 는 이미 실행 중이라 현재 상태를 모를 수 있다. 감지 상태를 한 번 만들어 달라고 안내한다.
            print(f"지금 {IDLE_LED} LED 가 켜져 있으면 물체 없음 상태입니다.")
            print("물체를 감지시키세요 (Wokwi: 칩 Distance 를 Threshold 이하로. 이미 낮다면 올렸다가 다시 내리기)"
                  " ... 최대 60초 대기")
            if not wait_detected(ser):
                sys.exit("60초 동안 물체가 감지되지 않았습니다.")

        print(f"물체 감지됨 → {IDLE_LED} 꺼짐. 테스트 시작 (감지 상태를 유지하세요)\n")
        for label, expect in STEPS:
            ser.write(f"{label}\n".encode("ascii"))
            print(f"보냄 {label:<5} → 기대: {expect}")
            end = time.time() + HOLD_SEC
            while time.time() < end:
                for line in read_lines(ser):
                    print(f"    [아두이노] {line}")
                    if line == "CLEAR":
                        print("    물체가 빠졌습니다. 다시 감지시키면 다음 단계부터 이어집니다.")
                time.sleep(0.05)

        print(f"\n완료. 물체를 치우면(Distance 를 올리면) 결과 LED 가 꺼지고 {IDLE_LED} 가 다시 켜져야 합니다.")
        end = time.time() + 15
        while time.time() < end:
            for line in read_lines(ser):
                print(f"[아두이노] {line}")
                if line == "CLEAR":
                    return
            time.sleep(0.05)


if __name__ == "__main__":
    main()
