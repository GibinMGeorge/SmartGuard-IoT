# SmartGuard - IoT Intrusion Detection System

IFT 598 Final Exam Project

## Hardware
- Raspberry Pi 5 (8 GB)
- Arducam OV5647 5MP camera
- Raspberry Pi 5 compatible CSI ribbon cable

## Software
- Python 3
- Picamera2
- OpenCV
- AWS IoT Device SDK for Python v2

## Cloud Services
- AWS IoT Core (MQTT)
- Amazon DynamoDB
- Amazon SNS

## Main Program
smartguard_final.py

## Run
cd ~/smartguard
.venv/bin/python smartguard_final.py

## AWS Configuration
The scripts use an AWS IoT endpoint and certificate paths.
Valid AWS IoT certificates, private keys, and permissions
must be configured separately.

## Security
Private keys, certificates, and virtual environments
are not included in this submission.

## Notes
The PIR sensor is simulated in software.
Intrusion photographs are stored locally on the Raspberry Pi.
