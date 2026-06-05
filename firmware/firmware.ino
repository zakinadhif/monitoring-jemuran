// firmware.ino - Sistem Monitoring Jemuran
// Kelompok 1 - Sensor Hujan + LED + Buzzer + Serial

#define SENSOR_PIN    A0
#define LED_MERAH     5
#define LED_KUNING    6
#define LED_HIJAU     3
#define BUZZER_PIN    8
#define BAUD_RATE     9600
#define READ_INTERVAL 2000   // ms

int threshold_hujan   = 400;
int threshold_gerimis = 700;
unsigned long lastRead = 0;

void setup() {
  Serial.begin(BAUD_RATE);
  pinMode(LED_MERAH,   OUTPUT);
  pinMode(LED_KUNING,  OUTPUT);
  pinMode(LED_HIJAU,   OUTPUT);
  pinMode(BUZZER_PIN,  OUTPUT);
  // Startup test
  sequenceTest();
}

void loop() {
  if (millis() - lastRead >= READ_INTERVAL) {
    lastRead = millis();
    int sensorVal = analogRead(SENSOR_PIN);
    String status = classifyStatus(sensorVal);
    setIndicators(status);
    sendData(sensorVal, status);
  }
}

String classifyStatus(int val) {
  if (val < threshold_hujan)   return "HUJAN";
  if (val < threshold_gerimis) return "GERIMIS";
  return "CERAH";
}

void setIndicators(String status) {
  digitalWrite(LED_MERAH,  LOW);
  digitalWrite(LED_KUNING, LOW);
  digitalWrite(LED_HIJAU,  LOW);
  noTone(BUZZER_PIN);
  if (status == "HUJAN") {
    digitalWrite(LED_MERAH, HIGH);
    tone(BUZZER_PIN, 1000, 500);
  } else if (status == "GERIMIS") {
    digitalWrite(LED_KUNING, HIGH);
  } else {
    digitalWrite(LED_HIJAU, HIGH);
  }
}

void sendData(int val, String status) {
  String kondisi = (status == "HUJAN")   ? "Segera Angkat Pakaian" :
                   (status == "GERIMIS") ? "Waspadai Cuaca"        :
                                           "Aman Menjemur";
  Serial.print("{");
  Serial.print("\"sensor_val\":");   Serial.print(val);
  Serial.print(",\"status\":\"");    Serial.print(status);
  Serial.print("\",\"kondisi\":\""); Serial.print(kondisi);
  Serial.println("\"}");
}

void sequenceTest() {
  digitalWrite(LED_MERAH,  HIGH); delay(300);
  digitalWrite(LED_MERAH,  LOW);
  digitalWrite(LED_KUNING, HIGH); delay(300);
  digitalWrite(LED_KUNING, LOW);
  digitalWrite(LED_HIJAU,  HIGH); delay(300);
  digitalWrite(LED_HIJAU,  LOW);
  tone(BUZZER_PIN, 1500, 200);
  delay(300);
  noTone(BUZZER_PIN);
}
