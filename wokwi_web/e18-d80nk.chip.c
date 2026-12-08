// E18-D80NK 적외선 근접 센서 (Wokwi 커스텀 칩)
//
// 실물 센서처럼 NPN 오픈 컬렉터로 동작한다.
//   물체가 Threshold 거리 이내  → OUT 을 LOW 로 당김 (OUTPUT_LOW)
//   물체 없음                  → OUT 을 놓음 (INPUT, 하이 임피던스)
//                                → 아두이노의 INPUT_PULLUP 이 HIGH 로 만든다
//
// 시뮬레이터에서 칩을 클릭하면 Distance / Threshold 슬라이더가 나온다.
#include "wokwi-api.h"
#include <stdlib.h>

typedef struct {
  pin_t pin_out;
  uint32_t distance_attr;
  uint32_t threshold_attr;
  int detected;  // -1: 아직 모름, 0: 없음, 1: 감지
} chip_state_t;

static void update_output(chip_state_t *chip) {
  uint32_t dist = attr_read(chip->distance_attr);
  uint32_t thresh = attr_read(chip->threshold_attr);
  int detected = dist <= thresh ? 1 : 0;
  if (detected == chip->detected) return;

  chip->detected = detected;
  pin_mode(chip->pin_out, detected ? OUTPUT_LOW : INPUT);
}

static void on_timer(void *user_data) {
  update_output((chip_state_t *)user_data);
}

void chip_init(void) {
  chip_state_t *chip = malloc(sizeof(chip_state_t));
  chip->pin_out = pin_init("OUT", INPUT);
  chip->distance_attr = attr_init("distance", 50);
  chip->threshold_attr = attr_init("threshold", 20);
  chip->detected = -1;

  // 부팅 순간부터 올바른 상태를 내보낸다 (아두이노 setup() 이 바로 읽음)
  update_output(chip);

  const timer_config_t timer_config = {
    .callback = on_timer,
    .user_data = chip,
  };
  timer_t timer = timer_init(&timer_config);
  timer_start(timer, 10000, true);  // 10ms 마다 슬라이더 값 확인
}
