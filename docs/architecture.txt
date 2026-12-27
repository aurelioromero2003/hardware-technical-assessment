# Robotic Workstation

## 1. Communication Architecture

The system follows an event-driven Digital Twin architecture over MQTT (`test.mosquitto.org`), decoupling embedded real-time hardware control (ESP32 in Wokwi) from supervisory monitoring, quality logging, and automated safety overrides in Python.

~~~mermaid
flowchart LR
    subgraph Wokwi["Wokwi Hardware Simulation (ESP32 - C++)"]
        US["HC-SR04 Ultrasonic\n(Part Presence < 10cm)"]
        POT["Potentiometer\n(Motor Temp 20-95°C)"]
        SW1["SW1: E-Stop Switch"]
        SW2["SW2: Quality Inspection"]
        FSM["Embedded State Machine"]
        CONV["Stepper Motor + A4988\n(Conveyor Belt)"]
        S1["Servo 1: Cobot Arm"]
        S2["Servo 2: Sorter Gate"]
        LEDS["5x Status LEDs"]

        US & POT & SW1 & SW2 --> FSM
        FSM --> CONV & S1 & S2 & LEDS
    end

    BROKER(("MQTT Broker\ntest.mosquitto.org"))

    subgraph Python["Supervisory Controller (Python)"]
        COMM["communication.py\n(MqttCobot)"]
        SENS["sensors.py\n(validar_lectura)"]
        CTRL["controller.py\n(CobotController)"]
        LOG["examples/sample_output.json\n(Event History)"]

        COMM --> SENS --> CTRL --> LOG
        CTRL -.->|"SAFE_STOP Command"| COMM
    end

    FSM -->|"Publish: bosch/cobot/workstation/telemetry"| BROKER
    BROKER --> COMM
    COMM -.->|"Publish: bosch/cobot/workstation/command"| BROKER
    BROKER -.-> FSM
~~~

## 2. Cobot & Conveyor State Machine

~~~mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> READY : Part Detected (< 10.0 cm) [Conveyor OFF]
    READY --> WORKING : Conditions Verified
    WORKING --> COMPLETED : Cycle Done & Defect == False
    WORKING --> REJECTED : Cycle Done & Defect == True
    COMPLETED --> IDLE : Part Removed (>= 10.0 cm) [Conveyor ON]
    REJECTED --> IDLE : Part Removed (>= 10.0 cm) [Conveyor ON]

    IDLE --> SAFE_STOP : E-Stop OR Temp > 75°C
    READY --> SAFE_STOP : E-Stop OR Temp > 75°C
    WORKING --> SAFE_STOP : E-Stop OR Temp > 75°C
    COMPLETED --> SAFE_STOP : E-Stop OR Temp > 75°C
    REJECTED --> SAFE_STOP : E-Stop OR Temp > 75°C
    SAFE_STOP --> IDLE : Fault Cleared / Reset
~~~

## 3. Hardware Pinout & Actuator Mapping

| Component | ESP32 Pin | Function / Threshold |
| :--- | :--- | :--- |
| **HC-SR04 Ultrasonic** | `GPIO 5` (TRIG), `GPIO 18` (ECHO) | Detects part arrival when distance `< 10.0 cm` |
| **Potentiometer** | `GPIO 34` (ADC) | Simulates motor temperature (`20.0°C` to `95.0°C`); fault at `> 75.0°C` |
| **SW1 (Slide Switch)** | `GPIO 25` (`INPUT_PULLUP`) | Hardware Emergency Stop (`LOW` = `SAFE_STOP`) |
| **SW2 (Slide Switch)** | `GPIO 32` (`INPUT_PULLUP`) | Simulated vision defect trigger (`LOW` = `Rejected`) |
| **Stepper + A4988** | `GPIO 19` (STEP), `GPIO 23` (DIR) | Conveyor belt motor: runs continuously in `IDLE`, stops on part arrival or fault |
| **Servo 1 (Cobot Arm)** | `GPIO 13` (PWM) | Executes 3-step work sequence (`30° -> 60° -> 90°`), retracts to `0°` on stop |
| **Servo 2 (Sorter Gate)** | `GPIO 12` (PWM) | Routes parts: `0°` = Completed bin, `90°` = Rejected bin |
| **Status LEDs** | `GPIO 27, 14, 33, 4, 26` | Yellow (`READY`), Green (`WORKING`), Blue (`COMPLETED`), Orange (`REJECTED`), Red (`SAFE_STOP`) |
