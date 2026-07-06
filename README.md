name: "Vision AI"
version: "0.1.0"
slug: "vision_ai_ha"
description: "Análisis inteligente de cámaras RTSP: personas, animales, vehículos, matrículas y reconocimiento facial con modo aprendizaje para reducir falsas alarmas."
url: "https://github.com/tu-usuario/vision-ai-ha"
arch:
  - amd64
  - aarch64
init: false
startup: application
boot: auto
hassio_api: true
homeassistant_api: true
host_network: false
ports:
  8099/tcp: 8099
ports_description:
  8099/tcp: "Panel web y API de Vision AI"
map:
  - share:rw
  - ssl
  - media:rw
options:
  mqtt_host: "core-mosquitto"
  mqtt_port: 1883
  mqtt_user: ""
  mqtt_password: ""
  mqtt_topic_prefix: "vision_ai"
  detection_interval: 1.0
  confidence_threshold: 0.5
  learning_mode: true
  enable_face_recognition: true
  enable_license_plate: true
  cameras: []
schema:
  mqtt_host: str
  mqtt_port: port
  mqtt_user: str?
  mqtt_password: password?
  mqtt_topic_prefix: str
  detection_interval: float
  confidence_threshold: float
  learning_mode: bool
  enable_face_recognition: bool
  enable_license_plate: bool
  cameras:
    - name: str
      rtsp_url: str
      detect: ["list(person|animal|vehicle|plate|face)?"]
      zones: ["str?"]
