# CareerGPT — Module 1 ATS Scoring Specification

> **Disclaimer:** This score is a transparent **ATS-compatibility proxy** designed for student self-assessment. It is not a replica of any commercial Applicant Tracking System and does not predict hiring decisions.

## 1. Score Formula (`0–100`, integer)

Defined in `backend/modules/resume/config.py` (`ATS_WEIGHTS`):

$$\text{ATS} = \text{round}\big(0.50 \cdot S_{\text{skills}} + 0.25 \cdot S_{\text{sem}} + 0.15 \cdot S_{\text{sec}} + 0.10 \cdot S_{\text{fmt}}\big)$$

1. **`skill_coverage` (50%)**: Sum of O*NET importance weights (or JD term weights) of matched skills divided by total required skill weight, scaled `0–100`.
2. **`semantic_match` (25%)**: Cosine similarity between the mean-pooled MiniLM (`all-MiniLM-L6-v2`) embedding of resume chunks (~200 words, max 20 chunks) and the target role description or JD embedding, linearly rescaled using calibrated bounds (`SEMANTIC_SIM_LOW = 0.1695`, `SEMANTIC_SIM_HIGH = 0.3909`) and clipped to `[0, 100]`.
3. **`section_completeness` (15%)**: Presence of Education (`25`), Skills (`25`), Projects or Experience (`30`), and contact signals (`20`).
4. **`format_quality` (10%)**: Page count `1–2` (`30`), bullet usage (`20`), action-verb bullet ratio (`20`), quantified bullet ratio (`20`), and GitHub/LinkedIn links (`10`). **If OCR was required**, `format_quality` is multiplied by **`0.5`** because many real ATS tools cannot read scanned PDFs/images.

## 2. Calibration & Validation (`backend/scripts/validate_ats.py`)
Benchmarked on `300` Kaggle resumes (`150` `INFORMATION-TECHNOLOGY` vs `150` unrelated: `CHEF`, `AGRICULTURE`, `APPAREL`, `BANKING`, `FITNESS`) against O*NET `15-1252.00` (*Software Developers*), split 50/50 into calibration and held-out evaluation:
- **Calibrated bounds**: `SEMANTIC_SIM_LOW = 0.1695`, `SEMANTIC_SIM_HIGH = 0.3909`.
- **Held-out Mean ATS Score (v2, Tech-Only `skill_coverage`, 20-skill cap)**:
  - `15-1252.00` (*Software Developers*): IT **`21.73`** vs Unrelated **`9.41`** | ROC-AUC: `ats_score = 0.8887`, `skill_coverage = 0.5806`, `semantic_match = 0.8812`, `section_completeness = 0.5196`, `format_quality = 0.4352` (up from v1 `ats_score = 0.8736`, `skill_coverage = 0.4872`).
  - `15-1254.00` (*Web Developers*): IT **`21.62`** vs Unrelated **`8.35`** | ROC-AUC: `ats_score = 0.9089`, `skill_coverage = 0.6948`, `semantic_match = 0.8993`.
- **Limitation:** This validates that the proxy separates IT resumes from unrelated resumes; it does not prove that it predicts hiring outcomes.
