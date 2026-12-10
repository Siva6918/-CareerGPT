# CareerGPT — Step 4.3 Report (Module 3: Skill Gap & Roadmap)

## 1. What Was Built
- **Curated Learning Resource Catalog (`backend/modules/skillgap/catalog/learning_resources.json`, `catalog_loader.py`)**:
  - `80` skills (covering all `39` skills across `track_requirements.json` plus `41` core CSE/software skills), each with `category`, `est_hours`, `prerequisites[]`, `2` mini-project ideas, and free canonical resources (`MDN`, `freeCodeCamp`, `roadmap.sh`, `W3Schools`, `CS50`, official docs).
  - Uncatalogued skills safely fall back to a plain search URL (`10h` estimate); no URLs are ever invented by an LLM.
- **Deterministic Gap & Roadmap Engine (`backend/modules/skillgap/service.py`, `routes.py`)**:
  - Supports target modes: Career Track (`track:*`), O*NET SOC role (`15-*`), or Job ID (`job:*` from Jobs "Close the gap").
  - Combines resume-extracted skills, confirmed portfolio skills, and self-ratings (`0` none, `1` basic = `0.4` credit, `2/3` = `1.0` credit). Computes weighted `gap_ratio` (`1 - coverage`) and `missing_skills[]` sorted by `weight * (1 - credit)`.
  - Topological prerequisite ordering + deterministic weekly scheduler (respects `hours_per_week`, reserves ~15% for a mini-project, adds final-week polish/publish task, reports `left_over` capacity note).
  - Clearly marked optional LLM hook (`llm_client.generate_json`) remains in `"template"` mode while `llm_client.py` is stubbed.
  - Endpoints: `POST /api/skillgap/analyze` (20/min rate limit, updates `users.latest_scores.skillgap` and `roadmap_progress`), `GET /api/skillgap/latest`, `PATCH /api/skillgap/roadmap/:id/tasks/:task_id`, `POST /api/skillgap/skills/learned`, `POST /api/skillgap/roadmap/:id/regenerate`.
- **Frontend (`/app/skillgap` & Dashboard Card)**:
  - Header with target track/job selector, weeks (`2–8`), hours/week slider (`3–30`), and `Update plan`.
  - Glowing coverage ring, git-diff style `+ Covered` / `- Missing` view grouped by category with live debounced 4-step self-rating buttons (`None`, `Basic`, `Comfortable`, `Strong`) and `Learned` button.
  - Weekly roadmap cards with persisted task checkboxes, external resource pills, progress bar, `Regenerate`, `Print / PDF`, and query-string prefill from Jobs `Close the gap`.
  - Dashboard `Skill Gap` card displays `coverage_pct` and `roadmap_progress.pct`.

---

## 2. Link Check, Gap Validation & Sample Plans
- **Link Check (`backend/scripts/check_links.py`, `docs/results/link_check.csv`)**:
  - Initial run: `110/112` passed (`98.2%`; `MySQL` and `Tableau` returned `403`).
  - Replaced both with canonical `W3Schools MySQL` and `Tableau Help` URLs; re-run: **`112/112 passed (100.0%)`**.
- **Gap Validation (`backend/scripts/validate_gap.py`, `docs/results/skillgap_validation.csv`)** on Kaggle resumes vs `track:full-stack`:
  - **v1 (20-skill track, all IT vs unrelated)**:
    - `IT (n=100) gap_ratio`: **`mean=0.9311, median=0.9441, std=0.1093`**
    - `Unrelated (n=100) gap_ratio`: **`mean=0.9918, median=1.0000, std=0.0243`**
  - **v2 (CORE top-10, developer-like IT subset `62/120` vs unrelated `n=100`)**:
    - `Developer-like IT (n=62) CORE gap_ratio`: **`mean=0.8205, median=0.9112`**
    - `Unrelated (n=100) CORE gap_ratio`: **`mean=0.9933, median=1.0000`**
    - **ROC-AUC** (`1 - gap_ratio` separating developer-like vs unrelated): **`0.9495`**
- **Sample 4-Week Plans (`test_sanity_print_4week_plans`) & MERN Fixture**:
  - **Plan A (HTML/CSS/JS -> Full Stack Developer, 4w × 10h, auto ecosystem `js/ts`)**: `gap_ratio=0.6365` (`36%` covered); Weeks 1–3 `React`, Weeks 3–4 `REST API` + final `Polish & publish`; note: `Your core gap is about 92 hours; this plan covers 34% of it.`
  - **Plan B (Python basics -> Data Analyst, 4w × 10h)**: `gap_ratio=0.9172` (`8%` covered); Weeks 1–2 `SQL`, Weeks 3–4 `Python` + final `Polish & publish`; note: `Your core gap is about 130 hours; this plan covers 24% of it.`
  - **MERN Good vs Weak Resume (`track:full-stack`)**: **`good=0.1028, weak=1.0000`**.

---

## 3. Pytest & Build Results
- **Backend `pytest`** (`tests/test_smoke.py`, `tests/test_resume.py`, `tests/test_jobs.py`, `tests/test_skillgap.py`):
  - Summary: `================= 16 passed, 1 skipped, 11 warnings in 47.20s =================` (`test_ocr_scanned_pdf_and_blank_image` skipped because Tesseract OCR is not installed on host).
- **Frontend build**: `npm run build` passed (`vite build`, `dist/assets/index-Dxg57GNE.js 829.76 kB`).

---

## 4. Not Done
- Optional LLM week-focus / project-idea phrasing (`mode: "llm"`) is hooked to `llm_client.generate_json` and will activate once `llm_client.py` is implemented in Step 4.4; currently runs deterministically in `"template"` mode.
