"""판정 기록: 판정할 때마다 CSV 한 줄, 종료할 때 정상·불량 개수 출력.

CSV 열: time, class_no, class, verdict, confidence
  예) 2026-12-09 15:02:11, 3, eraser_ng, 불량, 0.881
      2026-12-09 15:02:40, -, unknown, 판정불가, 0.000
class_no 는 data.yaml names 순서 번호 (판정불가는 -).
엑셀에서 한글이 깨지지 않도록 UTF-8 BOM(utf-8-sig)으로 저장한다.
"""

import csv
import os
import time
from collections import Counter

from .config import LOG_DIR, class_number, verdict

HEADER = ["time", "class_no", "class", "verdict", "confidence"]


def default_csv_path(now=None):
    stamp = time.strftime("%Y%m%d_%H%M%S", time.localtime(now))
    return os.path.join(LOG_DIR, f"judgments_{stamp}.csv")


class ResultLog:
    def __init__(self, path, clock=time.time):
        self.path = path
        self.clock = clock
        self.counts = Counter()
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        new = not os.path.exists(path) or os.path.getsize(path) == 0
        self._f = open(path, "a", newline="", encoding="utf-8-sig")
        self._w = csv.writer(self._f)
        if new:
            self._w.writerow(HEADER)
            self._f.flush()
        print(f"[기록] 판정 결과 CSV: {path}")

    def record(self, label, conf):
        n = class_number(label)
        v = verdict(label)
        t = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.clock()))
        self._w.writerow([t, "-" if n is None else n, label, v, f"{conf:.3f}"])
        self._f.flush()  # 프로그램이 비정상 종료돼도 기록이 남도록 매번 저장
        self.counts[v] += 1

    def summary(self):
        c = self.counts
        total = c["정상"] + c["불량"] + c["판정불가"]
        return f"[집계] 정상 {c['정상']}개, 불량 {c['불량']}개, 판정불가 {c['판정불가']}개 (총 {total}회)"

    def close(self):
        if not self._f.closed:
            self._f.close()
        print(self.summary())
        print(f"[기록] 저장 위치: {self.path}")
