import pytest
from src.sensors import validar_lectura
from src.controller import CobotController

def datos_base():
    return {
        "machine_id": "MC-001",
        "product_id": "PRD-001",
        "distance_cm": 3.0,
        "part_detected": True,
        "defect_detected": False,
        "motor_temp": 40.0,
        "estop": False,
        "conveyor_running": False,
        "arm_angle": 60,
        "sorter_angle": 0,
        "state": "WORKING",
        "fault": "NONE"
    }

def test_ciclo_normal():
    ctrl = CobotController()
    lectura = validar_lectura(datos_base())
    res = ctrl.procesar_datos(lectura)
    assert res["estado"] == "WORKING"
    assert res["alerta"] is None

def test_pieza_completada():
    ctrl = CobotController()
    d = datos_base()
    d["state"] = "COMPLETED"
    res = ctrl.procesar_datos(validar_lectura(d))
    assert res["registro"]["Production Status"] == "Completed"
    assert res["registro"]["Defect Count"] == 0

def test_pieza_rechazada():
    ctrl = CobotController()
    d = datos_base()
    d["state"] = "REJECTED"
    d["defect_detected"] = True
    d["sorter_angle"] = 90
    res = ctrl.procesar_datos(validar_lectura(d))
    assert res["registro"]["Production Status"] == "Rejected"
    assert 1 <= res["registro"]["Defect Count"] <= 3

def test_paro_emergencia():
    ctrl = CobotController()
    d = datos_base()
    d["estop"] = True
    d["state"] = "SAFE_STOP"
    res = ctrl.procesar_datos(validar_lectura(d))
    assert res["estado"] == "SAFE_STOP"
    assert res["registro"]["Production Status"] == "Downtime"
    assert res["registro"]["Cycle Time"] == 0.0

def test_sobretemperatura():
    ctrl = CobotController(temp_max=75.0)
    d = datos_base()
    d["motor_temp"] = 85.0
    res = ctrl.procesar_datos(validar_lectura(d))
    assert res["estado"] == "SAFE_STOP"
    assert res["comando"] == "SAFE_STOP"

def test_datos_invalidos():
    d = datos_base()
    d["distance_cm"] = -5.0
    with pytest.raises(ValueError):
        validar_lectura(d)
