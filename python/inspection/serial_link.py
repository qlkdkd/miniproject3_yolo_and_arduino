"""아두이노 시리얼 연결과 줄 단위 프로토콜.

프로토콜 (9600bps, 한 줄 = 메시지 하나, '\\n' 으로 끝남)
  아두이노 -> PC : READY | DETECT (물체 도착) | CLEAR (물체 빠짐) | RESULT <label> (표시 확인)
  PC -> 아두이노 : 라벨 (cup_ok, cup_ng, eraser_ok, eraser_ng, snack_ok, snack_ng, unknown)
  (아두이노 src/main.cpp 의 LABELS[] 표와 같은 이름)

포트 지정 방식
  COM4                     실제 아두이노 (USB)
  rfc2217://localhost:4000 Wokwi 시뮬레이터 (wokwi/wokwi.toml 의 rfc2217ServerPort)
"""

from .config import BAUDRATE, UNKNOWN, VALID_LABELS

ARDUINO_KEYWORDS = ("ch340", "arduino", "usb-serial", "wch")


def pick_arduino_port(ports):
    """ports: serial.tools.list_ports 결과(또는 같은 속성을 가진 객체) -> 장치 이름 | None

    설명/제조사에 CH340/Arduino 등이 들어간 포트를 고르고,
    못 찾았을 때 포트가 딱 하나면 그것을 쓴다.
    """
    ports = list(ports)
    for p in ports:
        desc = f"{p.description} {p.manufacturer or ''}".lower()
        if any(k in desc for k in ARDUINO_KEYWORDS):
            return p.device
    return ports[0].device if len(ports) == 1 else None


def find_arduino_port():
    """CH340 / Arduino 포트 자동 찾기"""
    from serial.tools import list_ports

    return pick_arduino_port(list_ports.comports())


def open_serial(port):
    """COM 포트와 rfc2217:// 같은 URL을 모두 연다. timeout=0 (논블로킹 읽기)."""
    import serial

    return serial.serial_for_url(port, BAUDRATE, timeout=0)


def is_url(port):
    return "://" in port


class LineBuffer:
    """바이트 조각을 모아 완성된 줄만 꺼낸다. 빈 줄은 버리고 앞뒤 공백/\\r 제거."""

    def __init__(self):
        self.buf = b""

    def feed(self, data):
        self.buf += data
        lines = []
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            msg = line.decode(errors="ignore").strip()
            if msg:
                lines.append(msg)
        return lines


def read_lines(ser, buffer):
    """시리얼에서 지금 도착한 바이트를 읽어 완성된 줄 목록 반환 (기다리지 않음)."""
    return buffer.feed(ser.read(ser.in_waiting or 1))


def encode_result(label):
    """라벨 -> 아두이노로 보낼 한 줄. cup_ok -> b"cup_ok\\n", 6클래스 밖이면 b"unknown\\n" """
    return (label if label in VALID_LABELS else UNKNOWN).encode() + b"\n"
