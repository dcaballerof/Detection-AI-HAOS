"""Cliente MQTT con auto-descubrimiento de Home Assistant."""
import json, logging, time
import paho.mqtt.client as mqtt
log = logging.getLogger("mqtt")

class MqttClient:
    def __init__(self, host, port, user, password, topic_prefix):
        self.host = host; self.port = port
        self.user = user; self.password = password
        self.prefix = topic_prefix
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="vision_ai_ha")
        if user:
            self.client.username_pw_set(user, password)

    def connect(self):
        try:
            self.client.connect(self.host, self.port, 60)
            self.client.loop_start()
            log.info("MQTT conectado a %s:%s", self.host, self.port)
        except Exception as e:
            log.error("MQTT no conectó: %s", e)

    def publish_discovery(self, cameras):
        for cam in cameras:
            name = cam.get("name", "cam")
            for category in ["person", "animal", "vehicle", "plate", "face"]:
                uid = f"vision_ai_{name}_{category}"
                topic = f"homeassistant/binary_sensor/{uid}/config"
                payload = {
                    "name": f"Vision AI {name} {category}",
                    "unique_id": uid,
                    "state_topic": f"{self.prefix}/{name}/{category}/state",
                    "json_attributes_topic": f"{self.prefix}/{name}/{category}/attributes",
                    "payload_on": "ON", "payload_off": "OFF",
                    "device_class": "motion" if category == "person" else None,
                    "device": {
                        "identifiers": [f"vision_ai_{name}"],
                        "name": f"Vision AI - {name}",
                        "manufacturer": "Vision AI",
                        "model": "RTSP Analyzer",
                    },
                }
                self.client.publish(topic, json.dumps(payload), retain=True)

    def publish_event(self, camera, category, detections):
        base = f"{self.prefix}/{camera}/{category}"
        self.client.publish(f"{base}/state", "ON", retain=False)
        self.client.publish(f"{base}/attributes",
                            json.dumps({"detections": detections, "ts": time.time()}),
                            retain=False)
        # Evento global para automatizaciones
        self.client.publish(f"{self.prefix}/events",
                            json.dumps({"camera": camera, "category": category,
                                        "detections": detections, "ts": time.time()}))

    def publish_clear(self, camera, category):
        self.client.publish(f"{self.prefix}/{camera}/{category}/state", "OFF", retain=False)
