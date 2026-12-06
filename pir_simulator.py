
import time
from datetime import datetime

# SmartGuard - Simulated PIR Sensor
# 0 = No motion
# 1 = Motion detected

print("SmartGuard PIR Sensor Simulation")
print("Sensor Type: Simulated PIR")
print("--------------------------------")

previous_state = None

try:
    for second in range(16):

        # Simulated motion between 5 and 9 seconds
        pir_state = 1 if 5 <= second < 9 else 0

        if pir_state != previous_state:
            timestamp = datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

            if pir_state == 1:
                print(f"[{timestamp}] PIR SIM: MOTION DETECTED")
            else:
                print(f"[{timestamp}] PIR SIM: NO MOTION")

            previous_state = pir_state

        time.sleep(1)

    print("\nPIR simulation completed successfully.")

except KeyboardInterrupt:
    print("\nPIR simulation stopped.")
