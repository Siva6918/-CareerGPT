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
| `emotion_cnn.keras` / `.tflite` | `ml-notebooks/01_fer2013_emotion_cnn.ipynb` | 89.25 MB / 29.44 MB | `EfficientNetB2_112x112x3` (`tensorflow==2.21.0`) |
