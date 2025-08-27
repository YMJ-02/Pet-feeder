// 필요한 라이브러리를 모두 포함합니다.
#include <Servo.h>
#include "DHT.h"
#include "HX711.h"

// --- 핀 번호 정의 ---
#define SERVO_PIN 9
#define BUZZER_PIN 8
#define DHTPIN 2
#define DHTTYPE DHT11

// --- 무게 센서 핀 정의 ---
#define LOADCELL_DOUT_PIN 6
#define LOADCELL_SCK_PIN 7

// --- [신규] 초음파 센서 핀 정의 ---
#define TRIG_PIN 10
#define ECHO_PIN 11

// --- 객체 생성 ---
Servo feederServo;
DHT dht(DHTPIN, DHTTYPE);
HX711 scale;

// --- 무게 센서 설정을 위한 변수 ---
// 이 값은 scale.get_units()의 기본 스케일로 사용됩니다.
float calibration_factor = -7050;

// --- [신규] 사료 잔량 계산을 위한 상수 ---
const int CONTAINER_HEIGHT_EMPTY_CM = 15; // 사료통이 비었을 때 센서-바닥 거리 (cm)
const int CONTAINER_HEIGHT_FULL_CM = 1;   // [수정] 사료통이 가득 찼을 때 센서-사료 표면 거리 (cm)

// --- 시간 제어를 위한 변수 ---
unsigned long previousMillis = 0;
const long interval = 5000; // 센서 값 읽기 간격 (5초)

void setup() {
  Serial.begin(9600);
  Serial.println("Arduino Feeder & Sensor System with Ultrasonic Sensor Started");

  // 서보모터, 부저, DHT 센서 초기화
  feederServo.attach(SERVO_PIN);
  feederServo.write(0);
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW);
  dht.begin();

  // 무게 센서 초기화
  scale.begin(LOADCELL_DOUT_PIN, LOADCELL_SCK_PIN);
  scale.set_scale(calibration_factor);
  scale.tare();
  Serial.println("Weight sensor initialized and tared.");

  // --- [신규] 초음파 센서 핀 모드 설정 ---
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  Serial.println("Ultrasonic sensor initialized.");
}

void loop() {
  // --- 1. 홈어시스턴트(파이썬)로부터 오는 명령 처리 ---
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();

    if (cmd.startsWith("FEED:")) {
      int targetWeight = cmd.substring(cmd.indexOf(':') + 1).toInt();
      Serial.print("Target weight received: ");
      Serial.print(targetWeight);
      Serial.println("g");
      feedPetByWeight(targetWeight);
    } else if (cmd == "WARN") {
      beepBuzzer();
    }
  }

  // --- 2. 5초마다 모든 센서 값 전송 ---
  unsigned long currentMillis = millis();
  if (currentMillis - previousMillis >= interval) {
    previousMillis = currentMillis;
    
    // 온습도 값 읽기
    float h = dht.readHumidity();
    float t = dht.readTemperature();

    // [신규] 사료 잔량(%) 값 읽기
    int foodLevel = readFoodLevel();

    if (isnan(h) || isnan(t)) {
      Serial.println("Failed to read from DHT sensor!");
      // 온습도 센서가 실패해도 사료 잔량은 보내도록 return 제거
    }
    
    // [수정] 모든 센서 값을 한 줄에 전송 (T:온도, H:습도, L:사료잔량)
    Serial.print("T:");
    Serial.print(t);
    Serial.print(",H:");
    Serial.print(h);
    Serial.print(",L:");
    Serial.println(foodLevel);
  }
}

// [신규] 초음파 센서로 거리를 측정하고 사료 잔량을 %로 계산하는 함수
int readFoodLevel() {
  // 1. 초음파 발사
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  // 2. 돌아온 초음파 시간 측정
  long duration = pulseIn(ECHO_PIN, HIGH, 30000); // 최대 30ms까지 기다림 (타임아웃)

  // 3. 시간을 거리(cm)로 변환
  float distance = duration * 0.034 / 2;

  // 4. 거리를 사료 잔량(%)으로 변환
  // map(현재값, 입력최소, 입력최대, 출력최소, 출력최대)
  // 거리가 '가득'에 가까울수록(숫자가 작을수록) 100%가 되고,
  // 거리가 '비었음'에 가까울수록(숫자가 클수록) 0%가 됩니다.
  int levelPercentage = map(distance, CONTAINER_HEIGHT_EMPTY_CM, CONTAINER_HEIGHT_FULL_CM, 0, 100);

  // 5. 계산된 값이 0~100 범위를 벗어나지 않도록 보정
  levelPercentage = constrain(levelPercentage, 0, 100);

  return levelPercentage;
}

// 무게(g)를 기준으로 사료를 배급하는 함수
void feedPetByWeight(int targetWeight) {
  Serial.println("Starting feeding process...");

  feederServo.write(10);
  delay(500);

  scale.tare();
  Serial.println("Scale tared. Dispensing food...");

  while (true) {
    // 1. 센서에서 측정된 값을 읽습니다. (이전의 "저울 표시값")
    float measuredWeight = scale.get_units();

    // 2. [수정] 제공된 보정 공식을 적용하여 실제 무게를 계산합니다.
    // 실제 무게 = (저울 표시값 + 0.0552) / 0.0632
    float realWeight = (measuredWeight + 0.0552) / 0.0632;

    if (realWeight < 0) {
      realWeight = 0;
    }

    // 시리얼 모니터에는 보정된 실제 무게를 출력합니다.
    Serial.print("Current weight: ");
    Serial.print(realWeight, 1); // 보정된 무게 출력
    Serial.print("g / Target: ");
    Serial.print(targetWeight);
    Serial.println("g");

    // 목표 무게와 보정된 실제 무게를 비교합니다.
    if (realWeight >= targetWeight) {
      Serial.println("Target weight reached.");
      break;
    }
    delay(100);
  }

  feederServo.write(0);
  Serial.println("Feeding process finished. Servo closed.");
  delay(500);
}

// 부저를 울리는 함수
void beepBuzzer() {
  digitalWrite(BUZZER_PIN, HIGH);
  delay(1500);
  digitalWrite(BUZZER_PIN, LOW);
}
