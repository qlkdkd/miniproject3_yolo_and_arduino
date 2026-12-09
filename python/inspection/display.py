"""OpenCV 화면 표시 (실시간 카메라 창, 상태 글자, 결과 색)."""

import time

import cv2

from .config import UNKNOWN

WINDOW = "camera 1 - live"
RESULT_WINDOW = "last result"

WHITE = (255, 255, 255)
YELLOW = (0, 255, 255)
GREEN = (0, 255, 0)
RED = (0, 0, 255)


def result_color(label):
    """불량(_ng)/판정불가는 빨강, 정상(_ok)은 초록 (BGR)."""
    return RED if label == UNKNOWN or label.endswith("_ng") else GREEN


def open_window():
    """실행하자마자 카메라 창을 만들고 맨 앞으로"""
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW, 960, 600)
    cv2.moveWindow(WINDOW, 40, 40)
    try:
        cv2.setWindowProperty(WINDOW, cv2.WND_PROP_TOPMOST, 1)
    except cv2.error:
        pass


def window_closed():
    """창의 X 버튼으로 닫았는지"""
    try:
        return cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1
    except cv2.error:
        return True


def draw(frame, text, color, model=None):
    """카메라 화면 실시간 표시. model이 있으면 매 프레임 탐지 박스도 그림"""
    if frame is None:
        return
    view = frame
    if model is not None:
        _, _, view = model.predict(frame)
    view = view.copy()
    cv2.rectangle(view, (0, 0), (view.shape[1], 40), (0, 0, 0), -1)
    cv2.putText(view, text, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
    cv2.imshow(WINDOW, view)


def show_result(shot):
    """마지막 분류에 쓴 프레임(탐지 박스 포함)을 별도 창에 표시"""
    if shot is not None:
        cv2.imshow(RESULT_WINDOW, shot)


def show_for(cap, seconds, text):
    """시간이 걸리는 작업(아두이노 리셋 대기 등) 동안에도 카메라 화면 유지"""
    end = time.time() + seconds
    while time.time() < end:
        ok, frame = cap.read()
        if ok:
            draw(frame, text, YELLOW)
        cv2.waitKey(1)


def poll_key():
    """창 이벤트 처리 + 눌린 키 (없으면 -1 & 0xFF = 255)"""
    return cv2.waitKey(1) & 0xFF


def close_all():
    cv2.destroyAllWindows()
