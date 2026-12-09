"""실제 모델(python/model/*.pt) + 검증 사진으로 분류 파이프라인 확인.

카메라 대신 ImageFolderCamera 로 training_model/yolo_dataset/images/val 사진을 넣고
classify() 결과가 파일 이름의 정답 라벨(cup_ok_12.jpg -> cup_ok)과 맞는지 센다.
ultralytics 나 모델/사진이 없으면 건너뛴다.

실행 (python 폴더에서):
  py -m unittest tests.test_model_integration -v
"""

import contextlib
import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # python/
sys.path.insert(0, ROOT)

from inspection.config import DEFAULT_THRESHOLD, MODEL_DIR  # noqa: E402

VAL_DIR = os.path.join(os.path.dirname(ROOT), "training_model", "yolo_dataset", "images", "val")
MIN_ACCURACY = 0.8

try:
    import ultralytics  # noqa: F401
    HAVE_YOLO = True
except ImportError:
    HAVE_YOLO = False


@unittest.skipUnless(HAVE_YOLO and os.path.isdir(VAL_DIR), "ultralytics 또는 검증 사진 없음")
class TestModelOnValImages(unittest.TestCase):
    def test_accuracy(self):
        from inspection.camera import ImageFolderCamera
        from inspection.model import Model
        from inspection.voting import classify

        with contextlib.redirect_stdout(io.StringIO()):
            model = Model(MODEL_DIR, conf=DEFAULT_THRESHOLD)
            cam = ImageFolderCamera(VAL_DIR)

        correct, wrong = 0, []
        for _ in range(len(cam.paths)):
            truth = cam.name.rsplit("_", 1)[0]
            label, conf, _ = classify(model, cam, 1, DEFAULT_THRESHOLD)  # 같은 사진이므로 1프레임이면 충분
            if label == truth:
                correct += 1
            else:
                wrong.append(f"{cam.name}: {label} ({conf:.2f})")
            with contextlib.redirect_stdout(io.StringIO()):
                cam.next_image()

        acc = correct / len(cam.paths)
        print(f"\n[통합] 검증 사진 {len(cam.paths)}장 정확도 {acc:.1%}")
        for w in wrong:
            print("   틀림:", w)
        self.assertGreaterEqual(acc, MIN_ACCURACY)


if __name__ == "__main__":
    unittest.main()
