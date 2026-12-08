// 센서 배선 진단용 펌웨어 (env:pinscan 에서만 빌드됨)
//   pio run -e pinscan  → wokwi.toml 의 firmware 경로를 .pio/build/pinscan/ 로 바꿔 실행 (끝나면 uno 로 복구)
// 0.2초마다 D2 상태와, 내부 풀업 상태에서 LOW 로 떨어진 핀 목록을 보낸다.
// 센서(오픈 컬렉터)는 감지 시 OUT 을 LOW 로 당기므로, 물체를 댔을 때
// LOW 가 되는 핀이 센서 OUT 이 실제로 꽂힌 핀이다.
#ifdef PIN_SCAN
#include <Arduino.h>

// LED 핀(3,4,5,6)과 시리얼(0,1)은 제외
const uint8_t SCAN_PINS[] = {2, 7, 8, 9, 10, 11, 12, 13, A0, A1, A2, A3, A4, A5};
const uint8_t SCAN_COUNT = sizeof(SCAN_PINS);

void setup() {
  Serial.begin(9600);
  for (uint8_t i = 0; i < SCAN_COUNT; i++) pinMode(SCAN_PINS[i], INPUT_PULLUP);
}

void printPinName(uint8_t pin) {
  if (pin >= A0) {
    Serial.print('A');
    Serial.print(pin - A0);
  } else {
    Serial.print('D');
    Serial.print(pin);
  }
}

void loop() {
  Serial.print("D2=");
  Serial.print(digitalRead(2) == LOW ? "LOW(detect)" : "HIGH(none)");
  Serial.print("  LOW pins:");
  bool any = false;
  for (uint8_t i = 0; i < SCAN_COUNT; i++) {
    if (digitalRead(SCAN_PINS[i]) == LOW) {
      Serial.print(' ');
      printPinName(SCAN_PINS[i]);
      any = true;
    }
  }
  if (!any) Serial.print(" none");
  Serial.println();
  delay(200);
}
#endif
