"""여러 프레임 분류 결과를 다수결로 하나의 라벨로 정한다.

  classify(model, cap, ...)  : 카메라에서 프레임을 읽어 model.predict 후 vote
  vote(predictions, ...)     : 순수 함수 (카메라/모델 없이 단위 테스트 가능)
"""

from collections import defaultdict

import numpy as np

from .config import STALE_FRAMES, UNKNOWN, VALID_LABELS


def vote(predictions, n_frames, threshold):
    """predictions: [(label | None, conf), ...] -> (label, conf)

    규칙 (과제 요구사항: 6클래스 중 하나로 판정, 아무것도 검출되지 않을 때만 판정불가)
      - label 이 None(박스 없음)이거나 conf < threshold 이거나 6클래스 밖인 프레임은 버림
      - 남은 것이 하나도 없으면 unknown
      - 남은 것 중 가장 많이 나온 라벨 (동률이면 평균 신뢰도가 높은 쪽)
      - 반환 conf 는 선택된 라벨의 평균 신뢰도
    n_frames 는 예전 과반 규칙과의 호환을 위해 인자로만 남아 있다.
    """
    confs = defaultdict(list)
    for label, conf in predictions:
        if label in VALID_LABELS and conf >= threshold:
            confs[label].append(conf)

    if not confs:
        return UNKNOWN, 0.0

    label = max(confs, key=lambda k: (len(confs[k]), np.mean(confs[k])))
    return label, float(np.mean(confs[label]))


def classify(model, cap, n_frames, threshold):
    """DETECT 를 받았을 때만 호출: 카메라 프레임 n_frames 장을 분류해 다수결. (라벨, 신뢰도, 마지막 표시용 프레임) 반환"""
    for _ in range(STALE_FRAMES):  # 카메라 버퍼에 쌓인 오래된 프레임 버리기
        cap.grab()

    predictions = []
    vis = None
    for _ in range(n_frames):
        ok, f = cap.read()
        if not ok:
            continue  # 읽기 실패 프레임은 '표 없음'
        label, conf, vis = model.predict(f)
        predictions.append((label, conf))

    label, conf = vote(predictions, n_frames, threshold)
    return label, conf, vis
