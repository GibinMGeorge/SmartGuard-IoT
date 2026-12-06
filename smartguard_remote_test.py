
import json
import time
from pathlib import Path

from awscrt import mqtt
from awsiot import mqtt_connection_builder

# SmartGuard - Remote Configuration Test

ENDPOINT = "a1aur14ev3gfxk-ats.iot.us-east-2.amazonaws.com"
CLIENT_ID = "RaspberryPi5"
TOPIC = "raspberrypi5/lab"

CERT_DIR = Path.home() / "aws-iot-lab" / "certs"
CERT = next(CERT_DIR.glob("*-certificate.pem.crt"))
KEY = next(CERT_DIR.glob("*-private.pem.key"))
ROOT_CA = CERT_DIR / "AmazonRootCA1.pem"

monitoring_enabled = True


def on_message(topic, payload, dup, qos, retain, **kwargs):
    global monitoring_enabled

    try:
        message = json.loads(payload.decode("utf-8"))

        if message.get("type") != "SMARTGUARD_CONFIG":
            return

        enabled = message.get("monitoring_enabled")

        if not isinstance(enabled, bool):
            print("Invalid monitoring configuration received.")
            return

        monitoring_enabled = enabled

        print("\nREMOTE CONFIGURATION RECEIVED")

        if monitoring_enabled:
            print("Monitoring: ENABLED")
        else:
            print("Monitoring: DISABLED")

        print("Configuration updated successfully.\n")

    except (ValueError, UnicodeDecodeError) as error:
        print("Invalid message:", error)


connection = mqtt_connection_builder.mtls_from_path(
    endpoint=ENDPOINT,
    cert_filepath=str(CERT),
    pri_key_filepath=str(KEY),
    ca_filepath=str(ROOT_CA),
    client_id=CLIENT_ID,
    clean_session=True,
    keep_alive_secs=30
)

connected = False

try:
    print("Connecting to AWS IoT Core...")

    connection.connect().result(timeout=20)
    connected = True

    print("AWS IoT: CONNECTED")

    subscribe_future, _ = connection.subscribe(
        topic=TOPIC,
        qos=mqtt.QoS.AT_LEAST_ONCE,
        callback=on_message
    )

    subscribe_future.result(timeout=20)

    print("Subscribed to:", TOPIC)
    print("Waiting for remote configuration commands...")
    print("Press Ctrl+C to stop.\n")

    while True:
        time.sleep(1)

except KeyboardInterrupt:
    print("\nRemote configuration test stopped.")

except Exception as error:
    print("SmartGuard Error:", error)

finally:
    if connected:
        try:
            connection.disconnect().result(timeout=10)
            print("AWS IoT: DISCONNECTED")
        except Exception as error:
            print("Disconnect warning:", error)
