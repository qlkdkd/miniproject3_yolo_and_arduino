"""테스트용 가짜 객체 (카메라, 모델, 시리얼)."""

import numpy as np


class FakeCap:
    """read() 가 ok 목록대로 성공/실패하는 카메라. grab 횟수를 센다."""

    def __init__(self, oks=None, n=100):
        self.oks = list(oks) if oks is not None else [True] * n
        self.grabs = 0
        self.reads = 0

    def grab(self):
        self.grabs += 1
        return True

    def read(self):
        ok = self.oks[self.reads] if self.reads < len(self.oks) else True
        self.reads += 1
        return ok, (np.zeros((4, 4, 3), np.uint8) if ok else None)

    def release(self):
        pass


class FakeModel:
    """predict 호출마다 정해 둔 (label, conf) 를 차례로 돌려준다."""

    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = 0

    def predict(self, frame):
        label, conf = self.outputs[self.calls % len(self.outputs)]
        self.calls += 1
        return label, conf, frame


class FakeSerial:
    """read 할 바이트를 미리 넣어 두고, write 된 바이트를 기록한다."""

    def __init__(self, incoming=b""):
        self.incoming = bytearray(incoming)
        self.written = b""

    @property
    def in_waiting(self):
        return len(self.incoming)

    def read(self, n=1):
        data = bytes(self.incoming[:n])
        del self.incoming[:n]
        return data

    def write(self, data):
        self.written += data

    def close(self):
        pass


class Args:
    def __init__(self, frames=5, threshold=0.5, delay=0.0, live=False):
        self.frames, self.threshold, self.delay, self.live = frames, threshold, delay, live
