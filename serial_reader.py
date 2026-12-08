"""
아두이노 UNO(E18-D80NK 센서)의 상태를 USB 시리얼로 받는 노트북 측 프로그램.

설치:  pip install pyserial
실행:  python serial_reader.py COM3      (포트는 장치 관리자에서 확인)
"""
import sys
import time

import serial

PORT = sys.argv[1] if len(sys.argv) > 1 else "COM3"
BAUD = 9600


def main():
    with serial.Serial(PORT, BAUD, timeout=1) as ser:
        # 포트를 열면 UNO가 자동 리셋된다. 리셋 직후 보내는 현재 상태를
        # 놓치지 않도록 입력 버퍼는 비우지 않는다.
        time.sleep(2)
        print(f"{PORT} @ {BAUD}bps 연결됨. 종료: Ctrl+C")

        while True:
            line = ser.readline().decode("ascii", errors="ignore").strip()
            if not line:
                continue
            if line == "DETECTED":
                print("물체 감지  (D8 LED ON)")
            elif line == "CLEAR":
                print("물체 없음  (D11 LED ON)")
            else:
                print(f"알 수 없는 데이터: {line}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
