
import cv2
import time
from pathlib import Path
from datetime import datetime
from picamera2 import Picamera2

# SmartGuard - Phase 2: Motion Detection
MIN_MOTION_AREA = 1500
MOTION_THRESHOLD = 25
ALERT_COOLDOWN = 8

OUTPUT_DIR = Path.home() / "smartguard" / "motion_events"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

camera = Picamera2()
config = camera.create_video_configuration(
    main={"size": (640, 480), "format": "RGB888"}
)
camera.configure(config)

previous_frame = None
last_alert_time = 0
motion_frames = 0

try:
    camera.start()
    time.sleep(2)

    print("SmartGuard camera initialized.")
    print("Intrusion monitoring ACTIVE.")
    print("Move in front of the camera to test.")
    print("Press Ctrl+C to stop.\n")

    while True:
        frame = camera.capture_array()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (21, 21), 0)

        if previous_frame is None:
            previous_frame = gray
            continue

        difference = cv2.absdiff(previous_frame, gray)
        _, mask = cv2.threshold(
            difference, MOTION_THRESHOLD, 255, cv2.THRESH_BINARY
        )
        mask = cv2.dilate(mask, None, iterations=2)

        contours, _ = cv2.findContours(
            mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        motion_found = False

        for contour in contours:
            if cv2.contourArea(contour) < MIN_MOTION_AREA:
                continue

            motion_found = True
            x, y, w, h = cv2.boundingRect(contour)
            cv2.rectangle(
                frame, (x, y), (x + w, y + h), (0, 0, 255), 2
            )

        if motion_found:
            motion_frames += 1
        else:
            motion_frames = 0

        now = time.time()

        if motion_frames >= 2 and now - last_alert_time >= ALERT_COOLDOWN:
            timestamp = datetime.now()
            filename = (
                f"intrusion_{timestamp.strftime('%Y%m%d_%H%M%S')}.jpg"
            )
            filepath = OUTPUT_DIR / filename

            cv2.putText(
                frame,
                "MOTION DETECTED",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 0, 255),
                2,
            )

            saved = cv2.imwrite(str(filepath), frame)

            print(
                f"[{timestamp.strftime('%Y-%m-%d %H:%M:%S')}] "
                "MOTION DETECTED"
            )

            if saved:
                print(f"Evidence saved: {filepath}\n")
            else:
                print("WARNING: Could not save evidence image.\n")

            last_alert_time = now

        previous_frame = gray
        time.sleep(0.1)

except KeyboardInterrupt:
    print("\nSmartGuard monitoring stopped.")

finally:
    camera.stop()
    camera.close()
