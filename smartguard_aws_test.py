
import json
from pathlib import Path
from datetime import datetime, timezone

from awscrt import mqtt
from awsiot import mqtt_connection_builder

# SmartGuard AWS IoT connection test
ENDPOINT = "a1aur14ev3gfxk-ats.iot.us-east-2.amazonaws.com"
CLIENT_ID = "RaspberryPi5"
TOPIC = "raspberrypi5/lab"

CERT_DIR = Path.home() / "aws-iot-lab" / "certs"
CERT = next(CERT_DIR.glob("*-certificate.pem.crt"))
KEY = next(CERT_DIR.glob("*-private.pem.key"))
ROOT_CA = CERT_DIR / "AmazonRootCA1.pem"

print("SmartGuard AWS IoT Connection Test")

connection = mqtt_connection_builder.mtls_from_path(
    endpoint=ENDPOINT,
    cert_filepath=str(CERT),
    pri_key_filepath=str(KEY),
    ca_filepath=str(ROOT_CA),
    client_id=CLIENT_ID,
    clean_session=True,
    keep_alive_secs=30,
)

try:
    print("Connecting to AWS IoT Core...")
    connection.connect().result(timeout=20)
    print("CONNECTED TO AWS IOT CORE")

    message = {
        "device": "SmartGuard-Pi5",
        "event": "CONNECTION_TEST",
        "status": "SUCCESS",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    print("Publishing test message...")

    publish_future, _ = connection.publish(
        topic=TOPIC,
        payload=json.dumps(message),
        qos=mqtt.QoS.AT_LEAST_ONCE,
    )

    publish_future.result(timeout=20)
    print("MESSAGE PUBLISHED SUCCESSFULLY")
    print(json.dumps(message, indent=2))

finally:
    print("Disconnecting...")
    connection.disconnect().result(timeout=10)
