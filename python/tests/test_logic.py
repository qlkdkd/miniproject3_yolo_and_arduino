"""카메라/모델/아두이노 없이 돌리는 단위 테스트.

실행 (python 폴더에서):
  py -m unittest tests.test_logic -v
"""

import csv
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402
from fakes import Args, FakeCap, FakeModel, FakeSerial  # noqa: E402

from inspection import display  # noqa: E402
from inspection.camera import to_training_shape  # noqa: E402
from inspection.config import (CLASSES, STALE_FRAMES, UNKNOWN,  # noqa: E402
                               class_number, verdict)
from inspection.model import load_labels, softmax_if_needed  # noqa: E402
from inspection.recorder import ResultLog  # noqa: E402
from inspection.runner import SerialController  # noqa: E402
from inspection.serial_link import (LineBuffer, encode_result,  # noqa: E402
                                    pick_arduino_port, read_lines)
from inspection.voting import classify, vote  # noqa: E402

DATA_YAML = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                         "training_model", "yolo_dataset", "data.yaml")


class TestClassNumbers(unittest.TestCase):
    """CSV 의 class_no = data.yaml names 순서, 정상/불량 = 번호 % 2"""

    def test_matches_data_yaml(self):
        if not os.path.exists(DATA_YAML):
            self.skipTest("data.yaml 없음")
        names = {}
        with open(DATA_YAML, encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split(":")
                if len(parts) == 2 and parts[0].strip().isdigit():
                    names[int(parts[0])] = parts[1].strip()
        self.assertEqual([names[i] for i in sorted(names)], CLASSES)

    def test_number_and_verdict(self):
        self.assertEqual([class_number(c) for c in CLASSES], [0, 1, 2, 3, 4, 5])
        self.assertEqual([verdict(c) for c in CLASSES], ["정상", "불량"] * 3)
        self.assertIsNone(class_number(UNKNOWN))
        self.assertEqual(verdict(UNKNOWN), "판정불가")
        self.assertEqual([class_number(c) // 2 for c in CLASSES], [0, 0, 1, 1, 2, 2])  # A, B, C


class TestLoadLabels(unittest.TestCase):
    def test_teachable_machine_and_plain(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("0 cup_ng\n1 cup_ok\n\nsnack_ok\n  2 eraser_ng  \n")
        try:
            self.assertEqual(load_labels(f.name), ["cup_ng", "cup_ok", "snack_ok", "eraser_ng"])
        finally:
            os.remove(f.name)

    def test_softmax_only_when_needed(self):
        probs = [0.1, 0.7, 0.2]
        self.assertTrue(((softmax_if_needed(probs) - probs) ** 2).sum() < 1e-12)
        logits = softmax_if_needed([-1.0, 3.0, 0.0])
        self.assertAlmostEqual(float(logits.sum()), 1.0, places=5)
        self.assertEqual(int(logits.argmax()), 1)


class TestVote(unittest.TestCase):
    def test_majority(self):
        preds = [("cup_ok", 0.9)] * 3 + [("cup_ng", 0.95)] * 2
        label, conf = vote(preds, 5, 0.4)
        self.assertEqual(label, "cup_ok")
        self.assertAlmostEqual(conf, 0.9)

    def test_low_confidence_ignored(self):
        self.assertEqual(vote([("cup_ok", 0.3)] * 5, 5, 0.4), (UNKNOWN, 0.0))

    def test_nothing_detected_is_unknown(self):
        self.assertEqual(vote([(None, 0.0)] * 5, 5, 0.4), (UNKNOWN, 0.0))

    def test_single_detection_is_enough(self):
        # 요구사항: 아무것도 검출되지 않을 때만 X. 한 장이라도 검출되면 그 클래스
        preds = [(None, 0.0)] * 4 + [("snack_ng", 0.7)]
        self.assertEqual(vote(preds, 5, 0.4)[0], "snack_ng")

    def test_split_votes_pick_most_common(self):
        preds = [("cup_ok", 0.9)] * 2 + [("cup_ng", 0.8)] * 2 + [("snack_ok", 0.9)]
        self.assertEqual(vote(preds, 5, 0.4)[0], "cup_ok")  # 동률 -> 평균 신뢰도 높은 쪽

    def test_unknown_class_ignored(self):
        preds = [("background", 0.99)] * 4 + [("eraser_ok", 0.6)]
        self.assertEqual(vote(preds, 5, 0.4)[0], "eraser_ok")
        self.assertEqual(vote([("background", 0.99)] * 5, 5, 0.4)[0], UNKNOWN)


class TestClassify(unittest.TestCase):
    def test_discards_stale_frames_and_votes(self):
        cap = FakeCap()
        model = FakeModel([("snack_ok", 0.8)])
        label, conf, vis = classify(model, cap, 5, 0.4)
        self.assertEqual((label, round(conf, 2)), ("snack_ok", 0.8))
        self.assertEqual(cap.grabs, STALE_FRAMES)
        self.assertEqual(model.calls, 5)
        self.assertIsNotNone(vis)

    def test_all_reads_fail(self):
        cap = FakeCap(oks=[False] * 5)
        self.assertEqual(classify(FakeModel([("cup_ok", 0.9)]), cap, 5, 0.4)[0], UNKNOWN)


class TestSerialProtocol(unittest.TestCase):
    def test_line_buffer_handles_split_chunks(self):
        buf = LineBuffer()
        self.assertEqual(buf.feed(b"DET"), [])
        self.assertEqual(buf.feed(b"ECT\r\n\r\nCLE"), ["DETECT"])
        self.assertEqual(buf.feed(b"AR\nDETECT\n"), ["CLEAR", "DETECT"])

    def test_read_lines_from_serial(self):
        self.assertEqual(read_lines(FakeSerial(b"DETECT\n"), LineBuffer()), ["DETECT"])

    def test_encode_label(self):
        # 아두이노 src/main.cpp 는 라벨 문자열을 받는다
        self.assertEqual([encode_result(c) for c in CLASSES], [(c + "\n").encode() for c in CLASSES])
        self.assertEqual(encode_result(UNKNOWN), b"unknown\n")
        self.assertEqual(encode_result("background"), b"unknown\n")

    def test_labels_match_firmware_table(self):
        main_cpp = os.path.join(os.path.dirname(DATA_YAML), "..", "..", "src", "main.cpp")
        if not os.path.exists(main_cpp):
            self.skipTest("src/main.cpp 없음")
        with open(main_cpp, encoding="utf-8") as f:
            src = f.read()
        for label in CLASSES + [UNKNOWN]:
            self.assertIn(f'{{"{label}",', src.replace(" ", ""))

    def test_pick_port(self):
        P = lambda dev, desc, man=None: SimpleNamespace(device=dev, description=desc, manufacturer=man)  # noqa: E731
        self.assertEqual(pick_arduino_port([P("COM1", "통신 포트"), P("COM4", "USB-SERIAL CH340")]), "COM4")
        self.assertEqual(pick_arduino_port([P("COM3", "Something", "Arduino LLC")]), "COM3")
        self.assertEqual(pick_arduino_port([P("COM7", "Bluetooth")]), "COM7")  # 하나뿐이면 그것
        self.assertIsNone(pick_arduino_port([P("COM1", "a"), P("COM2", "b")]))
        self.assertIsNone(pick_arduino_port([]))


class TestResultLog(unittest.TestCase):
    def test_csv_rows_and_summary(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "sub", "log.csv")
            log = ResultLog(path, clock=lambda: 0)
            log.record("eraser_ng", 0.8812)
            log.record("cup_ok", 0.9)
            log.record(UNKNOWN, 0.0)
            log.close()
            with open(path, encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], ["time", "class_no", "class", "verdict", "confidence"])
            self.assertEqual([r[1:] for r in rows[1:]], [
                ["3", "eraser_ng", "불량", "0.881"],
                ["0", "cup_ok", "정상", "0.900"],
                ["-", "unknown", "판정불가", "0.000"],
            ])
            self.assertRegex(rows[1][0], r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$")
            self.assertIn("정상 1개, 불량 1개, 판정불가 1개", log.summary())

    def test_append_keeps_single_header(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "log.csv")
            for _ in range(2):
                log = ResultLog(path)
                log.record("snack_ok", 0.7)
                log.close()
            with open(path, encoding="utf-8-sig") as f:
                lines = f.read().splitlines()
            self.assertEqual(len(lines), 3)
            self.assertTrue(lines[0].startswith("time"))


class TestSerialController(unittest.TestCase):
    def make(self, outputs, log=None):
        ser = FakeSerial()
        slept = []
        ctl = SerialController(FakeModel(outputs), FakeCap(), ser, Args(delay=0.3), log=log, sleep=slept.append)
        return ctl, ser, slept

    def test_detect_replies_label(self):
        ctl, ser, slept = self.make([("eraser_ng", 0.88)])
        ctl.handle("READY")
        ctl.handle("CLEAR")
        self.assertEqual(ser.written, b"")  # DETECT 가 아니면 판정하지 않음
        ctl.handle("DETECT")
        self.assertEqual(ser.written, b"eraser_ng\n")
        self.assertEqual(slept, [0.3])
        self.assertEqual(ctl.status, "eraser_ng 불량 (0.88)")
        self.assertEqual(ctl.color, display.RED)

    def test_clear_resets_status(self):
        ctl, ser, _ = self.make([("cup_ok", 0.9)])
        ctl.handle("DETECT")
        self.assertEqual(ctl.color, display.GREEN)
        ctl.handle("RESULT cup_ok")  # 아두이노 확인 메시지는 출력만
        ctl.handle("CLEAR")
        self.assertEqual((ctl.status, ctl.color), ("waiting...", display.WHITE))
        self.assertEqual(ser.written, b"cup_ok\n")

    def test_nothing_detected_sends_unknown(self):
        ctl, ser, _ = self.make([(None, 0.0)])
        ctl.handle("DETECT")
        self.assertEqual(ser.written, b"unknown\n")
        self.assertEqual(ctl.status, "unknown 판정불가")

    def test_each_detect_is_logged(self):
        with tempfile.TemporaryDirectory() as d:
            log = ResultLog(os.path.join(d, "log.csv"))
            ctl, ser, _ = self.make([("snack_ok", 0.9)], log=log)
            for msg in ["DETECT", "CLEAR", "DETECT", "CLEAR"]:
                ctl.handle(msg)
            log.close()
            self.assertEqual(log.counts["정상"], 2)
            self.assertEqual(ser.written, b"snack_ok\nsnack_ok\n")


class TestPreprocess(unittest.TestCase):
    """capture.py 로 찍은 학습 사진과 같은 모양(640x480, 흑백 3채널)이 되는지"""

    def test_16_9_is_center_cropped(self):
        frame = np.zeros((720, 1280, 3), np.uint8)
        frame[:, :160] = 255          # 4:3 으로 자르면 잘려 나갈 왼쪽 띠
        frame[:, 160:1120, 2] = 200   # 남는 가운데 (빨강)
        out = to_training_shape(frame)
        self.assertEqual(out.shape, (480, 640, 3))
        self.assertLess(int(out[:, :5].max()), 255)  # 흰 띠가 사라짐
        self.assertTrue((out[..., 0] == out[..., 2]).all())  # 흑백

    def test_already_training_shape_unchanged(self):
        gray = np.random.default_rng(0).integers(0, 255, (480, 640), dtype=np.uint8)
        frame = np.stack([gray] * 3, axis=2)
        self.assertTrue((to_training_shape(frame) == frame).all())

    def test_tall_frame(self):
        self.assertEqual(to_training_shape(np.zeros((800, 600, 3), np.uint8)).shape, (480, 640, 3))


class TestResultColor(unittest.TestCase):
    def test_colors(self):
        self.assertEqual(display.result_color("cup_ok"), display.GREEN)
        self.assertEqual(display.result_color("snack_ng"), display.RED)
        self.assertEqual(display.result_color(UNKNOWN), display.RED)


if __name__ == "__main__":
    unittest.main()
