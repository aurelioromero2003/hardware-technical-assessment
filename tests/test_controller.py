import pytest
from src.sensors import CobotTelemetry
from src.controller import CobotSupervisorController, SupervisorState


def make_telemetry(**overrides) -> CobotTelemetry:
    base = {
        "machine_id": "MC-001",
        "product_id": "PRD-001",
        "distance_cm": 3.5,
        "part_detected": True,
        "defect_detected": False,
        "motor_temp": 42.0,
        "estop": False,
        "arm_angle": 60,
        "sorter_angle": 0,
        "state": "WORKING",
        "fault": "NONE",
    }
    base.update(overrides)
    return CobotTelemetry.from_payload(base)


def test_normal_working_cycle():
    controller = CobotSupervisorController(temp_limit_c=75.0)
    telemetry = make_telemetry(state="WORKING", arm_angle=60, sorter_angle=0)
    result = controller.process_telemetry(telemetry)

    assert result["supervisor_state"] == SupervisorState.WORKING.value
    assert result["alert"] is None
    assert result["command_to_device"] is None


def test_completed_part_generates_valid_production_record():
    controller = CobotSupervisorController()
    controller.process_telemetry(make_telemetry(state="READY"))
    telemetry = make_telemetry(state="COMPLETED", defect_detected=False, arm_angle=0, sorter_angle=0)
    result = controller.process_telemetry(telemetry)
    record = result["production_record"]

    assert result["supervisor_state"] == SupervisorState.COMPLETED.value
    assert record["Machine ID"] == "MC-001"
    assert record["Product ID"] == "PRD-001"
    assert record["Production Status"] == "Completed"
    assert record["Defect Count"] == 0
    assert record["Cycle Time"] >= 0.0
    assert "Timestamp" in record
    assert "Temperature" in record


def test_quality_defect_routes_to_rejected_and_increments_defect_count():
    controller = CobotSupervisorController()
    telemetry = make_telemetry(
        product_id="PRD-003",
        state="REJECTED",
        defect_detected=True,
        sorter_angle=90,
        fault="QUALITY_DEFECT",
    )
    result = controller.process_telemetry(telemetry)
    record = result["production_record"]

    assert result["supervisor_state"] == SupervisorState.REJECTED.value
    assert record["Production Status"] == "Rejected"
    assert 1 <= record["Defect Count"] <= 3
    assert "QUALITY_REJECT" in result["alert"]


def test_estop_triggers_safe_stop_downtime():
    controller = CobotSupervisorController()
    telemetry = make_telemetry(estop=True, state="SAFE_STOP", fault="E_STOP_ACTIVE")
    result = controller.process_telemetry(telemetry)
    record = result["production_record"]

    assert result["supervisor_state"] == SupervisorState.SAFE_STOP.value
    assert record["Production Status"] == "Downtime"
    assert record["Cycle Time"] == 0.0
    assert "E-STOP" in result["alert"]


def test_overtemperature_triggers_safe_stop_and_remote_command():
    controller = CobotSupervisorController(temp_limit_c=75.0)
    telemetry = make_telemetry(motor_temp=82.5, state="WORKING")
    result = controller.process_telemetry(telemetry)

    assert result["supervisor_state"] == SupervisorState.SAFE_STOP.value
    assert result["command_to_device"] == "SAFE_STOP"
    assert result["production_record"]["Production Status"] == "Downtime"


def test_sensor_validation_rejects_corrupt_readings():
    with pytest.raises(ValueError):
        make_telemetry(distance_cm=-4.0)
    with pytest.raises(ValueError):
        make_telemetry(motor_temp=220.0)
    with pytest.raises(ValueError):
        make_telemetry(arm_angle=250)
