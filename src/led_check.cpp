// LED 단독 점검용 펌웨어 (env:ledcheck 에서만 빌드됨). 센서·노트북과 상관없이 동작.
//   pio run -e ledcheck  → wokwi.toml 의 firmware 경로를 .pio/build/ledcheck/ 로 바꿔 실행 (끝나면 uno 로 복구)
// 순서: D3(대기) → D4(빨강) → D6(초록) → D5(파랑) 각 1초 켜짐, 이어서 각 1초 깜빡임, 마지막에 전부 1초 켜짐. 반복.
#ifdef LED_CHECK
#include <Arduino.h>

const uint8_t PINS[] = {3, 4, 6, 5};  // diagram.json 회로 기준
const char *NAMES[] = {"D3 IDLE", "D4 RED", "D6 GREEN", "D5 BLUE"};
const uint8_t COUNT = sizeof(PINS);

void allOff() {
  for (uint8_t i = 0; i < COUNT; i++) digitalWrite(PINS[i], LOW);
}

void setup() {
  Serial.begin(9600);
  for (uint8_t i = 0; i < COUNT; i++) pinMode(PINS[i], OUTPUT);
  allOff();
}

void loop() {
  for (uint8_t i = 0; i < COUNT; i++) {  // 하나씩 켜짐
    allOff();
    Serial.print(NAMES[i]);
    Serial.println(" ON");
    digitalWrite(PINS[i], HIGH);
    delay(1000);
  }
  for (uint8_t i = 0; i < COUNT; i++) {  // 하나씩 깜빡임
    allOff();
    Serial.print(NAMES[i]);
    Serial.println(" BLINK");
    for (uint8_t k = 0; k < 4; k++) {
      digitalWrite(PINS[i], HIGH);
      delay(125);
      digitalWrite(PINS[i], LOW);
      delay(125);
    }
  }
  Serial.println("ALL ON");  // 전부 켜짐
  for (uint8_t i = 0; i < COUNT; i++) digitalWrite(PINS[i], HIGH);
  delay(1000);
  allOff();
  delay(500);
}
#endif
