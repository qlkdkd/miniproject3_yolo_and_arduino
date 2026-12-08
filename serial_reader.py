"""
아두이노 UNO(E18-D80NK 센서)의 상태를 시리얼로 받는 노트북 측 프로그램.
[Wokwi 버전] 기본으로 시뮬레이터(rfc2217://localhost:4000)에 연결한다.

설치:  pip install pyserial
실행:  (VS Code 에서 Wokwi 시뮬레이터를 먼저 실행)
       python serial_reader.py                 (Wokwi)
       python serial_reader.py COM3            (실물 아두이노)
"""
import sys
import time

from common import IDLE_LED, SERIAL_PORT, open_serial

PORT = sys.argv[1] if len(sys.argv) > 1 else SERIAL_PORT
BAUD = 9600


def main():
    with open_serial(PORT, BAUD, timeout=1) as ser:
        # 실물 UNO 는 포트를 열면 자동 리셋된다. 리셋 직후 보내는 현재 상태를
        # 놓치지 않도록 입력 버퍼는 비우지 않는다.
        time.sleep(2)
        print(f"{PORT} @ {BAUD}bps 연결됨. 종료: Ctrl+C")

        while True:
            line = ser.readline().decode("ascii", errors="ignore").strip()
            if not line:
                continue
            if line == "DETECTED":
                print(f"물체 감지  ({IDLE_LED} LED OFF, 판정 대기)")
            elif line == "CLEAR":
                print(f"물체 없음  ({IDLE_LED} LED ON)")
            else:
                print(f"기타: {line}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
