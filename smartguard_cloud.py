
import cv2
import json
import time

from pathlib import Path
from datetime import datetime, timezone
from picamera2 import Picamera2
from awscrt import mqtt
from awsiot import mqtt_connection_builder


# ==================================================
# SMARTGUARD - IoT Intrusion Detection System
# Raspberry Pi 5 + Arducam OV5647 + AWS IoT Core
#
# Camera: Real motion detection
# PIR Sensor: Simulated
# Cloud: AWS IoT Core (MQTT)
# ==================================================


# -----------------------------
# MOTION DETECTION SETTINGS
# -----------------------------

MIN_MOTION_AREA = 1500
MOTION_THRESHOLD = 25
ALERT_COOLDOWN = 8

CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480


# -----------------------------
# AWS IOT CONFIGURATION
# -----------------------------

ENDPOINT = "a1aur14ev3gfxk-ats.iot.us-east-2.amazonaws.com"

CLIENT_ID = "RaspberryPi5"

TOPIC = "raspberrypi5/lab"


# -----------------------------
# AWS CERTIFICATES
# -----------------------------

CERT_DIR = Path.home() / "aws-iot-lab" / "certs"

CERT = next(CERT_DIR.glob("*-certificate.pem.crt"))

PRIVATE_KEY = next(CERT_DIR.glob("*-private.pem.key"))

ROOT_CA = CERT_DIR / "AmazonRootCA1.pem"


# -----------------------------
# EVIDENCE STORAGE
# -----------------------------

OUTPUT_DIR = Path.home() / "smartguard" / "motion_events"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# -----------------------------
# SIMULATED PIR SENSOR
# -----------------------------

def simulated_pir(elapsed_seconds):
    """
    Simulated PIR sensor with a 20-second cycle.

    First 5 seconds: LOW
    Next 10 seconds: HIGH
    Last 5 seconds: LOW
    """

    position = elapsed_seconds % 20

    if 5 <= position < 15:
        return 1

    return 0


# -----------------------------
# CAMERA INITIALIZATION
# -----------------------------

camera = None
camera_started = False
connection = None
aws_connected = False

previous_frame = None
previous_pir_state = None

motion_frames = 0
last_alert_time = 0


try:

    # -----------------------------
    # CONNECT TO AWS IOT CORE
    # -----------------------------

    print("\n===================================")
    print(" SMARTGUARD - CLOUD SECURITY SYSTEM")
    print("===================================\n")

    print("Connecting to AWS IoT Core...")

    connection = mqtt_connection_builder.mtls_from_path(
        endpoint=ENDPOINT,
        cert_filepath=str(CERT),
        pri_key_filepath=str(PRIVATE_KEY),
        ca_filepath=str(ROOT_CA),
        client_id=CLIENT_ID,
        clean_session=True,
        keep_alive_secs=30
    )

    connection.connect().result(timeout=20)

    aws_connected = True

    print("AWS IoT: CONNECTED SUCCESSFULLY")


    # -----------------------------
    # START CAMERA
    # -----------------------------

    print("\nInitializing camera...")

    camera = Picamera2()

    camera_config = camera.create_video_configuration(
        main={
            "size": (CAMERA_WIDTH, CAMERA_HEIGHT),
            "format": "RGB888"
        }
    )

    camera.configure(camera_config)

    camera.start()

    camera_started = True

    time.sleep(2)

    print("Camera initialized successfully.")

    start_time = time.monotonic()


    # -----------------------------
    # SYSTEM STATUS
    # -----------------------------

    print("\n-----------------------------------")
    print(" SMARTGUARD SYSTEM STATUS")
    print("-----------------------------------")

    print("Camera: ACTIVE")
    print("PIR Sensor: SIMULATED")
    print("AWS IoT Core: CONNECTED")
    print("Intrusion Monitoring: ACTIVE")

    print("-----------------------------------")

    print("\nWaiting for intrusion events...")
    print("Move in front of the camera during PIR HIGH.")
    print("Press Ctrl+C to stop.\n")


    # -----------------------------
    # MAIN MONITORING LOOP
    # -----------------------------

    while True:

        current_time = time.monotonic()

        elapsed = current_time - start_time

        pir_state = simulated_pir(elapsed)


        # -----------------------------
        # PIR STATUS
        # -----------------------------

        if pir_state != previous_pir_state:

            if pir_state == 1:
                print("PIR SIM: MOTION")
            else:
                print("PIR SIM: NO MOTION")

            previous_pir_state = pir_state


        # -----------------------------
        # CAPTURE CAMERA FRAME
        # -----------------------------

        frame = camera.capture_array()

        gray = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2GRAY
        )

        gray = cv2.GaussianBlur(
            gray,
            (21, 21),
            0
        )


        # -----------------------------
        # INITIAL REFERENCE FRAME
        # -----------------------------

        if previous_frame is None:

            previous_frame = gray
            continue


        # -----------------------------
        # MOTION DETECTION
        # -----------------------------

        difference = cv2.absdiff(
            previous_frame,
            gray
        )

        _, threshold = cv2.threshold(
            difference,
            MOTION_THRESHOLD,
            255,
            cv2.THRESH_BINARY
        )

        threshold = cv2.dilate(
            threshold,
            None,
            iterations=2
        )

        contours, _ = cv2.findContours(
            threshold,
            cv2.RETR_EXTERNAL,
            cv2.CHAIN_APPROX_SIMPLE
        )

        camera_motion = False


        # -----------------------------
        # DETECT MOTION REGIONS
        # -----------------------------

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


        # -----------------------------
        # COUNT MOTION FRAMES
        # -----------------------------

        if camera_motion:
            motion_frames += 1
        else:
            motion_frames = 0


        # -----------------------------
        # INTRUSION DETECTION
        # Both conditions must be true
        # -----------------------------

        if (
            motion_frames >= 2
            and pir_state == 1
            and current_time - last_alert_time >= ALERT_COOLDOWN
        ):

            timestamp = datetime.now()

            filename = (
                "cloud_intrusion_"
                + timestamp.strftime("%Y%m%d_%H%M%S")
                + ".jpg"
            )

            filepath = OUTPUT_DIR / filename


            # -----------------------------
            # MARK DETECTED INTRUSION
            # -----------------------------

            cv2.putText(
                frame,
                "INTRUSION DETECTED",
                (15, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 0, 255),
                2
            )


            # -----------------------------
            # SAVE PHOTOGRAPH
            # -----------------------------

            image_saved = cv2.imwrite(
                str(filepath),
                frame
            )

            print("\n===================================")
            print(" INTRUSION DETECTED")
            print("===================================")

            print(
                "Time:",
                timestamp.strftime("%Y-%m-%d %H:%M:%S")
            )

            print("Camera Motion: YES")
            print("Simulated PIR: HIGH")

            if image_saved:
                print("Evidence Saved:", filepath)
            else:
                print("WARNING: Image could not be saved.")


            # -----------------------------
            # PREPARE AWS MQTT MESSAGE
            # -----------------------------

            event_data = {

                "device": "SmartGuard-Pi5",

                "event": "INTRUSION_DETECTED",

                "camera_motion": True,

                "pir_sensor": "SIMULATED",

                "pir_state": "HIGH",

                "timestamp": datetime.now(
                    timezone.utc
                ).isoformat(),

                "evidence_file": (
                    filename if image_saved else None
                )
            }


            # -----------------------------
            # PUBLISH EVENT TO AWS
            # -----------------------------

            try:

                print("\nPublishing intrusion event to AWS...")

                publish_future, _ = connection.publish(
                    topic=TOPIC,
                    payload=json.dumps(event_data),
                    qos=mqtt.QoS.AT_LEAST_ONCE
                )

                publish_future.result(timeout=10)

                print(
                    "AWS IoT: EVENT PUBLISHED SUCCESSFULLY"
                )

                print(
                    json.dumps(event_data, indent=2)
                )

            except Exception as publish_error:

                print(
                    "AWS IoT publish failed:",
                    publish_error
                )


            last_alert_time = current_time

            print("===================================\n")


        # -----------------------------
        # UPDATE REFERENCE FRAME
        # -----------------------------

        previous_frame = gray

        time.sleep(0.1)


# -----------------------------
# STOP MONITORING
# -----------------------------

except KeyboardInterrupt:

    print("\nSmartGuard monitoring stopped by user.")


except Exception as error:

    print("\nSmartGuard Error:", error)


# -----------------------------
# CLEANUP
# -----------------------------

finally:

    if camera is not None:

        if camera_started:
            camera.stop()

        camera.close()

        print("Camera closed.")

    if connection is not None and aws_connected:

        try:

            connection.disconnect().result(timeout=10)

            print("AWS IoT: DISCONNECTED")

        except Exception as error:

            print("AWS disconnect warning:", error)

    print("\nSmartGuard shutdown complete.")

