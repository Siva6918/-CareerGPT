# CareerGPT — STT Recording & Evaluation Guide

Use the dev-only STT Lab (`/dev/stt-lab`, enabled when `ENABLE_DEV_TOOLS=1`) to record 10 short technical answers with your team and measure real Word Error Rate (WER) across Whisper (`tiny.en`, `base.en`, `small.en`) and Vosk.

## 10 Reference Paragraphs

1. **Introduction (`01_intro.wav`):**
   `My name is Siva, and I am a final year CSE student at RGMCET focusing on full stack web development with React, Node.js, and MongoDB.`
2. **React State (`02_react.wav`):**
   `In React, useState triggers a re-render when state changes, and stable keys help reconciliation avoid unnecessary DOM updates.`
3. **Node.js & Express (`03_node.wav`):**
   `In Express middleware, we verify the JWT bearer token from the Authorization header before passing control with next.`
4. **Databases (`04_dbms.wav`):**
   `A B-tree index speeds up SELECT queries in PostgreSQL and MongoDB, but too many indexes slow down INSERT and UPDATE operations.`
5. **Project Explanation (`05_project.wav`):**
   `In CareerGPT, we used Sentence-BERT MiniLM embeddings with FAISS cosine similarity to match student resumes against 7,376 job postings.`
6. **REST APIs & Status Codes (`06_api.wav`):**
   `HTTP 401 means authentication failed, 403 means forbidden permissions, and 429 indicates the client hit the API rate limit.`
7. **Docker & Deployment (`07_docker.wav`):**
   `We containerized the Flask backend with Gunicorn using 1 worker and 50 threads behind Caddy for automatic HTTPS.`
8. **Python & FastAPI/Flask (`08_python.wav`):**
   `Pydantic validates incoming JSON payloads so invalid fields return structured 400 error responses instead of 500 crashes.`
9. **Data Structures (`09_dsa.wav`):**
   `A hash table gives O of 1 average lookup time, while breadth-first search finds the shortest path in an unweighted graph.`
10. **Numbers & Acronyms (`10_acronyms.wav`):**
    `Our model achieved 67.6 percent accuracy on FER-2013 using EfficientNetB2 at 112 by 112 resolution and 16 kHz PCM audio.`

## How to Record & Evaluate

1. Start the backend with `ENABLE_DEV_TOOLS=1` and open `/dev/stt-lab`.
2. Check that `AudioContext.sampleRate` and `PCM audio seconds` match wall-clock seconds within 5%, with no clipping warnings.
3. Read each paragraph, save the `.wav` and matching `.txt` into `resources/stt_eval/`.
4. Run:
   ```powershell
   cd backend
   .\venv\Scripts\python.exe scripts\eval_stt.py --dir ..\resources\stt_eval --engines whisper:base.en,whisper:tiny.en,vosk
   ```
5. Pick the default `WHISPER_MODEL` that balances WER (< 0.18) and latency (< 12 s on your target server).
