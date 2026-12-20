from dataclasses import dataclass
from typing import Dict, Any


@dataclass
class CobotTelemetry:
    machine_id: str
    product_id: str
    distance_cm: float
    part_detected: bool
    defect_detected: bool
    motor_temp: float
    estop: bool
    arm_angle: int
    sorter_angle: int
    device_state: str
    fault: str

    @classmethod
    def from_payload(cls, data: Dict[str, Any]) -> "CobotTelemetry":
        required_fields = {
            "machine_id",
            "product_id",
            "distance_cm",
            "part_detected",
            "defect_detected",
            "motor_temp",
            "estop",
            "arm_angle",
            "sorter_angle",
            "state",
            "fault",
        }
        missing = required_fields - data.keys()
        if missing:
            raise ValueError(f"Payload incompleto. Faltan campos: {missing}")

        distance = float(data["distance_cm"])
        temp = float(data["motor_temp"])
        arm = int(data["arm_angle"])
        sorter = int(data["sorter_angle"])

        # Validación de rangos físicos
        if distance < 0.0:
            raise ValueError(f"Distancia inválida (< 0 cm): {distance}")
        if not (-10.0 <= temp <= 150.0):
            raise ValueError(f"Temperatura de motor fuera de rango físico: {temp}°C")
        if not (0 <= arm <= 180) or not (0 <= sorter <= 180):
            raise ValueError(f"Ángulo de servo fuera de límite (0-180°): arm={arm}, sorter={sorter}")

        return cls(
            machine_id=str(data["machine_id"]),
            product_id=str(data["product_id"]),
            distance_cm=distance,
            part_detected=bool(data["part_detected"]),
            defect_detected=bool(data["defect_detected"]),
            motor_temp=temp,
            estop=bool(data["estop"]),
            arm_angle=arm,
            sorter_angle=sorter,
            device_state=str(data["state"]),
            fault=str(data["fault"]),
        )
