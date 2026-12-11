# CareerGPT Model & Index Assets

| Asset | Produced By | Size | Notes |
|---|---|---|---|
| `jobs.faiss` | `ml-notebooks/02_job_index_faiss.ipynb` | 11.06 MB | `IndexFlatIP`, 7,376 normalized 384-d MiniLM vectors |
| `jobs_meta.parquet` | `ml-notebooks/02_job_index_faiss.ipynb` | 1.57 MB | Metadata for 7,376 IT/software postings |
| `jobs_skills.parquet` | `backend/scripts/precompute_job_skills.py` | 76.8 KB | Precomputed canonical tech skills per `job_id` (loaded at startup in `backend/modules/jobs/engine.py`) |
| `embedding_config.json` | `ml-notebooks/02_job_index_faiss.ipynb` | 0.3 KB | `all-MiniLM-L6-v2`, dim 384, `max_seq_length=256` |
| `skills_vocab.json` | `ml-notebooks/03_skills_vocab_onet.ipynb` | 480.4 KB | Canonical skills + aliases |
| `skills.faiss` | `ml-notebooks/03_skills_vocab_onet.ipynb` | 4.03 MB | Canonical skill embeddings |
| `skills_meta.json` | `ml-notebooks/03_skills_vocab_onet.ipynb` | 81.1 KB | Canonical skill index mapping |
| `role_requirements.json` | `ml-notebooks/03_skills_vocab_onet.ipynb` | 1.02 MB | O*NET tech role skill requirements |
| `track_requirements.json` | `backend/modules/resume/tracks.py` | ~15 KB | 10 curated Career Tracks with market demand shares |
| `crs_baseline.joblib` | `ml-notebooks/04_crs_baseline.ipynb` | 2.2 KB | Academic-only baseline CRS pipeline |
| `crs_baseline_features.json` | `ml-notebooks/04_crs_baseline.ipynb` | 0.2 KB | Feature list for baseline CRS |
| `emotion_cnn.keras` / `.tflite` | `ml-notebooks/01_fer2013_emotion_cnn.ipynb` | 89.25 MB / 29.44 MB | `EfficientNetB2_112x112x3` (`tensorflow==2.21.0`). Default runtime backend: `.tflite` (`16.13 ms` median vs `.keras` `69.38 ms`). |
| `whisper-base.en/` (default) / `whisper-base/` (fallback) | `backend/scripts/download_models.py` | ~141 MB | `faster-whisper` (`base.en` default, `base` fallback, `int8`, CPU) for final answer transcription. |
| `vosk/` | `backend/scripts/download_models.py` | ~40 MB (optional) | Offline Vosk (`vosk-model-small-en-in-0.4`) for live Socket.IO captions & fallback. |

## Emotion Model Preprocessing (`backend/modules/interview/emotion.py`)
- **Face Detection**: OpenCV Haar frontal-face cascade (`haarcascade_frontalface_default.xml`), largest face + 15% margin.
- **Image Preprocessing**: Convert to grayscale -> resize to `112x112` (bilinear) -> replicate to 3 channels `[0..255]` `float32` (EfficientNetB2 includes its internal `Rescaling`/`Normalization` layer).
- **Class Order (`emotion_labels.json`)**: `["angry", "disgust", "fear", "happy", "neutral", "sad", "surprise"]`.
- **Parity Verified**: `max_diff = 1.07e-06` across 20 FER-2013 test images; `66.40%` accuracy on a 500-image FER-2013 test sample.
