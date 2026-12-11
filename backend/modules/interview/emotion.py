"""Facial emotion inference pipeline (EfficientNetB2 112x112x3, lazy-loaded, in-memory only)."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from modules.skills.mapper import resolve_models_dir

_EMOTION_LOCK = threading.Lock()
_EMOTION_SINGLETON: EmotionPredictor | None = None


def preprocess_face_crop(bgr_or_gray: np.ndarray, img_size: int = 112) -> np.ndarray:
    """Resize face crop to (1, img_size, img_size, 3) float32 matching EfficientNetB2 training."""
    if bgr_or_gray.ndim == 2:
        gray = bgr_or_gray
    elif bgr_or_gray.shape[2] == 1:
        gray = bgr_or_gray[:, :, 0]
    else:
        gray = cv2.cvtColor(bgr_or_gray, cv2.COLOR_BGR2GRAY)

    # Replicate grayscale -> 3 channels [0..255] float32 (EfficientNetB2 includes Rescaling/Norm layer internally)
    resized = cv2.resize(gray, (img_size, img_size), interpolation=cv2.INTER_LINEAR)
    rgb = np.stack([resized, resized, resized], axis=-1).astype(np.float32)
    return np.expand_dims(rgb, axis=0)


class EmotionPredictor:
    """Lazy-loaded OpenCV Haar face detector + Keras/TFLite emotion classifier."""

    def __init__(self, models_dir: str | Path | None = None, backend: str | None = None) -> None:
        if not os.environ.get("KERAS_HOME"):
            import tempfile

            os.environ["KERAS_HOME"] = str(Path(tempfile.gettempdir()) / "keras_home")
        import tensorflow as tf

        mdir = resolve_models_dir(models_dir)
        labels_path = mdir / "emotion_labels.json"
        metrics_path = mdir / "emotion_metrics.json"
        self.labels: list[str] = json.loads(labels_path.read_text(encoding="utf-8"))
        metrics = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.exists() else {}
        self.img_size: int = int(metrics.get("img_size", 112))

        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self.face_cascade = cv2.CascadeClassifier(cascade_path)

        chosen = (backend or os.getenv("EMOTION_BACKEND", "tflite")).strip().lower()
        self.backend = chosen
        self._keras_fn = None
        self._infer_lock = threading.Lock()
        self._tflite_interp = None
        self._tflite_in = None
        self._tflite_out = None

        if chosen == "tflite":
            tfl_path = mdir / "emotion_cnn.tflite"
            self._tflite_interp = tf.lite.Interpreter(
                model_path=str(tfl_path),
                num_threads=1,
                experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_WITHOUT_DEFAULT_DELEGATES,
            )
            self._tflite_interp.allocate_tensors()
            self._tflite_in = self._tflite_interp.get_input_details()[0]["index"]
            self._tflite_out = self._tflite_interp.get_output_details()[0]["index"]
        else:
            keras_path = mdir / "emotion_cnn.keras"
            model = tf.keras.models.load_model(str(keras_path), compile=False)

            @tf.function(input_signature=[tf.TensorSpec(shape=[1, self.img_size, self.img_size, 3], dtype=tf.float32)])
            def _infer(x):
                return model(x, training=False)

            self._keras_fn = _infer
            # Warm up once
            _ = self._keras_fn(tf.zeros([1, self.img_size, self.img_size, 3], dtype=tf.float32))

    def predict_tensor(self, tensor: np.ndarray) -> np.ndarray:
        if self.backend == "tflite" and self._tflite_interp is not None:
            with self._infer_lock:
                self._tflite_interp.set_tensor(self._tflite_in, tensor.astype(np.float32))
                self._tflite_interp.invoke()
                return self._tflite_interp.get_tensor(self._tflite_out)[0].copy()
        import tensorflow as tf

        out = self._keras_fn(tf.convert_to_tensor(tensor, dtype=tf.float32))
        return out.numpy()[0]

    def detect_and_crop(self, img_bgr: np.ndarray) -> np.ndarray | None:
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
        if len(faces) == 0:
            return None
        # Largest face with 15% margin
        x, y, w, h = max(faces, key=lambda b: int(b[2]) * int(b[3]))
        mx = int(w * 0.15)
        my = int(h * 0.15)
        h_img, w_img = gray.shape[:2]
        x1 = max(0, x - mx)
        y1 = max(0, y - my)
        x2 = min(w_img, x + w + mx)
        y2 = min(h_img, y + h + my)
        return gray[y1:y2, x1:x2]

    def predict_frame_bytes(self, jpeg_bytes: bytes) -> dict[str, Any]:
        """Decode JPEG frame in memory, detect face, and return emotion probs (never saves frames)."""
        arr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            return {"face": False, "label": "unknown", "probs": {lbl: 0.0 for lbl in self.labels}}

        crop = self.detect_and_crop(img)
        if crop is None:
            return {"face": False, "label": "unknown", "probs": {lbl: 0.0 for lbl in self.labels}}

        tensor = preprocess_face_crop(crop, img_size=self.img_size)
        probs_arr = self.predict_tensor(tensor)
        probs = {lbl: round(float(p), 4) for lbl, p in zip(self.labels, probs_arr)}
        top_lbl = max(probs, key=probs.get)
        return {"face": True, "label": top_lbl, "probs": probs}


def get_emotion_predictor(models_dir: str | Path | None = None) -> EmotionPredictor:
    global _EMOTION_SINGLETON
    if _EMOTION_SINGLETON is None:
        with _EMOTION_LOCK:
            if _EMOTION_SINGLETON is None:
                _EMOTION_SINGLETON = EmotionPredictor(models_dir)
    return _EMOTION_SINGLETON
