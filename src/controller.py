import time
import random
from datetime import datetime

class CobotController:
    def __init__(self, temp_max=75.0):
        self.temp_max = temp_max
        self.estado_actual = "IDLE"
        self.completados = 0
        self.rechazados = 0
        self.ultimo_estado_contado = "IDLE"
        self.inicio_ciclo = None
        self.defectos_pieza = 0

    def procesar_datos(self, lectura):
        comando_remoto = None
        alerta = None

        # 1. Revisar condiciones de paro o falla
        if lectura["estop"]:
            self.estado_actual = "SAFE_STOP"
            alerta = "PARO DE EMERGENCIA ACTIVADO"
        elif lectura["motor_temp"] > self.temp_max:
            self.estado_actual = "SAFE_STOP"
            alerta = f"SOBRETEMPERATURA: {lectura['motor_temp']} C"
            if lectura["state"] != "SAFE_STOP":
                comando_remoto = "SAFE_STOP"
        else:
            estados_validos = ["IDLE", "READY", "WORKING", "COMPLETED", "REJECTED", "SAFE_STOP"]
            if lectura["state"] in estados_validos:
                self.estado_actual = lectura["state"]
            else:
                self.estado_actual = "SAFE_STOP"
                alerta = "ESTADO DESCONOCIDO"

        # 2. Calcular tiempo de ciclo
        if self.estado_actual in ["READY", "WORKING"]:
            if self.inicio_ciclo is None:
                self.inicio_ciclo = time.time()
            self.defectos_pieza = 0
        elif self.estado_actual == "IDLE":
            self.inicio_ciclo = None
            self.defectos_pieza = 0

        tiempo_ciclo = 0.0
        if self.estado_actual in ["COMPLETED", "REJECTED"]:
            if self.inicio_ciclo is not None:
                tiempo_ciclo = round(time.time() - self.inicio_ciclo, 2)
            else:
                tiempo_ciclo = 4.5

        # 3. Contar piezas y asignar defectos entre 1 y 3 si fue rechazada
        if self.estado_actual == "COMPLETED" and self.ultimo_estado_contado != "COMPLETED":
            self.completados += 1
            self.defectos_pieza = 0
        elif self.estado_actual == "REJECTED" and self.ultimo_estado_contado != "REJECTED":
            self.rechazados += 1
            self.defectos_pieza = random.randint(1, 3)
            alerta = f"Pieza {lectura['product_id']} rechazada con {self.defectos_pieza} defecto(s)"

        self.ultimo_estado_contado = self.estado_actual

        # Mapear estado al formato del dataset
        if self.estado_actual == "COMPLETED":
            status_csv = "Completed"
        elif self.estado_actual == "REJECTED":
            status_csv = "Rejected"
        elif self.estado_actual == "SAFE_STOP":
            status_csv = "Downtime"
        else:
            status_csv = self.estado_actual

        registro = {
            "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "Machine ID": lectura["machine_id"],
            "Product ID": lectura["product_id"],
            "Cycle Time": 0.0 if self.estado_actual == "SAFE_STOP" else tiempo_ciclo,
            "Production Status": status_csv,
            "Defect Count": self.defectos_pieza if self.estado_actual == "REJECTED" else 0,
            "Temperature": round(lectura["motor_temp"], 2)
        }

        return {
            "estado": self.estado_actual,
            "banda_activa": lectura["conveyor_running"],
            "registro": registro,
            "alerta": alerta,
            "comando": comando_remoto
        }
