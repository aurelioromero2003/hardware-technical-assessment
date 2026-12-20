import json
from typing import Callable, Dict, Any
import paho.mqtt.client as mqtt


class CobotMQTTClient:
    def __init__(
        self,
        broker: str = "test.mosquitto.org",
        port: int = 1883,
        telemetry_topic: str = "bosch/cobot/workstation/telemetry",
        command_topic: str = "bosch/cobot/workstation/command",
        on_message_callback: Callable[[Dict[str, Any]], None] = None,
    ):
        self.broker = broker
        self.port = port
        self.telemetry_topic = telemetry_topic
        self.command_topic = command_topic
        self.on_message_callback = on_message_callback

        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        print(f"[MQTT] Conectado a {self.broker} (rc={reason_code})")
        client.subscribe(self.telemetry_topic)
        print(f"[MQTT] Suscrito a telemetría: {self.telemetry_topic}\n")

    def _on_message(self, client, userdata, msg):
        try:
            payload_text = msg.payload.decode("utf-8")
            data = json.loads(payload_text)
            if self.on_message_callback:
                self.on_message_callback(data)
        except json.JSONDecodeError:
            print(f"[MQTT ERROR] Mensaje JSON malformado: {msg.payload}")

    def send_command(self, command: str):
        self.client.publish(self.command_topic, command)
        print(f"[MQTT TX -> {self.command_topic}] Comando enviado: {command}")

    def start(self):
        self.client.connect(self.broker, self.port, 60)
        self.client.loop_forever()
