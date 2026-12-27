#include <WiFi.h>
#include <PubSubClient.h>
#include <ESP32Servo.h>

const char* ssid = "Wokwi-GUEST";
const char* password = "";
const char* mqtt_server = "test.mosquitto.org";
const char* topic_datos = "bosch/cobot/workstation/telemetry";
const char* topic_comandos = "bosch/cobot/workstation/command";

// Pines
const int trigPin = 5;
const int echoPin = 18;
const int potPin = 34;
const int swEstop = 25;
const int swCalidad = 32;

const int servoBrazoPin = 13;
const int servoClasifPin = 12;
const int stepPin = 19;
const int dirPin = 23;

const int ledAmarillo = 27;
const int ledVerde = 14;
const int ledAzul = 33;
const int ledNaranja = 4;
const int ledRojo = 26;

WiFiClient espClient;
PubSubClient client(espClient);
Servo brazo;
Servo clasificador;

String estado = "IDLE";
int pasoTrabajo = 0;
int anguloBrazo = 0;
int anguloClasif = 0;
bool bandaActiva = false;
String falla = "NONE";

String productos[] = {"PRD-001", "PRD-002", "PRD-003", "PRD-004", "PRD-005"};
int idxProd = 0;
String prodActual = "NONE";
bool habiaPieza = false;
unsigned long ultimoEnvio = 0;

void conectarWifi() {
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(400);
    Serial.print(".");
  }
  Serial.println("\nWiFi conectado");
}

void recibirMensaje(char* topic, byte* payload, unsigned int length) {
  String msg = "";
  for (int i = 0; i < length; i++) {
    msg += (char)payload[i];
  }
  if (msg.indexOf("SAFE_STOP") >= 0) {
    estado = "SAFE_STOP";
    falla = "REMOTE_STOP";
  } else if (msg.indexOf("RESET") >= 0) {
    estado = "IDLE";
    falla = "NONE";
  }
}

void conectarMqtt() {
  while (!client.connected()) {
    String id = "ESP32_Cobot_" + String(random(1000, 9999));
    if (client.connect(id.c_str())) {
      client.subscribe(topic_comandos);
    } else {
      delay(1500);
    }
  }
}

float medirDistancia() {
  digitalWrite(trigPin, LOW);
  delayMicroseconds(2);
  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);
  long duracion = pulseIn(echoPin, HIGH, 30000);
  if (duracion == 0) return 999.0;
  return duracion * 0.034 / 2.0;
}

void moverBanda() {
  // Da unos pasos mientras la banda está activa
  digitalWrite(dirPin, HIGH);
  for (int i = 0; i < 15; i++) {
    digitalWrite(stepPin, HIGH);
    delayMicroseconds(1500);
    digitalWrite(stepPin, LOW);
    delayMicroseconds(1500);
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(trigPin, OUTPUT);
  pinMode(echoPin, INPUT);
  pinMode(swEstop, INPUT_PULLUP);
  pinMode(swCalidad, INPUT_PULLUP);
  pinMode(stepPin, OUTPUT);
  pinMode(dirPin, OUTPUT);

  pinMode(ledAmarillo, OUTPUT);
  pinMode(ledVerde, OUTPUT);
  pinMode(ledAzul, OUTPUT);
  pinMode(ledNaranja, OUTPUT);
  pinMode(ledRojo, OUTPUT);

  brazo.attach(servoBrazoPin);
  clasificador.attach(servoClasifPin);
  brazo.write(0);
  clasificador.write(0);

  conectarWifi();
  client.setServer(mqtt_server, 1883);
  client.setBufferSize(512);
  client.setCallback(recibirMensaje);
}

void loop() {
  if (!client.connected()) {
    conectarMqtt();
  }
  client.loop();

  // Si estamos en IDLE, el motor de la banda gira continuamente buscando pieza
  if (estado == "IDLE") {
    bandaActiva = true;
    moverBanda();
  } else {
    bandaActiva = false;
  }

  // Cada 1.5 segundos evaluamos sensores, estados y mandamos MQTT
  if (millis() - ultimoEnvio >= 1500) {
    ultimoEnvio = millis();

    float dist = medirDistancia();
    int lecturaPot = analogRead(potPin);
    float tempMotor = 20.0 + (lecturaPot / 4095.0) * 75.0;
    bool paroActivo = (digitalRead(swEstop) == LOW);
    bool hayDefecto = (digitalRead(swCalidad) == LOW);
    bool piezaDetectada = (dist < 5.0);

    if (piezaDetectada && !habiaPieza) {
      prodActual = productos[idxProd];
      idxProd = (idxProd + 1) % 5;
      pasoTrabajo = 0;
    } else if (!piezaDetectada) {
      prodActual = "NONE";
      pasoTrabajo = 0;
    }
    habiaPieza = piezaDetectada;

    // Seguridad primero
    if (paroActivo) {
      estado = "SAFE_STOP";
      falla = "E_STOP_ACTIVE";
    } else if (tempMotor > 75.0) {
      estado = "SAFE_STOP";
      falla = "OVER_TEMP";
    } else if (estado == "SAFE_STOP" && falla != "REMOTE_STOP") {
      estado = "IDLE";
      falla = "NONE";
    }

    // Secuencia normal
    if (estado != "SAFE_STOP") {
      if (!piezaDetectada) {
        estado = "IDLE";
        falla = "NONE";
      } else if (estado == "IDLE") {
        estado = "READY";
      } else if (estado == "READY") {
        estado = "WORKING";
        pasoTrabajo = 1;
      } else if (estado == "WORKING") {
        if (pasoTrabajo < 3) {
          pasoTrabajo++;
        } else {
          if (hayDefecto) {
            estado = "REJECTED";
            falla = "QUALITY_DEFECT";
          } else {
            estado = "COMPLETED";
            falla = "NONE";
          }
        }
      }
    }

    // Actualizar LEDs y Servos
    digitalWrite(ledAmarillo, estado == "READY");
    digitalWrite(ledVerde, estado == "WORKING");
    digitalWrite(ledAzul, estado == "COMPLETED");
    digitalWrite(ledNaranja, estado == "REJECTED");
    digitalWrite(ledRojo, estado == "SAFE_STOP");

    if (estado == "WORKING") {
      anguloBrazo = pasoTrabajo * 30;
      anguloClasif = 0;
    } else if (estado == "REJECTED") {
      anguloBrazo = 0;
      anguloClasif = 90;
    } else {
      anguloBrazo = 0;
      anguloClasif = 0;
    }
    brazo.write(anguloBrazo);
    clasificador.write(anguloClasif);

    bandaActiva = (estado == "IDLE");

    char json[450];
    snprintf(
      json,
      sizeof(json),
      "{\"machine_id\":\"MC-001\",\"product_id\":\"%s\",\"distance_cm\":%.1f,\"part_detected\":%s,\"defect_detected\":%s,\"motor_temp\":%.1f,\"estop\":%s,\"conveyor_running\":%s,\"arm_angle\":%d,\"sorter_angle\":%d,\"state\":\"%s\",\"fault\":\"%s\"}",
      prodActual.c_str(),
      dist,
      piezaDetectada ? "true" : "false",
      hayDefecto ? "true" : "false",
      tempMotor,
      paroActivo ? "true" : "false",
      bandaActiva ? "true" : "false",
      anguloBrazo,
      anguloClasif,
      estado.c_str(),
      falla.c_str()
    );

    client.publish(topic_datos, json);
    Serial.println(json);
  }
}
