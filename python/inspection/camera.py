"""영상 입력.

  open_camera(index)        : 실제 웹캠
  ImageFolderCamera(folder) : 폴더의 사진을 카메라처럼 돌려주는 가짜 카메라
                              (웹캠/실물 없이 모델·시뮬레이터 연동을 확인할 때 사용)

두 객체 모두 read() / grab() / release() 를 제공하므로 나머지 코드는 구분하지 않는다.
read() 가 돌려주는 프레임은 학습 사진과 같은 모양(640x480, 흑백 3채널)으로 맞춰져 있다.
"""

import glob
import os
import sys

import cv2
import numpy as np

from .config import FRAME_H, FRAME_W, GRAYSCALE

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp") # 분석할 파일 유형


def to_training_shape(frame, w=FRAME_W, h=FRAME_H, gray=GRAYSCALE):
    """training_model/capture.py 와 같은 전처리.

    비율이 4:3이 아니면 가운데를 4:3으로 잘라낸 뒤 640x480으로 축소 (찌그러짐 방지),
    학습 카메라가 흑백이므로 흑백으로 바꾼 뒤 다시 3채널로 (모델 입력은 3채널).
    """
    fh, fw = frame.shape[:2]
    if fw * h > fh * w:  # 가로가 더 김 (예: 16:9)
        nw = fh * w // h
        frame = frame[:, (fw - nw) // 2:(fw - nw) // 2 + nw]
    elif fw * h < fh * w:
        nh = fw * h // w
        frame = frame[(fh - nh) // 2:(fh - nh) // 2 + nh]
    if frame.shape[1] != w or frame.shape[0] != h:
        frame = cv2.resize(frame, (w, h), interpolation=cv2.INTER_AREA)
    if gray and frame.ndim == 3:
        frame = cv2.cvtColor(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
    return frame


class Camera:
    """cv2.VideoCapture 를 감싸 read() 결과를 학습 사진 모양으로 바꾼다."""

    def __init__(self, cap):
        self.cap = cap

    def isOpened(self):
        return self.cap.isOpened()

    def read(self):
        ok, frame = self.cap.read()
        return (ok, to_training_shape(frame)) if ok else (False, None)

    def grab(self):
        return self.cap.grab()

    def release(self):
        self.cap.release()


def open_camera(index):
    cap = cv2.VideoCapture(index, cv2.CAP_DSHOW) if os.name == "nt" else cv2.VideoCapture(index)
    if not cap.isOpened():
        sys.exit(f"[오류] 카메라 {index} 를 열 수 없습니다. --camera 0 등으로 바꿔 보세요.")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_W)   # 학습 사진 촬영(capture.py)과 같은 해상도 요청
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_H)
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if (w, h) != (FRAME_W, FRAME_H):
        print(f"[카메라] {w}x{h} 로 동작 -> 4:3 가운데 자르기 후 {FRAME_W}x{FRAME_H} 로 맞춥니다.")
    return Camera(cap)


class ImageFolderCamera:
    """사진 폴더를 카메라처럼. next_image()/prev_image() 로 보여줄 사진을 바꾼다."""

    def __init__(self, folder):
        self.paths = sorted(
            p for p in glob.glob(os.path.join(folder, "*")) if p.lower().endswith(IMAGE_EXTS)
        )
        if not self.paths:
            sys.exit(f"[오류] 사진이 없습니다: {folder}")
        self.index = 0
        self._frame = None
        self._load()

    def _load(self):
        # cv2.imread 는 한글 경로를 못 읽으므로 imdecode 사용
        data = np.fromfile(self.paths[self.index], dtype=np.uint8)
        frame = cv2.imdecode(data, cv2.IMREAD_COLOR)
        self._frame = None if frame is None else to_training_shape(frame)
        print(f"[가짜 카메라] {self.index + 1}/{len(self.paths)} {self.name}")

    @property
    def name(self):
        return os.path.basename(self.paths[self.index])

    def next_image(self, step=1):
        self.index = (self.index + step) % len(self.paths)
        self._load()

    def prev_image(self):
        self.next_image(-1)

    # ---- cv2.VideoCapture 호환 ----
    def isOpened(self):
        return True

    def read(self):
        if self._frame is None:
            return False, None
        return True, self._frame.copy()

    def grab(self):
        return True

    def release(self):
        pass
