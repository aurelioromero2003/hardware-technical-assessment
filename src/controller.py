import time
import random
from enum import Enum
from datetime import datetime
from typing import Dict, Any, Optional
from src.sensors import CobotTelemetry


class SupervisorState(str, Enum):
    IDLE = "IDLE"
    READY = "READY"
    WORKING = "WORKING"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
    SAFE_STOP = "SAFE_STOP"


class CobotSupervisorController:
    def __init__(self, temp_limit_c: float = 75.0):
        self.temp_limit_c = temp_limit_c
        self.current_state: SupervisorState = SupervisorState.IDLE
        self.completed_count: int = 0
        self.rejected_count: int = 0
        self._last_counted_state: str = "IDLE"
        self._cycle_start_time: Optional[float] = None
        self._current_part_defects: int = 0

    def process_telemetry(self, telemetry: CobotTelemetry) -> Dict[str, Any]:
        command_to_device: Optional[str] = None
        alert: Optional[str] = None

        # 1. Reglas críticas de seguridad (Prioridad máxima)
        if telemetry.estop:
            self.current_state = SupervisorState.SAFE_STOP
            alert = "SAFETY_FAULT: E-STOP activado en celda"
        elif telemetry.motor_temp > self.temp_limit_c:
            self.current_state = SupervisorState.SAFE_STOP
            alert = f"SAFETY_FAULT: Sobretemperatura ({telemetry.motor_temp:.1f}°C > {self.temp_limit_c}°C)"
            if telemetry.device_state != "SAFE_STOP":
                command_to_device = "SAFE_STOP"
        else:
            try:
                self.current_state = SupervisorState(telemetry.device_state)
            except ValueError:
                self.current_state = SupervisorState.SAFE_STOP
                alert = f"UNKNOWN_DEVICE_STATE: {telemetry.device_state}"

        # 2. Medición de Cycle Time real del proceso
        if self.current_state in {SupervisorState.READY, SupervisorState.WORKING}:
            if self._cycle_start_time is None:
                self._cycle_start_time = time.monotonic()
            self._current_part_defects = 0
        elif self.current_state == SupervisorState.IDLE:
            self._cycle_start_time = None
            self._current_part_defects = 0

        cycle_time_sec = 0.0
        if self.current_state in {SupervisorState.COMPLETED, SupervisorState.REJECTED}:
            if self._cycle_start_time is not None:
                cycle_time_sec = round(time.monotonic() - self._cycle_start_time, 2)
            else:
                cycle_time_sec = 4.5

        # 3. Conteo total de sesión y asignación de defectos (1 a 3) por pieza rechazada
        if self.current_state == SupervisorState.COMPLETED and self._last_counted_state != "COMPLETED":
            self.completed_count += 1
            self._current_part_defects = 0
        elif self.current_state == SupervisorState.REJECTED and self._last_counted_state != "REJECTED":
            self.rejected_count += 1
            self._current_part_defects = random.randint(1, 3)
            alert = (
                f"QUALITY_REJECT: Pieza {telemetry.product_id} con "
                f"{self._current_part_defects} defecto(s) desviada a tolva de rechazo"
            )

        self._last_counted_state = self.current_state.value

        # Mapeo de estado al formato estándar: Completed, Rejected o Downtime
        status_map = {
            SupervisorState.COMPLETED: "Completed",
            SupervisorState.REJECTED: "Rejected",
            SupervisorState.SAFE_STOP: "Downtime",
        }
        production_status = status_map.get(self.current_state, self.current_state.value)

        # Registro homologado con las 7 columnas del dataset industrial
        production_record = {
            "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "Machine ID": telemetry.machine_id,
            "Product ID": telemetry.product_id,
            "Cycle Time": 0.0 if self.current_state == SupervisorState.SAFE_STOP else cycle_time_sec,
            "Production Status": production_status,
            "Defect Count": self._current_part_defects if self.current_state == SupervisorState.REJECTED else 0,
            "Temperature": round(telemetry.motor_temp, 2),
        }

        return {
            "supervisor_state": self.current_state.value,
            "production_record": production_record,
            "production_metrics": {
                "completed_total": self.completed_count,
                "rejected_total": self.rejected_count,
            },
            "alert": alert,
            "command_to_device": command_to_device,
        }
