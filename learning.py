"""Motor de detección: YOLO (OpenVINO backend) + caras + matrículas."""
import os, logging, threading
import numpy as np
log = logging.getLogger("detector")

COCO_MAP = {
    "person": "person",
    "bicycle": "vehicle", "car": "vehicle", "motorcycle": "vehicle",
    "bus": "vehicle", "truck": "vehicle",
    "cat": "animal", "dog": "animal", "bird": "animal",
    "horse": "animal", "sheep": "animal", "cow": "animal",
}

class DetectionEngine:
    def __init__(self, confidence=0.5, enable_face=True, enable_plate=True, faces_dir=None):
        self.confidence = confidence
        self.enable_face = enable_face
        self.enable_plate = enable_plate
        self.faces_dir = faces_dir
        self._lock = threading.Lock()
        self._model = None
        self._ocr = None
        self._known_faces = []  # (name, encoding)
        self._load()

    def _load(self):
        try:
            from ultralytics import YOLO
            model_path = os.environ.get("YOLO_MODEL", "yolov8n.pt")
            self._model = YOLO(model_path)
            # Export/usar OpenVINO si está disponible
            try:
                ov_path = self._model.export(format="openvino", imgsz=640)
                self._model = YOLO(ov_path)
                log.info("YOLO cargado con backend OpenVINO")
            except Exception as e:
                log.warning("OpenVINO no disponible, usando backend por defecto: %s", e)
        except Exception as e:
            log.error("No se pudo cargar YOLO: %s", e)

        if self.enable_plate:
            try:
                import easyocr
                self._ocr = easyocr.Reader(['en', 'es'], gpu=False)
                log.info("OCR de matrículas listo")
            except Exception as e:
                log.warning("OCR no disponible: %s", e)

        if self.enable_face and self.faces_dir:
            self._load_known_faces()

    def _load_known_faces(self):
        try:
            import face_recognition
            os.makedirs(self.faces_dir, exist_ok=True)
            for fn in os.listdir(self.faces_dir):
                if fn.lower().endswith((".jpg", ".png", ".jpeg")):
                    path = os.path.join(self.faces_dir, fn)
                    img = face_recognition.load_image_file(path)
                    encs = face_recognition.face_encodings(img)
                    if encs:
                        name = os.path.splitext(fn)[0]
                        self._known_faces.append((name, encs[0]))
            log.info("Caras conocidas: %d", len(self._known_faces))
        except Exception as e:
            log.warning("face_recognition no disponible: %s", e)

    def add_known_face(self, name, image_bytes):
        import face_recognition
        os.makedirs(self.faces_dir, exist_ok=True)
        path = os.path.join(self.faces_dir, f"{name}.jpg")
        with open(path, "wb") as f:
            f.write(image_bytes)
        self._load_known_faces()

    def detect(self, frame, filters=None):
        """Devuelve lista de {label, category, confidence, bbox, extra}."""
        results = []
        if self._model is None:
            return results
        with self._lock:
            try:
                preds = self._model.predict(frame, conf=self.confidence, verbose=False)
            except Exception as e:
                log.error("Inferencia falló: %s", e)
                return results
        for r in preds:
            names = r.names
            for box in r.boxes:
                cls = int(box.cls[0])
                label = names.get(cls, str(cls))
                cat = COCO_MAP.get(label)
                if not cat:
                    continue
                if filters and cat not in filters and "plate" not in (filters or []) and "face" not in (filters or []):
                    continue
                conf = float(box.conf[0])
                xyxy = [int(v) for v in box.xyxy[0].tolist()]
                results.append({
                    "label": label, "category": cat,
                    "confidence": conf, "bbox": xyxy, "extra": {},
                })

        if self.enable_face and (not filters or "face" in filters):
            results.extend(self._detect_faces(frame))
        if self.enable_plate and (not filters or "plate" in filters):
            results.extend(self._detect_plates(frame, results))
        return results

    def _detect_faces(self, frame):
        out = []
        try:
            import face_recognition
            rgb = frame[:, :, ::-1]
            locs = face_recognition.face_locations(rgb, model="hog")
            encs = face_recognition.face_encodings(rgb, locs)
            for (top, right, bottom, left), enc in zip(locs, encs):
                name = "desconocido"
                if self._known_faces:
                    matches = face_recognition.compare_faces(
                        [e for _, e in self._known_faces], enc, tolerance=0.5)
                    for i, m in enumerate(matches):
                        if m:
                            name = self._known_faces[i][0]; break
                out.append({
                    "label": "face", "category": "face",
                    "confidence": 0.9, "bbox": [left, top, right, bottom],
                    "extra": {"name": name},
                })
        except Exception as e:
            log.debug("face detect fallo: %s", e)
        return out

    def _detect_plates(self, frame, detections):
        out = []
        if not self._ocr:
            return out
        for d in detections:
            if d["category"] != "vehicle":
                continue
            x1, y1, x2, y2 = d["bbox"]
            crop = frame[max(0,y1):y2, max(0,x1):x2]
            if crop.size == 0: continue
            try:
                res = self._ocr.readtext(crop, detail=1, paragraph=False)
                for _, text, conf in res:
                    t = "".join(c for c in text.upper() if c.isalnum())
                    if 5 <= len(t) <= 10 and conf > 0.4:
                        out.append({
                            "label": "plate", "category": "plate",
                            "confidence": float(conf),
                            "bbox": d["bbox"],
                            "extra": {"plate": t},
                        })
            except Exception as e:
                log.debug("OCR fallo: %s", e)
        return out
