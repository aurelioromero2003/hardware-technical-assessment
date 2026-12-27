# Robotic Workstation

## 1. Problem Description
Automated manufacturing workcells require continuous coordination between physical sensors, conveyor systems, robotic actuators, quality inspection mechanisms, and supervisory controllers. Without deterministic state transitions and fail-safe interlocks, thermal overloads, emergency stops, or defective parts can damage equipment or contaminate downstream production batches. This project implements a simulated robot workstation capable of feeding parts via a motorized conveyor belt, detecting incoming units, executing assembly cycles, sorting good vs. defective products, logging standardized MES production records, and enforcing immediate safe-state shutdowns under fault conditions.

## 2. Solution Architecture
The solution splits control responsibilities across two decoupled layers communicating asynchronously via MQTT:
* **Edge Hardware Layer (Wokwi / ESP32):** Acquires ultrasonic proximity, motor temperature, E-Stop, and defect inspection signals; controls the conveyor belt stepper motor (via an A4988 driver), drives two servo actuators (robot arm and diverter gate) along with five status LEDs; and enforces local hardware fail-safes.
* **Supervisory Layer (Python):** Validates incoming sensor payloads (`src/sensors.py`), tracks cycle times, conveyor status, and state transitions (`src/controller.py`), dispatches remote `SAFE_STOP` overrides over MQTT (`src/communication.py`), and logs completed, rejected, and downtime events in standardized industrial JSON format (`examples/sample_output.json`).

Detailed system and state-machine diagrams are available in [`docs/architecture.md`](docs/architecture.md).

## 3. Technologies Used
* **Embedded Firmware:** C++ (Arduino framework on ESP32), `PubSubClient`, `ESP32Servo`
* **Hardware Simulation:** Wokwi IoT Simulator (ESP32, HC-SR04, Stepper Motor + A4988, Servo Motors)
* **Communication Protocol:** MQTT over TCP (`test.mosquitto.org`, JSON payloads)
* **Backend & Control:** Python 3.11+, `paho-mqtt`
* **Automated Testing:** `pytest`
* **Documentation & Diagrams:** Markdown, Mermaid.js

## 4. Installation Instructions
1. Clone the repository and navigate to the project directory:
   ~~~bash
   git clone https://github.com
   cd hardware-technical-assessment
   ~~~
2. Install the required Python dependencies:
   ~~~bash
   pip install -r requirements.txt
   ~~~

## 5. Run Instructions
1. **Start the Hardware Simulation:** Open the Wokwi ESP32 project (configured with `wokwi/sketch.ino`, `wokwi/diagram.json`, and `wokwi/libraries.txt`) and click **Start Simulation**. Verify in the Serial Monitor that Wi-Fi and `test.mosquitto.org` connect successfully. Notice that the conveyor stepper motor rotates continuously while waiting for a part (`IDLE`).
2. **Start the Python Supervisory Controller:**
   ~~~bash
   python -m src.main
   ~~~
3. **Interact with the Workstation:**
   * Set the ultrasonic distance sensor to **`< 10.0 cm`** (or a different value if adjusted in firmware) to simulate part arrival (`PRD-001` through `PRD-005`). The conveyor belt stops automatically upon detection.
   * Observe the sequence: `READY` (Yellow LED) -> `WORKING` (Green LED + Robot Arm motion) -> `COMPLETED` (Blue LED, Sorter at `0°`).
   * Toggle **SW2 (Quality)** to the left during a cycle to simulate a defect (`1` to `3` defects assigned), routing the part to `REJECTED` (Orange LED, Sorter at `90°`).
   * Move the ultrasonic distance back above the threshold to resume the conveyor belt (`IDLE`).
   * Toggle **SW1 (E-Stop)** to the left or raise the **Motor Temp potentiometer above `75°C`** to trigger an immediate `SAFE_STOP` (Red LED, conveyor halted, arm retracted to `0°`, logged as `Downtime`).

## 6. Sample Results
Key terminal states (`Completed`, `Rejected`, and `Downtime`) are automatically recorded in [`examples/sample_output.json`](examples/sample_output.json) using standardized manufacturing telemetry fields:

~~~json
[
  {
    "Timestamp": "2026-12-26 23:15:10",
    "Machine ID": "MC-001",
    "Product ID": "PRD-001",
    "Cycle Time": 4.52,
    "Production Status": "Completed",
    "Defect Count": 0,
    "Temperature": 42.15
  },
  {
    "Timestamp": "2026-12-26 23:15:24",
    "Machine ID": "MC-001",
    "Product ID": "PRD-002",
    "Cycle Time": 4.55,
    "Production Status": "Rejected",
    "Defect Count": 2,
    "Temperature": 45.80
  },
  {
    "Timestamp": "2026-12-26 23:15:31",
    "Machine ID": "MC-001",
    "Product ID": "PRD-003",
    "Cycle Time": 0.0,
    "Production Status": "Downtime",
    "Defect Count": 0,
    "Temperature": 84.30
  }
]
~~~

## 7. Tests Performed
Automated unit and fault-injection tests are implemented in [`tests/test_controller.py`](tests/test_controller.py) using `pytest`:
~~~bash
pytest -v
~~~
Covered test scenarios:
* Normal working cycle supervision (`WORKING` state without false alerts).
* Completed part cycle timing, `Completed` status mapping, and zero-defect verification.
* Defective part classification (`Rejected` status, `1–3` randomized defect count, and quality alert generation).
* Hardware E-Stop fault handling (`SAFE_STOP` transition and `Downtime` logging).
* Overtemperature fault detection (`> 75.0°C`) triggering `SAFE_STOP` and publishing a remote `SAFE_STOP` MQTT override command.
* Input sensor range validation rejecting physically impossible readings (negative distance, out-of-bounds temperature, or invalid servo angles).

## 8. Known Limitations
* **Open-Loop Conveyor Stepping:** The simulated stepper motor runs via open-loop step pulses without an encoder feedback loop to verify physical belt slip or jam conditions.
* **Public MQTT Broker Latency:** Using `test.mosquitto.org` introduces variable network latency (~100–300 ms) and lacks TLS authentication; production deployment would use a local/private broker (e.g., Mosquitto on-premise or AWS IoT Core) with TLS and QoS 1/2 guarantees.
* **Simulated Vision Sensor:** Defect inspection relies on a manual digital switch (`SW2`) rather than an optical camera or load-cell signature analysis.

## 9. AI Tools Used
* **Google Gemini:** Used to assist with setting up the MQTT communication protocol configuration (`paho-mqtt` client callbacks and `test.mosquitto.org` broker integration), structuring the automated unit tests in `tests/test_controller.py`, and generating the Mermaid.js diagrams in `docs/architecture.md`. All MQTT topics, fault thresholds, and test assertions were manually verified against the live Wokwi simulation.

