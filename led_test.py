"""
LED 동작 확인 (카메라 없이). 판정 결과 6가지를 차례로 아두이노에 보내 LED를 확인한다.
아두이노는 물체가 감지된 동안에만 결과를 받으므로, 테스트 내내 센서 앞에 물체를 두어야 한다.

실행:  python led_test.py            (기본 COM4)
       python led_test.py COM3
"""
import sys
import time

import serial

PORT = sys.argv[1] if len(sys.argv) > 1 else "COM4"
STEPS = [
    ("A_ok", "D8 빨강 켜짐"),
    ("A_ng", "D8 빨강 깜빡임"),
    ("B_ok", "D7 초록 켜짐"),
    ("B_ng", "D7 초록 깜빡임"),
    ("C_ok", "D5 파랑 켜짐"),
    ("C_ng", "D5 파랑 깜빡임"),
]
HOLD_SEC = 3


def read_lines(ser):
    lines = []
    while ser.in_waiting:
        line = ser.readline().decode("ascii", errors="ignore").strip()
        if line:
            lines.append(line)
    return lines


def main():
    with serial.Serial(PORT, 9600, timeout=0.2) as ser:
        time.sleep(2)  # 포트 열면 UNO 리셋
        present = False
        for line in read_lines(ser):
            print(f"[아두이노] {line}")
            present = line == "DETECTED" or (present and line != "CLEAR")

        print(f"{PORT} 연결됨. 지금 D11 LED가 켜져 있어야 합니다 (물체 없음).")
        if not present:
            print("센서 앞에 물체를 놓고 그대로 두세요... (최대 30초 대기)")
            end = time.time() + 30
            while time.time() < end and not present:
                for line in read_lines(ser):
                    print(f"[아두이노] {line}")
                    if line == "DETECTED":
                        present = True
                time.sleep(0.05)
            if not present:
                sys.exit("30초 동안 물체가 감지되지 않았습니다. 센서 배선/감지 거리를 확인하세요.")

        print("물체 감지됨 → D11 꺼짐. 테스트 시작 (물체를 계속 두세요)\n")
        for label, expect in STEPS:
            ser.write(f"{label}\n".encode("ascii"))
            print(f"보냄 {label:<5} → 기대: {expect}")
            end = time.time() + HOLD_SEC
            while time.time() < end:
                for line in read_lines(ser):
                    print(f"    [아두이노] {line}")
                    if line == "CLEAR":
                        print("    물체가 빠졌습니다. 다시 놓으면 다음 단계부터 이어집니다.")
                time.sleep(0.05)

        print("\n완료. 물체를 치우면 결과 LED가 꺼지고 D11 이 다시 켜져야 합니다.")
        end = time.time() + 10
        while time.time() < end:
            for line in read_lines(ser):
                print(f"[아두이노] {line}")
                if line == "CLEAR":
                    return
            time.sleep(0.05)


if __name__ == "__main__":
    main()
