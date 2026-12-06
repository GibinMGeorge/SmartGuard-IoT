
import cv2
import json
import time
import threading

from pathlib import Path
from datetime import datetime, timezone
from picamera2 import Picamera2
from awscrt import mqtt
from awsiot import mqtt_connection_builder


# =====================================================
# SMARTGUARD - CAMERA INTRUSION DETECTION
# Raspberry Pi 5 + OV5647 + Simulated PIR + AWS IoT
# Features:
# - Camera motion detection
# - Simulated PIR motion sensor
# - Intrusion evidence photographs
# - AWS IoT event publishing
# - Remote monitoring ENABLE / DISABLE
# =====================================================


# MOTION DETECTION SETTINGS
MIN_MOTION_AREA = 1500
MOTION_THRESHOLD = 25
ALERT_COOLDOWN = 8

# AWS IOT SETTINGS
ENDPOINT = "a1aur14ev3gfxk-ats.iot.us-east-2.amazonaws.com"
CLIENT_ID = "RaspberryPi5"
TOPIC = "raspberrypi5/lab"

# CERTIFICATE PATHS
CERT_DIR = Path.home() / "aws-iot-lab" / "certs"
CERT = next(CERT_DIR.glob("*-certificate.pem.crt"))
PRIVATE_KEY = next(CERT_DIR.glob("*-private.pem.key"))
ROOT_CA = CERT_DIR / "AmazonRootCA1.pem"

# EVIDENCE STORAGE
OUTPUT_DIR = Path.home() / "smartguard" / "motion_events"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# THREAD-SAFE REMOTE MONITORING STATE
monitoring_enabled = threading.Event()
monitoring_enabled.set()


def simulated_pir(elapsed_seconds):
    """
    Simulated PIR sensor:
    0-5 seconds: LOW
    5-15 seconds: HIGH
    15-20 seconds: LOW
    """
    position = elapsed_seconds % 20
    return 1 if 5 <= position < 15 else 0


def on_message(topic, payload, dup, qos, retain, **kwargs):
    """
    Receive configuration commands from AWS IoT Core.
    """
    try:
        message = json.loads(payload.decode("utf-8"))

        if message.get("type") != "SMARTGUARD_CONFIG":
            return

        enabled = message.get("monitoring_enabled")

        if not isinstance(enabled, bool):
            print("Invalid configuration command.")
            return

        if enabled:
            monitoring_enabled.set()
            print("\nREMOTE CONFIGURATION RECEIVED")
            print("SmartGuard Monitoring: ENABLED\n")
        else:
            monitoring_enabled.clear()
            print("\nREMOTE CONFIGURATION RECEIVED")
            print("SmartGuard Monitoring: DISABLED\n")

    except (ValueError, UnicodeDecodeError) as error:
        print("Invalid MQTT message:", error)


def main():
    camera = None
    camera_started = False
    connection = None
    connected = False

    previous_frame = None
    previous_pir = None
    motion_frames = 0
    last_alert_time = 0

    try:
        print("\n====================================")
        print(" SMARTGUARD - IOT SECURITY SYSTEM")
        print("====================================")

        # AWS CONNECTION
        connection = mqtt_connection_builder.mtls_from_path(
            endpoint=ENDPOINT,
            cert_filepath=str(CERT),
            pri_key_filepath=str(PRIVATE_KEY),
            ca_filepath=str(ROOT_CA),
            client_id=CLIENT_ID,
            clean_session=True,
            keep_alive_secs=30,
        )

        print("Connecting to AWS IoT Core...")
        connection.connect().result(timeout=20)
        connected = True
        print("AWS IoT: CONNECTED")

        # SUBSCRIBE FOR REMOTE CONFIGURATION
        subscribe_future, _ = connection.subscribe(
            topic=TOPIC,
            qos=mqtt.QoS.AT_LEAST_ONCE,
            callback=on_message,
        )

        subscribe_future.result(timeout=20)
        print("AWS IoT: REMOTE CONTROL READY")

        # CAMERA INITIALIZATION
        camera = Picamera2()
        config = camera.create_video_configuration(
            main={
                "size": (640, 480),
                "format": "RGB888"
            }
        )

        camera.configure(config)
        camera.start()
        camera_started = True
        time.sleep(2)

        start_time = time.monotonic()

        print("\nCamera: ACTIVE")
        print("PIR Sensor: SIMULATED")
        print("Monitoring: ENABLED")
        print("AWS IoT: CONNECTED")
        print("\nPress Ctrl+C to stop.\n")

        # MAIN DETECTION LOOP
        while True:
            now = time.monotonic()

            pir_state = simulated_pir(
                now - start_time
            )

            if pir_state != previous_pir:
                status = "MOTION" if pir_state else "NO MOTION"
                print(f"PIR SIM: {status}")
                previous_pir = pir_state

            frame = camera.capture_array()

            gray = cv2.cvtColor(
                frame, cv2.COLOR_BGR2GRAY
            )

            gray = cv2.GaussianBlur(
                gray, (21, 21), 0
            )

            # Disable intrusion detection remotely
            if not monitoring_enabled.is_set():
                previous_frame = gray
                motion_frames = 0
                time.sleep(0.1)
                continue

            if previous_frame is None:
                previous_frame = gray
                continue

            difference = cv2.absdiff(
                previous_frame, gray
            )

            _, mask = cv2.threshold(
                difference,
                MOTION_THRESHOLD,
                255,
                cv2.THRESH_BINARY
            )

            mask = cv2.dilate(
                mask, None, iterations=2
            )

            contours, _ = cv2.findContours(
                mask,
                cv2.RETR_EXTERNAL,
                cv2.CHAIN_APPROX_SIMPLE
            )

            camera_motion = False

            for contour in contours:
                if cv2.contourArea(contour) < MIN_MOTION_AREA:
                    continue

                camera_motion = True

                x, y, w, h = cv2.boundingRect(contour)

                cv2.rectangle(
                    frame,
                    (x, y),
                    (x + w, y + h),
                    (0, 0, 255),
                    2
                )

            if camera_motion:
                motion_frames += 1
            else:
                motion_frames = 0

            # INTRUSION DETECTION
            if (
                monitoring_enabled.is_set()
                and motion_frames >= 2
                and pir_state == 1
                and now - last_alert_time >= ALERT_COOLDOWN
            ):
                timestamp = datetime.now()

                filename = (
                    "smartguard_intrusion_"
                    + timestamp.strftime("%Y%m%d_%H%M%S")
                    + ".jpg"
                )

                filepath = OUTPUT_DIR / filename

                cv2.putText(
                    frame,
                    "INTRUSION DETECTED",
                    (15, 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 0, 255),
                    2
                )

                saved = cv2.imwrite(
                    str(filepath), frame
                )

                print("\n================================")
                print(" INTRUSION DETECTED")
                print("================================")
                print("Camera Motion: YES")
                print("Simulated PIR: HIGH")

                if saved:
                    print("Evidence saved:", filepath)
                else:
                    print("WARNING: Image save failed")

                event = {
                    "device": "SmartGuard-Pi5",
                    "event": "INTRUSION_DETECTED",
                    "camera_motion": True,
                    "pir_sensor": "SIMULATED",
                    "pir_state": "HIGH",
                    "timestamp": datetime.now(
                        timezone.utc
                    ).isoformat(),
                    "evidence_file": filename if saved else None
                }

                try:
                    future, _ = connection.publish(
                        topic=TOPIC,
                        payload=json.dumps(event),
                        qos=mqtt.QoS.AT_LEAST_ONCE
                    )

                    future.result(timeout=10)

                    print(
                        "AWS IoT: EVENT PUBLISHED SUCCESSFULLY"
                    )

                except Exception as error:
                    print("AWS publish failed:", error)

                last_alert_time = now
                print("================================\n")

            previous_frame = gray
            time.sleep(0.1)

    except KeyboardInterrupt:
        print("\nSmartGuard stopped by user.")

    except Exception as error:
        print("\nSmartGuard error:", error)

    finally:
        if camera is not None:
            if camera_started:
                camera.stop()
            camera.close()
            print("Camera closed.")

        if connected:
            try:
                connection.disconnect().result(timeout=10)
                print("AWS IoT: DISCONNECTED")
            except Exception as error:
                print("Disconnect warning:", error)

        print("SmartGuard shutdown complete.")


if __name__ == "__main__":
    main()
