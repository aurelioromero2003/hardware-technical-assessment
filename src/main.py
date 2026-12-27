import json
import os
from src.sensors import validar_lectura
from src.controller import CobotController
from src.communication import MqttCobot

def main():
    controlador = CobotController(temp_max=75.0)
    historial = []
    ultimo_guardado = None
    ruta_salida = os.path.join("examples", "sample_output.json")

    def procesar_mensaje(datos_crudos):
        nonlocal ultimo_guardado
        try:
            lectura = validar_lectura(datos_crudos)
            resultado = controlador.procesar_datos(lectura)
            estado = resultado["estado"]
            reg = resultado["registro"]

            if resultado["comando"]:
                mqtt_app.enviar_comando(resultado["comando"])

            banda_txt = "ON" if resultado["banda_activa"] else "OFF"
            print(f"[{estado}] Banda: {banda_txt} | Prod: {reg['Product ID']} | Ciclo: {reg['Cycle Time']}s | Temp: {reg['Temperature']}C | Defectos: {reg['Defect Count']}")

            if resultado["alerta"]:
                print("  ALERTA:", resultado["alerta"])

            if estado in ["COMPLETED", "REJECTED", "SAFE_STOP"]:
                if estado != ultimo_guardado:
                    historial.append(reg)
                    with open(ruta_salida, "w", encoding="utf-8") as f:
                        json.dump(historial, f, indent=2)

            ultimo_guardado = estado

        except ValueError as err:
            print("Dato descartado:", err)

    mqtt_app = MqttCobot(al_recibir=procesar_mensaje)
    print("Iniciando monitoreo del Cobot...")
    mqtt_app.iniciar()

if __name__ == "__main__":
    main()
