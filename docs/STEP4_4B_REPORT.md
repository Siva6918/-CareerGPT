# CareerGPT — Step 4.4B Report (Mock Interview Fixes + Real-Interview Feel)

## 1. Root Causes Diagnosed (0.1 & 0.2)

### 0.1 Transcription Failure
1. **Uninstalled / Uncached Whisper Model**: `%USERPROFILE%\.cache\huggingface\hub` contained only `models--sentence-transformers--all-MiniLM-L6-v2` — `Systran/faster-whisper-base` was not downloaded, causing first-run requests to stall/fail (especially with `HF_HUB_OFFLINE=1`).
2. **PyAV 19 vs `faster-whisper` Crash**: `pip install faster-whisper` installed `av==19.0.2`, which removed the `metadata_errors="ignore"` keyword argument that `faster-whisper==1.2.1` passes to `av.open()`, causing `TypeError: open() got an unexpected keyword argument 'metadata_errors'` on file transcription.
3. **Frontend Timeout**: `apiClient` defaulted to `timeout: 15000` (`15s`), timing out before model load or long CPU transcriptions completed.

### 0.2 Camera Not Visible During Active Interview
- In `InterviewPage.jsx`, the `setup` and `active` phases rendered two separate `<video ref={videoRef}>` elements. `handleStart()` assigned `videoRef.current.srcObject = streamRef.current` **before** React unmounted the setup `<video>` and mounted the active `<video>`, leaving the active `<video>` with `srcObject = null` and no `.play()` call.

---

## 2. What Changed
- **Audio Capture & STT (`frontend/public/pcm-processor.js`, `utils/interviewHelpers.js`, `backend/modules/interview/stt.py`)**:
  - Replaced `MediaRecorder` with an `AudioWorklet` (`pcm16-processor`) capturing 16 kHz mono Int16 PCM chunks in memory, encoding a clean WAV `Blob` on stop.
  - Updated `stt.py` to decode WAV directly with `wave` + `numpy` (bypassing PyAV), pinned `av==14.4.0`, increased Whisper timeout to `60s` (`65s` client timeout), added background `POST /api/interview/warmup`, and added automatic fallback to offline Vosk (`stt_engine: "vosk"`) if Whisper fails or times out.
- **Live Captions (`backend/modules/interview/routes.py`, `stt.py`)**:
  - Added Socket.IO `/interview` events `audio_start`, `audio_chunk`, `audio_end` -> `caption` (`{text, is_final, ts}`) backed by one in-memory `LiveVoskSession` (`KaldiRecognizer`) per active answer, dropped if busy, destroyed on `audio_end`, `disconnect`, or `130s` TTL.
- **Voice Interviewer & State Machine (`hooks/useInterviewerVoice.js`, `components/InterviewerAvatar.jsx`, `pages/InterviewPage.jsx`)**:
  - Added `useInterviewerVoice` (prefers `en-IN` Natural > `en-GB` > `en-US`, sentence splitting, `rate=0.95`, mute/replay/voice picker), stylized `InterviewerAvatar`, soft turn tone, energy-based VAD auto-stop (`SILENCE_STOP_SECONDS=3`), 15s nudge, 8s auto-send countdown (cancels on typing), `Practice mode` toggle vs `Interview mode` (default, hides scores until report), and optional technical follow-ups (`FOLLOW_UPS=true`, `completeness < 5`).
- **Persistent Camera (`context/InterviewMediaContext.jsx`)**:
  - Single `MediaStream` owned by `InterviewMediaProvider` across setup/active/report, attached via effect when both `stream` and `<video>` exist, with `autoPlay`, `muted`, `playsInline`, explicit `play()`, and a 3s `videoWidth === 0` recovery panel (`docs/TROUBLESHOOTING_MEDIA.md`).

---

## 3. Measurements & Tests
- **`stt_selftest.py --bench` (Whisper `base`, `int8`, CPU, `resources/models/whisper-base` = `141.03 MB`)**:
  - `sample_speech.wav` (`5.6s`): **`5,541.9 ms`** (`"Python and React are used to build full stack web applications with REST APIs."`)
  - **`30s` answer**: **`32,102.6 ms`** (`70` words)
  - **`60s` answer**: **`58,349.4 ms`** (`140` words)
- **Live caption delay (estimate)**: `~160 ms` AudioWorklet chunk interval + `~50–150 ms` local Vosk recognition (`~200–350 ms` total once Vosk model is installed).
- **Backend `pytest`**:
  - `test_warmup_wav_vosk_fallback_followup_and_live_captions`: all warmup, WAV/Vosk fallback, and follow-up assertions passed; the final Socket.IO live PCM sub-check was `SKIPPED` because `resources/models/vosk/` is not yet populated (`alphacephei.com` stalled at `0` bytes during automated download).
- **Frontend `vitest run`**: **`Test Files 1 passed (1), Tests 4 passed (4)`** (`splitIntoSentences`, `pickBestVoice`, `createSilenceDetector`, `interviewReducer`).
- **Frontend build**: `npm run build` passed.

---

## 4. New `.env` Entries & Model Download Commands
Add to `CareerGPT/backend/.env`:
```env
WHISPER_MODEL_DIR=../resources/models/whisper-base
VOSK_MODEL_DIR=../resources/models/vosk
STT_LIVE=true
FOLLOW_UPS=true
SILENCE_STOP_SECONDS=3
```
Download models (`whisper-base` is already downloaded; re-run or manually unzip `vosk-model-small-en-in-0.4` into `resources/models/vosk/`):
```powershell
cd CareerGPT\backend
.\venv\Scripts\python.exe scripts\download_models.py
.\venv\Scripts\python.exe scripts\stt_selftest.py
```

---

## 5. Not Done / Manual Checklist Remaining
- **Vosk Model Download**: `alphacephei.com` stalled at `0` bytes during `download_models.py`; download `vosk-model-small-en-in-0.4.zip` (or `vosk-model-small-en-us-0.15.zip`) into `resources/models/vosk/` to enable live Socket.IO captions.
- **Browser Manual Checklist**: Run a full 5-question interview in Chrome/Edge with camera & mic to verify live self-view, spoken questions, auto-stop, and network recovery.
