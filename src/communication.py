import json
import paho.mqtt.client as mqtt

class MqttCobot:
    def __init__(self, broker="test.mosquitto.org", puerto=1883, al_recibir=None):
        self.broker = broker
        self.puerto = puerto
        self.topic_sub = "bosch/cobot/workstation/telemetry"
        self.topic_pub = "bosch/cobot/workstation/command"
        self.al_recibir = al_recibir

        self.cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.cliente.on_connect = self.on_connect
        self.cliente.on_message = self.on_message

    def on_connect(self, client, userdata, flags, reason_code, properties):
        print("Conectado al broker MQTT:", self.broker)
        client.subscribe(self.topic_sub)

    def on_message(self, client, userdata, msg):
        try:
            texto = msg.payload.decode("utf-8")
            datos = json.loads(texto)
            if self.al_recibir:
                self.al_recibir(datos)
        except Exception as e:
            print("Error leyendo mensaje:", e)

    def enviar_comando(self, cmd):
        self.cliente.publish(self.topic_pub, cmd)
        print("Comando enviado al ESP32:", cmd)

    def iniciar(self):
        self.cliente.connect(self.broker, self.puerto, 60)
        self.cliente.loop_forever()
