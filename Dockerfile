"""Almacén SQLite para modo aprendizaje / feedback."""
import sqlite3, os, json, time, threading, cv2, hashlib
class LearningStore:
    def __init__(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path = path
        self._lock = threading.Lock()
        self._init()

    def _c(self):
        c = sqlite3.connect(self.path)
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _init(self):
        with self._c() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS detections(
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, camera TEXT, category TEXT,
              label TEXT, confidence REAL,
              bbox TEXT, extra TEXT, snapshot TEXT,
              feedback TEXT DEFAULT NULL);
            CREATE TABLE IF NOT EXISTS false_positives(
              camera TEXT, category TEXT, signature TEXT,
              count INTEGER DEFAULT 1,
              PRIMARY KEY(camera, category, signature));
            """)

    @staticmethod
    def _sig(det):
        b = det.get("bbox", [])
        # Firma por zona aproximada del bbox (grid de 40px)
        key = f"{det.get('label')}:{[int(v)//40 for v in b]}:{json.dumps(det.get('extra',{}), sort_keys=True)}"
        return hashlib.sha1(key.encode()).hexdigest()[:16]

    def is_false_positive(self, camera, det):
        with self._c() as c:
            r = c.execute(
                "SELECT count FROM false_positives WHERE camera=? AND category=? AND signature=?",
                (camera, det["category"], self._sig(det))).fetchone()
        return bool(r and r[0] >= 2)

    def record_detection(self, camera, category, items, frame):
        snap_dir = "/share/vision_ai/snapshots"
        os.makedirs(snap_dir, exist_ok=True)
        fn = f"{camera}_{int(time.time()*1000)}.jpg"
        path = os.path.join(snap_dir, fn)
        try: cv2.imwrite(path, frame)
        except Exception: path = ""
        with self._c() as c:
            for d in items:
                c.execute("""INSERT INTO detections
                    (ts,camera,category,label,confidence,bbox,extra,snapshot)
                    VALUES(?,?,?,?,?,?,?,?)""",
                    (time.time(), camera, category, d["label"], d["confidence"],
                     json.dumps(d["bbox"]), json.dumps(d.get("extra", {})), path))

    def list_recent(self, limit=50):
        with self._c() as c:
            rows = c.execute("""SELECT id,ts,camera,category,label,confidence,
                                       bbox,extra,snapshot,feedback
                                FROM detections ORDER BY id DESC LIMIT ?""",
                             (limit,)).fetchall()
        return [{
            "id": r[0], "ts": r[1], "camera": r[2], "category": r[3],
            "label": r[4], "confidence": r[5], "bbox": json.loads(r[6]),
            "extra": json.loads(r[7]), "snapshot": r[8], "feedback": r[9],
        } for r in rows]

    def feedback(self, det_id, verdict):
        """verdict: 'true' (correcta) o 'false' (falsa alarma)."""
        with self._c() as c:
            row = c.execute("SELECT camera,category,label,bbox,extra FROM detections WHERE id=?",
                            (det_id,)).fetchone()
            if not row: return False
            camera, category, label, bbox, extra = row
            c.execute("UPDATE detections SET feedback=? WHERE id=?", (verdict, det_id))
            if verdict == "false":
                det = {"label": label, "bbox": json.loads(bbox), "extra": json.loads(extra)}
                sig = self._sig(det)
                c.execute("""INSERT INTO false_positives(camera,category,signature,count)
                             VALUES(?,?,?,1)
                             ON CONFLICT(camera,category,signature)
                             DO UPDATE SET count=count+1""",
                          (camera, category, sig))
        return True
