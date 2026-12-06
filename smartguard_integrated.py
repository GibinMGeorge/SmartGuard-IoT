
import cv2
import time
from datetime import datetime
from pathlib import Path
from picamera2 import Picamera2

# SmartGuard - Integrated Camera + Simulated PIR
MIN_MOTION_AREA = 1500
MOTION_THRESHOLD = 25
ALERT_COOLDOWN = 8

OUTPUT_DIR = Path.home() / "smartguard" / "motion_events"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Simulated PIR cycle: 20 seconds
# LOW for 5 seconds, HIGH for 10, LOW for 5.
def simulated_pir(elapsed):
    position = elapsed % 20
    return 1 if 5 <= position < 15 else 0


camera = Picamera2()
config = camera.create_video_configuration(
    main={"size": (640, 480), "format": "RGB888"}
)
camera.configure(config)

previous_frame = None
previous_pir = None
motion_frames = 0
last_alert_time = 0
started = False

try:
    camera.start()
    started = True
    time.sleep(2)

    start_time = time.monotonic()

    print("SmartGuard Integrated Intrusion Detection")
    print("Camera: ACTIVE")
    print("PIR Sensor: SIMULATED")
    print("Monitoring: ACTIVE")
    print("Waiting for camera + simulated PIR motion...\n")

    while True:
        now = time.monotonic()
        pir_state = simulated_pir(now - start_time)

        if pir_state != previous_pir:
            status = "MOTION" if pir_state else "NO MOTION"
            print(f"PIR SIM: {status}")
            previous_pir = pir_state

        frame = camera.capture_array()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (21, 21), 0)

        if previous_frame is None:
            previous_frame = gray
            continue

        difference = cv2.absdiff(previous_frame, gray)
        _, mask = cv2.threshold(
            difference, MOTION_THRESHOLD, 255,
            cv2.THRESH_BINARY
        )
        mask = cv2.dilate(mask, None, iterations=2)

        contours, _ = cv2.findContours(
            mask, cv2.RETR_EXTERNAL,
            cv2.CHAIN_APPROX_SIMPLE
        )

        camera_motion = False

        for contour in contours:
            if cv2.contourArea(contour) < MIN_MOTION_AREA:
                continue

            camera_motion = True
            x, y, w, h = cv2.boundingRect(contour)
            cv2.rectangle(
                frame, (x, y), (x + w, y + h),
                (0, 0, 255), 2
            )

        if camera_motion:
            motion_frames += 1
        else:
            motion_frames = 0

        # Intrusion requires camera motion AND simulated PIR HIGH
        if (
            motion_frames >= 2
            and pir_state == 1
            and now - last_alert_time >= ALERT_COOLDOWN
        ):
            timestamp = datetime.now()
            filename = (
                "intrusion_integrated_"
                + timestamp.strftime("%Y%m%d_%H%M%S")
                + ".jpg"
            )
            filepath = OUTPUT_DIR / filename

            cv2.putText(
                frame,
                "INTRUSION DETECTED",
                (15, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7, (0, 0, 255), 2
            )

            saved = cv2.imwrite(str(filepath), frame)

            print(
                f"[{timestamp:%Y-%m-%d %H:%M:%S}] "
                "INTRUSION DETECTED"
            )
            print("Camera Motion: YES")
            print("Simulated PIR: HIGH")
            print(
                f"Evidence: {filepath}"
                if saved else "WARNING: Image save failed"
            )
            print()

            last_alert_time = now

        previous_frame = gray
        time.sleep(0.1)

except KeyboardInterrupt:
    print("\nSmartGuard monitoring stopped.")

finally:
    if started:
        camera.stop()
    camera.close()
