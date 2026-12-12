# CareerGPT API Contract

Base path: `/api`
Format: JSON (`application/json`, except `POST /api/resume/analyze` which uses `multipart/form-data`).
Authentication: `Authorization: Bearer <jwt>` required on all endpoints **except** `/api/auth/register`, `/api/auth/login`, and `/api/health`.

During Step 2, all module endpoints return realistic mock payloads with `"mock": true` until real ML/LLM implementations replace them.

## Standard Error Shape

Every failed request returns:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "human readable",
    "fields": {
      "cgpa": "must be 0-10"
    }
  }
}
```

Common error codes: `VALIDATION_ERROR` (400), `UNAUTHORIZED` (401), `FORBIDDEN` (403), `NOT_FOUND` (404), `CONFLICT` (409), `PAYLOAD_TOO_LARGE` (413), `INTERNAL_ERROR` (500).

---

## 1. Health

### `GET /api/health`

Public.

- **Response `200`**:

```json
{
  "status": "ok",
  "db": "up",
  "ocr": "up|down",
  "version": "0.3.0"
}
```

---

## 2. Auth & Profile

### `POST /api/auth/register`

Public.

- **Body**: `{ "name": "string", "email": "string", "password": "string", "roll_no": "string?" }`
- **Response `201`**: `{ "token": "<jwt>", "user": { "id": "string", "name": "string", "email": "string", "roll_no": "string|null" } }`

### `POST /api/auth/login`

Public.

- **Body**: `{ "email": "string", "password": "string" }`
- **Response `200`**: `{ "token": "<jwt>", "user": { "id": "string", "name": "string", "email": "string", "roll_no": "string|null" } }`

### `GET /api/auth/me`

Protected.

- **Response `200`**:

```json
{
  "user": { "id": "string", "name": "string", "email": "string", "roll_no": "string|null" },
  "profile": {
    "cgpa": 8.4,
    "branch": "CSE",
    "backlogs": 0,
    "internships": 1,
    "target_role_soc": "15-1252.00",
    "target_role_title": "Software Developers",
    "consent_camera_mic": true
  },
  "onboarding_done": true
}
```

(`profile` is `null` and `onboarding_done` is `false` until `PUT /api/profile` succeeds.)

### `PUT /api/profile`

Protected.

- **Body**:
  - `cgpa`: float (`0` to `10`)
  - `branch`: string (non-empty)
  - `backlogs`: int (`>= 0`)
  - `internships`: int (`>= 0`)
  - `target_role_soc`: string (non-empty)
  - `target_role_title`: string (non-empty)
  - `consent_camera_mic`: boolean (must be `true` to complete onboarding)
- **Response `200`**: `{ "profile": { ... }, "onboarding_done": true }`

### `GET /api/roles?q=`

Protected. Reads MongoDB collection `onet_roles` (falls back to a static list of 15 tech roles if empty or unavailable).

- **Response `200`**:

```json
[
  { "soc_code": "15-1252.00", "title": "Software Developers", "is_tech": true }
]
```

---

## 3. Module 1 — Resume ATS (Real Implementation)

Error codes: `UNSUPPORTED_TYPE`, `FILE_TOO_LARGE`, `ENCRYPTED_PDF`, `OCR_UNAVAILABLE`, `OCR_UNREADABLE`, `TOO_MANY_PAGES`, `PARSE_TIMEOUT`, `ROLE_NOT_FOUND`, `JD_TOO_SHORT`, `RATE_LIMITED`.

### `POST /api/resume/analyze`

Protected (10 analyses/min rate limit). Accepts either `multipart/form-data` (`file`: PDF/DOCX/PNG/JPG <= 5 MB, max 8 pages, plus `target_role_soc` or `jd_text`) OR JSON (`{ "resume_id": "string", "target_role_soc"?, "jd_text"? }`). JD wins if both are sent; falls back to profile's `target_role_soc`.

- **Response `200`**:

```json
{
  "analysis_id": "ana_...",
  "resume_id": "res_...",
  "target_mode": "role",
  "target_label": "Software Developers",
  "target_role_soc": "15-1252.00",
  "created_at": "2026-12-10T...",
  "ats_score": 76,
  "breakdown": {
    "skill_coverage": { "score": 72.5, "weight": 0.5, "explanation": "..." },
    "semantic_match": { "score": 81.0, "weight": 0.25, "explanation": "..." },
    "section_completeness": { "score": 100.0, "weight": 0.15, "explanation": "..." },
    "format_quality": { "score": 70.0, "weight": 0.1, "explanation": "..." }
  },
  "matched_keywords": ["Python", "React", "Git"],
  "missing_keywords": [{ "name": "Docker", "importance": 3.5, "type": "technology" }],
  "extra_skills": ["Flask", "MongoDB"],
  "soft_skills_mentioned": ["Critical Thinking"],
  "extracted_skills": ["Python", "React", "Flask", "MongoDB", "Git"],
  "sections_found": ["education", "skills", "projects", "experience"],
  "sections_missing": [],
  "stats": { "pages": 1, "words": 320, "bullets": 8, "action_verb_pct": 62.5, "quantified_pct": 37.5, "ocr_used": false, "ocr_pages": 0, "ocr_confidence": null },
  "tips": [{ "priority": "high", "title": "...", "detail": "...", "example": "..." }],
  "detected_links": { "linkedin": "...", "github": "..." },
  "extracted_text_preview": "..."
}
```

### `GET /api/resume/list`

Protected. Returns `{ "resumes": [{ "resume_id", "filename", "kind", "size", "created_at", "latest_score", "latest_analysis_id", "latest_target" }] }`.

### `GET /api/resume/:id/file`

Protected (owner-only). Downloads original file from GridFS `resume_files`.

### `DELETE /api/resume/:id`

Protected (owner-only). Deletes GridFS file, `resumes` record, all `resume_analyses` for that resume, and clears `users.latest_scores.ats` if it came from this resume.

### `GET /api/resume/analysis/:analysis_id`

Protected (owner-only). Returns the stored analysis object.

### `GET /api/resume/history`

Protected. Returns `{ "history": [{ "analysis_id", "resume_id", "target_label", "ats_score", "created_at" }] }` (latest 20).

### `POST /api/resume/:id/apply-skills`

Protected (owner-only). Body: `{ "skills": ["Python", "Docker"] }`. Adds confirmed skills to `portfolios.skills` tagged `"from_resume": true` without duplicates.

---

## 4. Module 4 — Job Recommender (Real Implementation)

### `POST /api/jobs/recommend`

Protected. Rate-limited to `30` requests/min/user. Returns `400 NO_PROFILE_DATA` if the user has neither a resume nor skills.

- **Body**: `{ "resume_id": "string?", "track": "string?", "k": 10, "skills": ["string"]?, "filters": { "experience": "string?", "work_type": "string?", "remote": false, "location_query": "string?" } }` (`k` default `10`, range `1..30`)
- **Response `200`**:

```json
{
  "jobs": [
    {
      "job_id": "3884428791",
      "title": "Frontend Developer",
      "company": "FinStack Systems",
      "location": "Austin, TX",
      "work_type": "Full-time",
      "experience_level": "Entry level",
      "posted": null,
      "snippet": "...",
      "url": "https://...",
      "match_pct": 82,
      "breakdown": { "semantic": 86.4, "skill_overlap": 75.0 },
      "matched_skills": ["React", "JavaScript"],
      "missing_skills": ["TypeScript", "Docker"],
      "key_skills": ["React", "JavaScript", "TypeScript", "Docker"],
      "fresher_friendly": true
    }
  ],
  "query_summary": { "track_or_role": "Full Stack Developer", "skills_used": ["React"], "resume_used": "resume.pdf", "resume_id": "res_..." },
  "dataset_note": "Sample dataset: LinkedIn postings 2023-24, mostly US",
  "total_candidates": 42
}
```

### `GET /api/jobs/facets`

Protected. Returns `{ "experience_levels": [], "work_types": [], "has_posted_date": false, "has_remote_flag": true, "dataset_note": "..." }`.

### `GET /api/jobs/:job_id`

Protected. Returns full stored metadata for one job posting plus `extracted_skills[]` and `is_saved`.

### `GET /api/jobs/saved`, `POST /api/jobs/saved`, `DELETE /api/jobs/saved/:job_id`

Protected (per-user `saved_jobs` collection). `POST` body `{ "job_id": "string" }`.

---

## 5. Module 3 — Skill Gap & Roadmap (Real Implementation)

### `POST /api/skillgap/analyze`

Protected. Rate-limited to `20` requests/min/user.

- **Body**: `{ "resume_id": "string?", "target": "track:full-stack | 15-1252.00 | job:<id>", "weeks": 4, "hours_per_week": 10, "self_ratings": { "React": 1 }? }` (`weeks` `2..8`, `hours_per_week` `3..30`, ratings `0..3`)
- **Response `200`**:

```json
{
  "analysis_id": "sg_...",
  "roadmap_id": "rm_...",
  "target": "track:full-stack",
  "target_label": "Full Stack Developer",
  "covered_skills": [{ "name": "javascript", "display_name": "JavaScript", "evidence": "Resume (Skills)", "self_rating": 2 }],
  "missing_skills": [{ "name": "react", "display_name": "React", "category": "framework", "weight": 0.52, "demand_pct": 52, "est_hours": 22, "prerequisites": ["JavaScript"], "self_rating": 0, "credit": 0.0, "priority": 0.52 }],
  "gap_ratio": 0.78,
  "coverage_pct": 22,
  "roadmap": { "roadmap_id": "rm_...", "weeks_count": 4, "hours_per_week": 10, "weeks": [], "leftover_note": "...", "progress_pct": 0, "done_count": 0, "total_tasks": 8 },
  "left_over": [],
  "mode": "template"
}
```

### `GET /api/skillgap/latest`

Protected. Returns the user's latest saved Skill Gap analysis & roadmap, or `{ "analysis": null }`.

### `PATCH /api/skillgap/roadmap/:id/tasks/:task_id`

Protected (owner-only). Body `{ "done": true }`. Updates task completion and `users.latest_scores.roadmap_progress`.

### `POST /api/skillgap/skills/learned`

Protected. Body `{ "skill": "React" }`. Adds skill to `portfolios.skills` tagged `"self-reported"` (no duplicates) and recomputes `gap_ratio`.

### `POST /api/skillgap/roadmap/:id/regenerate`

Protected (owner-only). Body `{ "weeks": 6?, "hours_per_week": 12? }`. Rebuilds roadmap for the stored analysis.

---

## 6. Module 2 — Mock Interview (Real Implementation)

Questions are generated live at runtime by the LLM (Gemini primary, Groq fallback, or emergency hand-written bank). Video frames are processed in memory and never saved; audio is deleted immediately after Whisper transcription.

### `POST /api/interview/warmup`
Protected. Starts background warm-up of Whisper (`base`) and Vosk and returns `{ "status": "idle|loading|ready|error", "whisper": "...", "vosk": "ready|missing|...", "error": null }`.

### `POST /api/interview/start`
Protected. Refuses with `403 CONSENT_REQUIRED` if `consent_camera_mic` is false for `video_audio`/`audio_only`, or `409 ACTIVE_SESSION_EXISTS` if an active session exists (< 60 min inactivity).
- **Body**: `{ "target_role_soc": "string?", "track": "string?", "type": "technical|hr|mixed", "num_questions": 5, "difficulty_start": 1, "mode": "video_audio|audio_only|text_only", "focus_area": "string?" }`
- **Response `200`**: `{ "session_id": "int_...", "question": { "id": "q_...", "text": "...", "category": "technical", "difficulty": 1, "skill_tag": "React", "reason": "..." }, "total": 5, "consent_ok": true, "mode": "video_audio", "question_source": "llm|emergency", "question_source_reason": "string|null" }`

### `POST /api/interview/transcribe`
Protected (owner-only). Multipart `{ session_id, question_id, audio, vosk_fallback? }` (16 kHz mono WAV required for `.wav`; webm/ogg/mp4/wav up to 10 MB / 120s). Uses role/question vocabulary biasing (`initial_prompt` / `hotwords`), VAD + hallucination filtering, and 45s Whisper timeout. Returns `{ "transcript": "...", "duration_s": 14.2, "stt_confidence": 0.91, "stt_engine": "whisper|groq_whisper|vosk", "stt_engine_label": "Whisper base.en|...", "low_confidence_transcript": false, "notice"?: "..." }` or `422 NO_SPEECH` / `400 INVALID_SAMPLE_RATE`.

### `POST /api/interview/dev/stt-lab` & `GET /api/health/stt-bench` *(dev-only, `ENABLE_DEV_TOOLS=1`)*
Returns `404` unless `ENABLE_DEV_TOOLS=1`. `/api/interview/dev/stt-lab` runs selected engines (`whisper:base.en`, `whisper:tiny.en`, `whisper:base`, `vosk`) side-by-side with latency and `jiwer` WER, deleting audio immediately.

### Socket.IO Namespace `/interview`
- Auth: JWT passed in `auth: { token }`. Unauthenticated connections are rejected.
- Client emits `frame`: `{ "session_id": "string", "ts": 1.0, "jpeg": <binary|base64> }` (~1 fps; dropped immediately if server is busy).
- Server emits `emotion`: `{ "ts": 1.0, "label": "neutral", "probs": { "angry": 0.01, ... }, "face": true }`.
- Client emits `audio_start`: `{ "session_id": "string", "question_id": "string", "sample_rate": 16000 }`, `audio_chunk`: `{ "pcm": <Int16 binary> }`, `audio_end`: `{}`.
- Server emits `caption`: `{ "text": "...", "is_final": false|true, "ts": 1700000000.0 }`.

### `POST /api/interview/answer`
Protected.
- **Body**: `{ "session_id": "string", "question_id": "string", "transcript": "string", "skipped"?: false }`
- **Response `200`**: `{ "rubric": { "correctness": 8, "completeness": 7, "relevance": 9, "clarity": 8 }, "covered_points": [], "missing_points": [], "feedback": "...", "scoring_mode": "llm|fallback|rule|skipped", "next_question": { ..., "follow_up_of"?: "q_..." } | null }`

### `POST /api/interview/finish`
Protected.
- **Body**: `{ "session_id": "string" }`
- **Response `200`**: `{ "report_id": "rep_...", "session_id": "int_...", "answer_quality": 80.0, "estimated": false, "dimension_means": { ... }, "composure": 84.2, "emotion_summary": { ... }, "expression_summary_text": { "overall_shares": [], "per_question": [], "composure_score": 84.2, "advisory_note": "..." }, "emotion_timeline": [], "per_question": [] }`

### `GET /api/interview/sessions`, `GET /api/interview/report/:id`, `DELETE /api/interview/session/:id`
Protected (owner-only). Lists up to 20 latest sessions, fetches full report, or deletes session + report.

---

## 7. Module 5 — Candidate Readiness Score (CRS)

### `GET /api/crs`
Protected. Returns provisional readiness score (equal weights 0.2 across `ats_score`, `answer_quality`, `composure`, `skill_readiness`, `academics` when `>= 2` core features are available; `crs: null` otherwise), or trained multimodal Logistic Regression prediction when `resources/models/crs_multimodal.joblib` exists and all required schema features are available.

- **Response `200`**:
```json
{
  "crs": 74,
  "band": "Getting ready",
  "label": "Getting ready",
  "mode": "provisional",
  "confidence": "high",
  "features": {
    "ats_score": { "value": 0.78, "raw_value": 78.0, "available": true, "source": "Module 1 (Resume ATS)", "updated_at": "2026-12-11T05:00:00+00:00", "stale": false },
    "answer_quality": { "value": 0.76, "raw_value": 76.0, "available": true, "source": "Module 2 (Mock Interview)", "updated_at": "2026-12-11T05:10:00+00:00", "stale": false },
    "composure": { "value": 0.82, "raw_value": 82.0, "available": true, "source": "Module 2 (Emotion CNN)", "updated_at": "2026-12-11T05:10:00+00:00", "stale": false },
    "skill_readiness": { "value": 0.75, "raw_value": 75.0, "available": true, "source": "Module 3 (Skill Gap)", "updated_at": "2026-12-11T05:15:00+00:00", "stale": false },
    "academics": { "value": 0.87, "raw_value": { "cgpa": 8.2, "backlogs": 0, "internships": 1 }, "available": true, "source": "Profile (CGPA, backlogs, internships)", "updated_at": "2026-12-11T04:00:00+00:00", "stale": false },
    "coding_solved": { "value": null, "raw_value": null, "available": false, "source": "Profile (Coding Integrations)", "updated_at": null, "stale": false }
  },
  "contributions": [
    { "feature": "academics", "label": "Academics & Experience", "value": 87.0, "weight_pct": 20.0, "points": 17.4, "delta_pct": 17.4 }
  ],
  "next_actions": [
    { "feature": "skill_readiness", "type": "improve", "potential_gain": 1.0, "action": { "label": "Close Skill Gap", "route": "/app/skillgap" } }
  ],
  "missing_inputs": [],
  "explanation_text": "Your readiness is 74. Your Academics & Experience is your strongest area; your Skill Readiness is pulling the readiness score down most.",
  "history": [
    { "date": "2026-12-11", "created_at": "2026-12-11T05:15:00+00:00", "crs": 74, "mode": "provisional", "confidence": "high" }
  ],
  "pilot_consent": false
}
```

### `POST /api/crs/recompute`
Protected (rate-limited: 20/min). Recomputes CRS, updates `users.latest_scores.crs`, stores at most one `crs_history` snapshot per hour, and if `pilot_consent` is enabled with `>= 4` core features, stores at most one anonymized row per day in `crs_training_rows`.

### `GET /api/crs/history?limit=20`
Protected. Returns `{ "history": [...] }`.

### `GET /api/crs/methodology`
Protected. Returns provisional formula details, trained pipeline description, baseline benchmark rows read from `docs/results/crs_baseline_results.csv`, and documented limitations.

### `PUT /api/crs/pilot-consent`
Protected. Body: `{ "contribute": true|false }`. Updates `profiles.pilot_consent`.

### `DELETE /api/crs/pilot-data`
Protected. Deletes all rows in `crs_training_rows` matching the user's pseudonymous HMAC ID. Returns `{ "deleted": <count> }`.

---

## 8. Mentor Agent

### `POST /api/mentor/next`
Protected (rate-limited: 30/min). Hybrid deterministic policy + guard-railed LLM wording (`mode: "llm"|"rule"`), cached 10 minutes per `latest_scores` hash.

- **Body**: `{ "force"?: false }`
- **Response `200`**:
```json
{
  "action_id": "act_a1b2c3d4e5f6",
  "weakest_dimension": "ats_score",
  "reason": "Resume ATS has high impact with low effort (potential +6.4 pts).",
  "reason_codes": ["LOW_ATS"],
  "action": {
    "type": "fix_resume",
    "payload": { "ats_score": 45, "missing_skills": ["docker"], "top_tips": ["Add metrics"] },
    "route": "/app/resume",
    "label": "Improve Resume ATS"
  },
  "message": "A quick resume tune-up is your fastest readiness win right now. Focus on docker.",
  "tip": "Quantify project outcomes with numbers where possible.",
  "expected_gain": 6.4,
  "mode": "rule",
  "last_outcome": null,
  "context_chips": ["ATS 45", "CRS 64/100"],
  "settings": { "use_llm": true, "snooze_hours": 24 }
}
```

### `POST /api/mentor/feedback`
Protected. Body: `{ "action_id", "status": "dismissed"|"snoozed"|"done", "snooze_hours"?: 1..168 }`.

### `GET /api/mentor/log?limit=20`
Protected. Returns `{ "items": [...] }` of past mentor suggestions with status and measured `outcome` (`crs_delta`, `feature_delta`).

### `GET /api/mentor/weekly-plan`
Protected. Returns `{ "items": [...] }` (up to 3 ordered actions from the deterministic policy; no LLM).

### `PUT /api/mentor/settings`
Protected. Body: `{ "use_llm"?: bool, "snooze_hours"?: 1..168 }`. Returns updated `mentor_settings`.

---

## 9. Living Portfolio & Coding Integrations

- `GET /api/profile/full` -> `{ user, profile, portfolio, coding_stats, completeness: { score, suggestions[] } }`
- `PUT /api/profile/sections/:section` (`section` in `header | about | education | projects | experience | certificates | skills | achievements | aptitude | coding_manual`) -> updated full portfolio (syncs `cgpa`, `backlogs`, `internships` back to `profiles` for CRS single source of truth)
- `POST /api/profile/upload` (`multipart/form-data`: `file`, `kind`: `avatar | cover | certificate | project`, max 5 MB) -> `{ url }`
- `GET /api/profile/coding` -> `{ github?, codeforces?, leetcode? }`
- `POST /api/profile/coding/connect` `{ platform, username }` -> synced platform record
- `POST /api/profile/coding/sync` `{ platform }` -> synced platform record (6h cache, 5m manual refresh cooldown; returns `stale: true` with saved data if upstream fails)
- `PUT /api/profile/visibility` `{ username, is_public, public_sections }` -> updated portfolio
- 
- 
- `GET /api/public/:username` (public, no auth) -> public-only filtered portfolio (`404` if private or missing)
- `POST /api/dev/seed-profile` (`FLASK_ENV=development` only) -> seeds sample student portfolio (`is_sample: true`)
