def validar_lectura(datos):
    # Revisa que vengan los campos principales en el diccionario
    campos = [
        "machine_id", "product_id", "distance_cm", "part_detected",
        "defect_detected", "motor_temp", "estop", "arm_angle",
        "sorter_angle", "state", "fault"
    ]
    for campo in campos:
        if campo not in datos:
            raise ValueError(f"Falta el campo: {campo}")

    distancia = float(datos["distance_cm"])
    temperatura = float(datos["motor_temp"])
    brazo = int(datos["arm_angle"])
    clasificador = int(datos["sorter_angle"])

    # Validacion basica de rangos fisicos
    if distancia < 0:
        raise ValueError("La distancia no puede ser negativa")
    if temperatura < -10 or temperatura > 150:
        raise ValueError("Temperatura fuera de rango")
    if brazo < 0 or brazo > 180 or clasificador < 0 or clasificador > 180:
        raise ValueError("Angulo de servo invalido")

    return {
        "machine_id": str(datos["machine_id"]),
        "product_id": str(datos["product_id"]),
        "distance_cm": distancia,
        "part_detected": bool(datos["part_detected"]),
        "defect_detected": bool(datos["defect_detected"]),
        "motor_temp": temperatura,
        "estop": bool(datos["estop"]),
        "conveyor_running": bool(datos.get("conveyor_running", False)),
        "arm_angle": brazo,
        "sorter_angle": clasificador,
        "state": str(datos["state"]),
        "fault": str(datos["fault"])
    }
