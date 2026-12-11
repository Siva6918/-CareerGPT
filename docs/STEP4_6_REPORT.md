# CareerGPT — Step 4.6 Report: Mentor Agent

**Branch:** `feature/step4-6-mentor` (from `feature/step4-5-crs`)

## 1. Prerequisites Verified
- `backend/llm_client.py` (`6568` bytes) — implemented with Gemini primary / Groq fallback and Pydantic JSON validation.
- `backend/modules/crs/service.py` (`recompute_and_store`) — implemented in Step 4.5.
- `frontend/public/logo.png` — used as the CareerGPT Mentor mascot.

## 2. Backend Implementation (`backend/modules/mentor/`)
- **`tools.py` (Observe — read-only, no PII/raw text):**
  - `get_user_state`, `get_crs_breakdown`, `get_resume_findings`, `get_interview_findings`, `get_roadmap_status`, `get_action_history`, and `build_observation`.
  - Automatically expires open `mentor_log` items older than 7 days.
- **`policy.py` (Deterministic Policy):**
  - Enforces gating (`complete_profile` -> `fix_resume` -> `practice_interview` -> `update_roadmap`), stalled-roadmap priority (`>= 7` days, progress `< 100%`), high-CRS handling (`>= 80` and all core features `>= 60%` -> `explore_jobs` / `maintain`), and `expected_gain / effort` ranking with 24-hour dismissal/completion/snooze suppression (unless the underlying feature score changed).
- **`service.py` (Hybrid LLM Guardrail, Cache, Closed Loop):**
  - `MentorLLMOutput` validated against top-3 policy candidates; rejects invalid action types, malformed/timed-out responses, or promise/guarantee wording, falling back to `mode: "rule"` templates.
  - 10-minute in-memory decision cache keyed by `latest_scores` state hash + `use_llm` flag; invalidated on `on_event`, `submit_feedback`, or `update_mentor_settings`.
  - `on_event(user_id, event, db)` closes matching open `mentor_log` items (`status: "done"`) and records `outcome` (`crs_delta`, `feature_delta`).
  - Hooked `on_event` into `resume/service.py`, `interview/service.py`, `skillgap/service.py`, and `profile/routes.py`.
- **`routes.py`:**
  - `POST /api/mentor/next` (rate-limited 30/min)
  - `POST /api/mentor/feedback` (`dismissed | snoozed | done`)
  - `GET /api/mentor/log`
  - `GET /api/mentor/weekly-plan`
  - `PUT /api/mentor/settings` (`use_llm`, `snooze_hours`)

## 3. Evaluation (`backend/scripts/eval_mentor.py` -> `docs/results/mentor_eval.csv`)
Ran all 12 synthetic student states through both `policy.decide_candidates` and `_try_llm_decision` (configured provider: `gemini:gemini-2.5-flash`):
- **Policy accuracy on 12 synthetic states:** `12/12 (100%)` matched expected action types.
- **LLM live evaluation:** `valid_llm = 0/12`, `invalid_fallback = 100.0%` (`llm_client` received `ClientError` from Gemini API), demonstrating graceful fallback to `mode = "rule"` on all 12 states.
- **Latency:** `mean = 582.2 ms`, `p95 = 2835.5 ms`.

## 4. Frontend Implementation (`frontend/src/`)
- **`api/mentor.js`**: Wired all 5 Mentor endpoints.
- **`pages/DashboardPage.jsx`**: Replaced the placeholder Mentor bubble with the real recommendation, `/logo.png` mascot, `font-hand` speech bubble, `"Why this?"` popover, `last_outcome` line, `"Not now"` (snooze), and `"Dismiss"` controls.
- **`pages/MentorPage.jsx`**: Built `/app/mentor` with current recommendation card, context chips, weekly plan checklist, progress log timeline, AI-wording toggle, snooze length selector, and loading/error/empty states.

## 5. Verification Results
- **Backend (`pytest -q`, with `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`):** `42 passed, 2 skipped, 13 warnings in 126.25s` (15 new tests in `tests/test_mentor.py` including 12 synthetic policy states, mocked LLM guardrails, closed-loop `on_event`, cache invalidation, feedback, weekly plan, settings, and rate limit).
- **Frontend (`npm run build`):** `vite build` succeeded (`dist/assets/index-BAEuYtjp.js`, `10.10s`).
- **Frontend (`npx vitest run`):** `1 passed (4 tests)`.

## 6. Untested / Remaining Notes
- Live Gemini LLM wording agreement could not be measured because `GEMINI_API_KEY` in `.env` returned `ClientError` during `eval_mentor.py` (guardrails and fallback were verified both live via `ClientError` and via mocked unit tests).
- Interactive browser walkthrough with 3 seeded users (new, mid-way, strong) was not run in this session; backend routes and frontend build/unit tests were verified instead.
