#include <WiFi.h>
#include <PubSubClient.h>
#include <ESP32Servo.h>

// Red y Broker MQTT
const char* ssid = "Wokwi-GUEST";
const char* password = "";
const char* mqtt_server = "test.mosquitto.org";
const char* topic_telemetry = "bosch/cobot/workstation/telemetry";
const char* topic_command = "bosch/cobot/workstation/command";

// Pines de Sensores
const int PIN_TRIG = 5;
const int PIN_ECHO = 18;
const int PIN_TORQUE_POT = 34;
const int PIN_ESTOP_SW = 25;
const int PIN_DEFECT_SW = 32;

// Pines de Actuadores
const int PIN_SERVO_ARM = 13;
const int PIN_SERVO_SORTER = 12;
const int PIN_LED_YELLOW = 27; // READY
const int PIN_LED_GREEN = 14;  // WORKING
const int PIN_LED_BLUE = 33;   // COMPLETED
const int PIN_LED_ORANGE = 4;  // REJECTED
const int PIN_LED_RED = 26;    // SAFE_STOP

// Umbrales y tiempos de ciclo
const float DIST_THRESHOLD_CM = 10.0;
const float TEMP_MAX_C = 75.0;
const int WORK_CYCLES_REQUIRED = 3; // Pasos de trabajo antes de inspeccionar

WiFiClient espClient;
PubSubClient client(espClient);
Servo cobotArm;
Servo sorterGate;

enum CobotState {
  STATE_IDLE,
  STATE_READY,
  STATE_WORKING,
  STATE_COMPLETED,
  STATE_REJECTED,
  STATE_SAFE_STOP
};

CobotState currentState = STATE_IDLE;
int workStepCounter = 0;
int armAngle = 0;
int sorterAngle = 0;
String faultReason = "NONE";

// Simulación de Product IDs (PRD-001 a PRD-005)
const char* productCatalog[] = {"PRD-001", "PRD-002", "PRD-003", "PRD-004", "PRD-005"};
int productIndex = 0;
String currentProductId = "NONE";
bool wasPartPresent = false;

void setup_wifi() {
  Serial.print("Conectando a Wi-Fi");
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(400);
    Serial.print(".");
  }
  Serial.println("\nWi-Fi conectado!");
}

void mqttCallback(char* topic, byte* payload, unsigned int length) {
  String msg = "";
  for (unsigned int i = 0; i < length; i++) {
    msg += (char)payload[i];
  }
  if (msg.indexOf("SAFE_STOP") >= 0) {
    currentState = STATE_SAFE_STOP;
    faultReason = "REMOTE_PYTHON_STOP";
  } else if (msg.indexOf("RESET") >= 0 && currentState == STATE_SAFE_STOP) {
    currentState = STATE_IDLE;
    workStepCounter = 0;
    faultReason = "NONE";
  }
}

void reconnect() {
  while (!client.connected()) {
    String clientId = "ESP32_Cobot_" + String(random(0xffff), HEX);
    if (client.connect(clientId.c_str())) {
      client.subscribe(topic_command);
    } else {
      delay(2000);
    }
  }
}

float readDistanceCm() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  long duration = pulseIn(PIN_ECHO, HIGH, 30000);
  if (duration == 0) return 999.0;
  return duration * 0.034 / 2.0;
}

void updateOutputs() {
  digitalWrite(PIN_LED_YELLOW, currentState == STATE_READY ? HIGH : LOW);
  digitalWrite(PIN_LED_GREEN, currentState == STATE_WORKING ? HIGH : LOW);
  digitalWrite(PIN_LED_BLUE, currentState == STATE_COMPLETED ? HIGH : LOW);
  digitalWrite(PIN_LED_ORANGE, currentState == STATE_REJECTED ? HIGH : LOW);
  digitalWrite(PIN_LED_RED, currentState == STATE_SAFE_STOP ? HIGH : LOW);

  if (currentState == STATE_WORKING) {
    // Brazo realiza secuencia de 3 movimientos (30° -> 60° -> 90°)
    armAngle = workStepCounter * 30;
    sorterAngle = 0;
  } else if (currentState == STATE_COMPLETED) {
    // Termina ciclo: brazo regresa a home (0°) y compuerta envía a Completados (0°)
    armAngle = 0;
    sorterAngle = 0;
  } else if (currentState == STATE_REJECTED) {
    // Termina ciclo con defecto: brazo a home (0°) y compuerta desvía a Rechazados (90°)
    armAngle = 0;
    sorterAngle = 90;
  } else {
    armAngle = 0;
    sorterAngle = 0;
  }

  cobotArm.write(armAngle);
  sorterGate.write(sorterAngle);
}

const char* stateToString(CobotState st) {
  switch (st) {
    case STATE_IDLE: return "IDLE";
    case STATE_READY: return "READY";
    case STATE_WORKING: return "WORKING";
    case STATE_COMPLETED: return "COMPLETED";
    case STATE_REJECTED: return "REJECTED";
    case STATE_SAFE_STOP: return "SAFE_STOP";
    default: return "UNKNOWN";
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  pinMode(PIN_ESTOP_SW, INPUT_PULLUP);
  pinMode(PIN_DEFECT_SW, INPUT_PULLUP);

  pinMode(PIN_LED_YELLOW, OUTPUT);
  pinMode(PIN_LED_GREEN, OUTPUT);
  pinMode(PIN_LED_BLUE, OUTPUT);
  pinMode(PIN_LED_ORANGE, OUTPUT);
  pinMode(PIN_LED_RED, OUTPUT);

  cobotArm.attach(PIN_SERVO_ARM);
  sorterGate.attach(PIN_SERVO_SORTER);
  cobotArm.write(0);
  sorterGate.write(0);

  setup_wifi();
  client.setServer(mqtt_server, 1883);
  client.setBufferSize(512);
  client.setCallback(mqttCallback);
}

void loop() {
  if (!client.connected()) {
    reconnect();
  }
  client.loop();

  // 1. Lectura de sensores
  float distanceCm = readDistanceCm();
  int rawPot = analogRead(PIN_TORQUE_POT);
  float motorTemp = 20.0 + (rawPot / 4095.0) * 75.0;
  bool estopActive = (digitalRead(PIN_ESTOP_SW) == LOW);
  bool defectDetected = (digitalRead(PIN_DEFECT_SW) == LOW);
  bool partDetected = (distanceCm < DIST_THRESHOLD_CM);

  // Asignación automática de Product ID cuando entra una pieza nueva
  if (partDetected && !wasPartPresent) {
    currentProductId = productCatalog[productIndex];
    productIndex = (productIndex + 1) % 5;
    workStepCounter = 0;
  } else if (!partDetected) {
    currentProductId = "NONE";
    workStepCounter = 0;
  }
  wasPartPresent = partDetected;

  // 2. Evaluación de seguridad (Prioridad máxima)
  if (estopActive) {
    currentState = STATE_SAFE_STOP;
    faultReason = "E_STOP_ACTIVE";
  } else if (motorTemp > TEMP_MAX_C) {
    currentState = STATE_SAFE_STOP;
    faultReason = "MOTOR_OVERTEMP";
  } else if (currentState == STATE_SAFE_STOP && faultReason != "REMOTE_PYTHON_STOP") {
    currentState = STATE_IDLE;
    workStepCounter = 0;
    faultReason = "NONE";
  }

  // 3. Máquina de estados secuencial del Cobot
  if (currentState != STATE_SAFE_STOP) {
    if (!partDetected) {
      currentState = STATE_IDLE;
      faultReason = "NONE";
    } else {
      switch (currentState) {
        case STATE_IDLE:
          currentState = STATE_READY;
          faultReason = "NONE";
          break;

        case STATE_READY:
          currentState = STATE_WORKING;
          workStepCounter = 1;
          faultReason = "NONE";
          break;

        case STATE_WORKING:
          if (workStepCounter < WORK_CYCLES_REQUIRED) {
            workStepCounter++;
          } else {
            // Al finalizar el trabajo, el sistema inspecciona y clasifica
            if (defectDetected) {
              currentState = STATE_REJECTED;
              faultReason = "QUALITY_DEFECT";
            } else {
              currentState = STATE_COMPLETED;
              faultReason = "NONE";
            }
          }
          break;

        case STATE_COMPLETED:
        case STATE_REJECTED:
          // Se mantiene en el resultado hasta que retires la pieza (> 5 cm)
          break;

        default:
          currentState = STATE_IDLE;
          break;
      }
    }
  }

  // 4. Actuadores
  updateOutputs();

  // 5. Telemetría JSON por MQTT
  char payload[420];
  snprintf(
    payload,
    sizeof(payload),
    "{\"machine_id\":\"MC-001\",\"product_id\":\"%s\",\"distance_cm\":%.1f,\"part_detected\":%s,\"defect_detected\":%s,\"motor_temp\":%.1f,\"estop\":%s,\"arm_angle\":%d,\"sorter_angle\":%d,\"state\":\"%s\",\"fault\":\"%s\"}",
    currentProductId.c_str(),
    distanceCm,
    partDetected ? "true" : "false",
    defectDetected ? "true" : "false",
    motorTemp,
    estopActive ? "true" : "false",
    armAngle,
    sorterAngle,
    stateToString(currentState),
    faultReason.c_str()
  );

  client.publish(topic_telemetry, payload);
  Serial.println(payload);

  delay(1500);
}
