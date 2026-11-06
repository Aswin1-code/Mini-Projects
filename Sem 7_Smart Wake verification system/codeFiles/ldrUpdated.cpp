#define LDR_PIN 35

void setup() {
  Serial.begin(115200);

  pinMode(LDR_PIN, INPUT);

  Serial.println("LM393 LDR Digital Detection");
  Serial.println("---------------------------");
}

void loop() {

  int sensorState = digitalRead(LDR_PIN);

  if (sensorState == LOW) {
    Serial.println("Logic LOW (0) - DARK");
  }
  else {
    Serial.println("Logic HIGH (1) - BRIGHT");
  }

  delay(500);
}