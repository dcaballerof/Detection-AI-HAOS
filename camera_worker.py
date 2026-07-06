"""Vision AI for Home Assistant - main entrypoint."""
import os, json, threading, logging, asyncio
from detector import DetectionEngine
from mqtt_client import MqttClient
from camera_worker import CameraWorker
from learning import LearningStore
from web import create_app
import uvicorn

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("vision_ai")

def load_cfg():
    cams_raw = os.environ.get("CAMERAS_JSON", "[]")
    try:
        cams = json.loads(cams_raw) if cams_raw.strip().startswith("[") else []
    except Exception:
        cams = []
    return {
        "mqtt_host": os.environ.get("MQTT_HOST", "core-mosquitto"),
        "mqtt_port": int(os.environ.get("MQTT_PORT", "1883")),
        "mqtt_user": os.environ.get("MQTT_USER", ""),
        "mqtt_password": os.environ.get("MQTT_PASSWORD", ""),
        "topic_prefix": os.environ.get("MQTT_TOPIC_PREFIX", "vision_ai"),
        "interval": float(os.environ.get("DETECTION_INTERVAL", "1.0")),
        "confidence": float(os.environ.get("CONFIDENCE_THRESHOLD", "0.5")),
        "learning": os.environ.get("LEARNING_MODE", "true").lower() == "true",
        "face": os.environ.get("ENABLE_FACE", "true").lower() == "true",
        "plate": os.environ.get("ENABLE_PLATE", "true").lower() == "true",
        "cameras": cams,
    }

def main():
    cfg = load_cfg()
    log.info("Iniciando Vision AI con %d cámara(s)", len(cfg["cameras"]))

    store = LearningStore("/share/vision_ai/learning.db")
    engine = DetectionEngine(
        confidence=cfg["confidence"],
        enable_face=cfg["face"],
        enable_plate=cfg["plate"],
        faces_dir="/share/vision_ai/faces",
    )
    mqtt = MqttClient(
        host=cfg["mqtt_host"], port=cfg["mqtt_port"],
        user=cfg["mqtt_user"], password=cfg["mqtt_password"],
        topic_prefix=cfg["topic_prefix"],
    )
    mqtt.connect()
    mqtt.publish_discovery(cfg["cameras"])

    workers = []
    for cam in cfg["cameras"]:
        w = CameraWorker(cam, engine, mqtt, store,
                         interval=cfg["interval"],
                         learning=cfg["learning"])
        t = threading.Thread(target=w.run, daemon=True, name=f"cam-{cam.get('name')}")
        t.start()
        workers.append(w)

    app = create_app(store, workers, engine, cfg)
    uvicorn.run(app, host="0.0.0.0", port=8099, log_level="info")

if __name__ == "__main__":
    main()
