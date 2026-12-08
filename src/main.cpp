#if !defined(PIN_SCAN) && !defined(LED_CHECK)  // 진단 펌웨어(env:pinscan) 빌드 때는 제외
#include <Arduino.h>

// ─────────────────────────────────────────────────────────────
// E18-D80NK 물체 감지 + 노트북(카메라/학습모델) 판정 결과 표시
//
// 센서: 갈색 = 5V, 파랑 = GND, 검정(OUT) = D2  (감지 시 LOW)
//
// 시리얼 프로토콜 (9600bps, 한 줄 단위 ASCII)
//   아두이노 → 노트북 : "DETECTED"  물체가 들어옴 (카메라 판정 요청)
//                       "CLEAR"     물체가 빠짐
//   노트북 → 아두이노 : "A_ok" "A_ng" "B_ok" "B_ng" "C_ok" "C_ng"
//   아두이노 응답      : "ACK <결과>" / "ERR <받은값>"
//
// LED
//   물체 없음 : D11 켜짐
//   A_ok : D8(빨강) 켜짐    A_ng : D8 깜빡임
//   B_ok : D7(초록) 켜짐    B_ng : D7 깜빡임
//   C_ok : D5(파랑) 켜짐    C_ng : D5 깜빡임
// ─────────────────────────────────────────────────────────────

const int SENSOR_PIN = 2;
const int LED_IDLE = 11;  // 물체 없음 표시
const int LED_A = 8;      // 빨강
const int LED_B = 7;      // 초록
const int LED_C = 5;      // 파랑

const unsigned long DETECT_MS = 50;    // 감지 신호가 이 시간 유지되면 "물체 있음"
const unsigned long RELEASE_MS = 500;  // 감지 신호가 이 시간 계속 없어야 "물체 없음"
                                       // (순간적으로 끊겨도 판정 결과 LED 유지)
const unsigned long BLINK_MS = 250;    // 불량 표시 깜빡임 주기(반주기)

bool objectPresent = false;
bool lastReading = false;
unsigned long readingChangedAt = 0;

int resultPin = -1;      // 판정 결과를 표시할 LED 핀 (-1: 없음)
bool resultBlink = false;
bool blinkOn = false;
unsigned long lastBlinkAt = 0;

char rxBuf[16];
uint8_t rxLen = 0;

void clearResult() {
  resultPin = -1;
  resultBlink = false;
  digitalWrite(LED_A, LOW);
  digitalWrite(LED_B, LOW);
  digitalWrite(LED_C, LOW);
}

void setObjectPresent(bool present) {
  objectPresent = present;
  clearResult();
  digitalWrite(LED_IDLE, present ? LOW : HIGH);
  Serial.println(present ? "DETECTED" : "CLEAR");
}

// "A_ok" 같은 판정 결과를 LED에 반영. 형식이 틀리면 false
bool applyResult(const char *msg) {
  if (strlen(msg) != 4 || msg[1] != '_') return false;

  int pin;
  switch (msg[0]) {
    case 'A': pin = LED_A; break;
    case 'B': pin = LED_B; break;
    case 'C': pin = LED_C; break;
    default: return false;
  }

  bool ng;
  if (strcmp(msg + 2, "ok") == 0) ng = false;
  else if (strcmp(msg + 2, "ng") == 0) ng = true;
  else return false;

  clearResult();
  resultPin = pin;
  resultBlink = ng;
  blinkOn = true;
  lastBlinkAt = millis();
  digitalWrite(pin, HIGH);
  return true;
}

void handleLine(const char *line) {
  if (line[0] == '\0') return;

  if (!objectPresent) {
    // 물체가 이미 빠졌으면 늦게 온 결과는 무시
    Serial.print("ERR no object ");
    Serial.println(line);
    return;
  }

  if (applyResult(line)) {
    Serial.print("ACK ");
  } else {
    Serial.print("ERR ");
  }
  Serial.println(line);
}

void readSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      rxBuf[rxLen] = '\0';
      handleLine(rxBuf);
      rxLen = 0;
    } else if (rxLen < sizeof(rxBuf) - 1) {
      rxBuf[rxLen++] = c;
    }
  }
}

void readSensor() {
  bool reading = (digitalRead(SENSOR_PIN) == LOW);  // LOW = 물체 감지
  unsigned long now = millis();

  if (reading != lastReading) {
    lastReading = reading;
    readingChangedAt = now;
  }
  unsigned long holdMs = reading ? DETECT_MS : RELEASE_MS;
  if (reading != objectPresent && now - readingChangedAt >= holdMs) {
    setObjectPresent(reading);
  }
}

void updateBlink() {
  if (resultPin < 0 || !resultBlink) return;

  unsigned long now = millis();
  if (now - lastBlinkAt >= BLINK_MS) {
    lastBlinkAt = now;
    blinkOn = !blinkOn;
    digitalWrite(resultPin, blinkOn ? HIGH : LOW);
  }
}

void setup() {
  Serial.begin(9600);

  pinMode(SENSOR_PIN, INPUT_PULLUP);  // 오픈 컬렉터 출력이므로 내부 풀업
  pinMode(LED_IDLE, OUTPUT);
  pinMode(LED_A, OUTPUT);
  pinMode(LED_B, OUTPUT);
  pinMode(LED_C, OUTPUT);

  // 부팅 시 현재 상태를 바로 반영하고 노트북에 알림
  lastReading = (digitalRead(SENSOR_PIN) == LOW);
  readingChangedAt = millis();
  setObjectPresent(lastReading);
}

void loop() {
  readSensor();
  readSerial();
  updateBlink();
}
#endif  // PIN_SCAN
