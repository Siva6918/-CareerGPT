# CareerGPT — 8-Minute Viva & Demo Script

## Demo Accounts (Seeded in `careergpt_demo` via `backend/scripts/seed_demo.py`)
| Tier | Email | Password | State |
|---|---|---|---|
| New Student | `new@careergpt.demo` | `DemoPass123!` | Onboarding complete, no resume/interview yet |
| Mid-Way | `mid@careergpt.demo` | `DemoPass123!` | Partial ATS + weak completeness + active roadmap |
| Strong | `strong@careergpt.demo` | `DemoPass123!` | High CRS (`Interview ready`), strong across all modules |

## Minute-by-Minute Walkthrough
1. **0:00–1:00 | Landing & Architecture:** Open `http://localhost:5173`. Show the 6-module workflow videos with `.vtt` subtitles and pond-ripple UI.
2. **1:00–2:00 | Login & Dashboard (`mid@careergpt.demo`):** Sign in. Point out the CRS ring gauge, 5 readiness dimensions, and the Mentor Agent speech bubble (`Why this?` popover).
3. **2:00–3:30 | Module 1 — Resume ATS (`/app/resume`):** Upload a sample PDF resume against **Full Stack Developer**. Show ATS score (`skill_coverage` + `semantic_match` + `structure` + `impact`), missing market-demand chips, and rule-based tips. Mention Tesseract OCR support for scanned PDFs/PNGs.
4. **3:30–5:00 | Module 2 — Mock Interview (`/app/interview`):** Start a 3-question **Practice mode** interview. Show self-view camera, spoken question, live Vosk captions while speaking, Whisper `base.en` final transcript, rubric feedback, and the final report (Answer Quality + advisory Composure).
5. **5:00–6:00 | Module 3 — Skill Gap & Roadmap (`/app/skillgap`):** Show Core vs Extended skills, ecosystem selector, 4-week topological roadmap with curated link-checked resources, and task checkboxes.
6. **6:00–7:00 | Module 4 — Job Recommender (`/app/jobs`):** Show semantic + skill-overlap matches over the 7,376-posting 2023–24 sample dataset, filters, and Save job toggle.
7. **7:00–8:00 | Module 5 — CRS & Mentor Closed Loop (`/app/crs`, `/app/mentor`):** Show provisional vs trained mode badge, Recharts contributions & history, Methodology drawer (215-row MBA academic baseline benchmark vs CSE pilot plan), and Mentor weekly plan + outcome log.

## What If Internet or the LLM Fails?
- **LLM (`Gemini` / `Groq`) unavailable or rate-limited:** CareerGPT automatically falls back to deterministic rule-based mode (`"Rule-based fallback"` badge shown honestly in the UI): emergency interview question bank, deterministic rubric fallback, template roadmap text, and policy-based Mentor suggestions.
- **Offline mode:** MiniLM, FAISS indexes, EfficientNetB2 `.tflite`, Whisper `base.en`, and Vosk `vosk-model-small-en-in-0.4` all run locally on CPU with `HF_HUB_OFFLINE=1`.
- **Database backup:** Ensure MongoDB Atlas IP allowlist is active before the demo, or point `MONGODB_URI` to local MongoDB if offline.
