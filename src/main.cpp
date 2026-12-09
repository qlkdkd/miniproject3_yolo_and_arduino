#include <Arduino.h>

/*
 * E18-D80NK 물체 감지 + 카메라(PC 파이썬) 분류 결과 LED 표시
 *
 * 흐름
 *   1) 센서(D2)가 물체 감지  -> D13 ON, D12 OFF, PC로 "DETECT" 전송
 *   2) PC(python/classifier.py)가 카메라1로 찍고 학습 모델로 분류 -> 라벨 한 줄 회신
 *   3) 라벨에 맞는 LED ON (판별불가/응답 없음 -> D11)
 *   4) 물체가 사라지면 D12 ON, D13 OFF, 결과 LED 모두 OFF, PC로 "CLEAR" 전송
 *
 * E18-D80NK: 갈색=5V, 파랑=GND, 검정=OUT(D2). NPN 출력이라 물체 있으면 LOW.
 */

// ---- 핀 ----
const uint8_t PIN_SENSOR      = 2;
const uint8_t PIN_LED_PRESENT = 13;  // 물체 있음
const uint8_t PIN_LED_ABSENT  = 12;  // 물체 없음

const uint8_t PIN_CUP_NG      = 9;
const uint8_t PIN_CUP_OK      = 10;
const uint8_t PIN_ERASER_NG   = 6;
const uint8_t PIN_ERASER_OK   = 7;
const uint8_t PIN_SNACK_NG    = 3;
const uint8_t PIN_SNACK_OK    = 4;
const uint8_t PIN_UNKNOWN     = 11;  // 판별불가

// ---- 라벨 <-> 핀 매핑 (모델 labels.txt의 클래스 이름과 동일해야 함) ----
struct LabelPin {
  const char *label;
  uint8_t pin;
};

const LabelPin LABELS[] = {
  {"cup_ng",    PIN_CUP_NG},
  {"cup_ok",    PIN_CUP_OK},
  {"eraser_ng", PIN_ERASER_NG},
  {"eraser_ok", PIN_ERASER_OK},
  {"snack_ng",  PIN_SNACK_NG},
  {"snack_ok",  PIN_SNACK_OK},
  {"unknown",   PIN_UNKNOWN},
};
const uint8_t LABEL_COUNT = sizeof(LABELS) / sizeof(LABELS[0]);

// ---- 설정 ----
// 센서 떨림(채터링) 제거: 이 시간 동안 같은 상태가 유지돼야 바뀐 걸로 인정
const unsigned long PRESENT_STABLE_MS = 300;  // 물체 있음 판정
const unsigned long ABSENT_STABLE_MS  = 800;  // 물체 없음 판정 (길게 잡아 깜빡임 방지)
const unsigned long RESULT_TIMEOUT_MS = 5000; // PC 응답 없으면 판별불가

// ---- 상태 ----
bool objectPresent = false;
bool lastRawPresent = false;
unsigned long lastRawChange = 0;

bool waitingResult = false;
unsigned long detectTime = 0;

char rxBuf[32];
uint8_t rxLen = 0;


void clearResultLeds() {
  /*LED 상태 초기화*/
  for (uint8_t i = 0; i < LABEL_COUNT; i++) {
    digitalWrite(LABELS[i].pin, LOW);
  }
}


void showResult(const char *label) {
  /*판정 결과가 들어오면 LED 작동*/  
  clearResultLeds();
  for (uint8_t i = 0; i < LABEL_COUNT; i++) {
    if (strcmp(label, LABELS[i].label) == 0) {
      digitalWrite(LABELS[i].pin, HIGH);
      Serial.print(F("RESULT "));
      Serial.println(label);
      return;
    }
  }
  // 모르는 라벨이면 판별불가
  digitalWrite(PIN_UNKNOWN, HIGH);
  Serial.print(F("RESULT unknown ("));
  Serial.print(label);
  Serial.println(F(")"));
}


void updatePresenceLeds() {
  /*물체가 있는지 없는지에 따라 LED 키거나 끄기*/
  digitalWrite(PIN_LED_PRESENT, objectPresent ? HIGH : LOW);
  digitalWrite(PIN_LED_ABSENT,  objectPresent ? LOW  : HIGH);
}


void handleSensor() {
  /*광센서가 감지되었을 경우에만 작동하도록 하는 함수*/
  bool rawPresent = (digitalRead(PIN_SENSOR) == LOW);  // NPN: 감지 시 LOW
  unsigned long now = millis();

  if (rawPresent != lastRawPresent) {
    lastRawPresent = rawPresent;
    lastRawChange = now;
  }
  unsigned long stableMs = rawPresent ? PRESENT_STABLE_MS : ABSENT_STABLE_MS;
  if (now - lastRawChange < stableMs || rawPresent == objectPresent) {
    return;
  }

  // 광센서 상태 갱신
  objectPresent = rawPresent;
  updatePresenceLeds();
  clearResultLeds();

  if (objectPresent) {
    waitingResult = true;
    detectTime = now;
    Serial.println(F("DETECT"));
  } else {
    waitingResult = false;
    Serial.println(F("CLEAR"));
  }
}

void handleSerial() {
  /*시리얼 통신상태 다루는 함수*/
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      rxBuf[rxLen] = '\0';
      if (rxLen > 0 && objectPresent) {
        showResult(rxBuf);
        waitingResult = false;
      }
      rxLen = 0;
    } else if (rxLen < sizeof(rxBuf) - 1) {
      rxBuf[rxLen++] = c;
    }
  }
}

void handleTimeout() {
  if (waitingResult && millis() - detectTime > RESULT_TIMEOUT_MS) {
    waitingResult = false;
    showResult("unknown");
  }
}

void setup() {
  /*핀 설정*/
  Serial.begin(9600);

  pinMode(PIN_SENSOR, INPUT_PULLUP);  // E18-D80NK 오픈컬렉터 출력용 풀업
  pinMode(PIN_LED_PRESENT, OUTPUT);
  pinMode(PIN_LED_ABSENT, OUTPUT);
  for (uint8_t i = 0; i < LABEL_COUNT; i++) {
    pinMode(LABELS[i].pin, OUTPUT);
  }

  clearResultLeds();
  objectPresent = lastRawPresent = (digitalRead(PIN_SENSOR) == LOW);
  updatePresenceLeds();

  Serial.println(F("READY"));
  if (objectPresent) {
    waitingResult = true;
    detectTime = millis();
    Serial.println(F("DETECT"));
  }
}

void loop() {
  /*루프*/
  handleSensor();
  handleSerial();
  handleTimeout();
}
