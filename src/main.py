import json
from pathlib import Path
from src.sensors import CobotTelemetry
from src.controller import CobotSupervisorController
from src.communication import CobotMQTTClient


def main():
    controller = CobotSupervisorController(temp_limit_c=75.0)
    sample_output_path = Path("examples/sample_output.json")
    event_history = []
    last_logged_state = None

    def handle_telemetry(raw_payload: dict):
        nonlocal last_logged_state
        try:
            telemetry = CobotTelemetry.from_payload(raw_payload)
            result = controller.process_telemetry(telemetry)
            current_state = result["supervisor_state"]
            record = result["production_record"]

            if result["command_to_device"]:
                mqtt_client.send_command(result["command_to_device"])

            print(
                f"[{current_state}] "
                f"Prod: {record['Product ID']} | "
                f"Status: {record['Production Status']} | "
                f"Cycle: {record['Cycle Time']}s | "
                f"Temp: {record['Temperature']}°C | "
                f"Defects: {record['Defect Count']}"
            )
            if result["alert"]:
                print(f"   >>> ALERTA: {result['alert']}")

            # Guarda en sample_output.json solo los eventos finales o de paro
            if current_state in {"COMPLETED", "REJECTED", "SAFE_STOP"}:
                if current_state != last_logged_state:
                    event_history.append(record)
                    if sample_output_path.parent.exists():
                        sample_output_path.write_text(
                            json.dumps(event_history, indent=2), encoding="utf-8"
                        )

            last_logged_state = current_state

        except ValueError as err:
            print(f"[SENSOR FILTER] Lectura descartada: {err}")

    mqtt_client = CobotMQTTClient(on_message_callback=handle_telemetry)
    print("Iniciando Supervisor Digital Twin del Cobot...")
    mqtt_client.start()


if __name__ == "__main__":
    main()
