"""Manual live LLM smoke test (calls real Gemini/Groq key once for Q-gen and once for judge). Do NOT run in CI."""

from __future__ import annotations

import sys
import time
from pathlib import Path

from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_ROOT / ".env")
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from modules.interview.judge import score_answer
from modules.interview.questions import generate_interview_question


def main() -> None:
    t0 = time.perf_counter()
    q, q_src, q_meta = generate_interview_question(
        role_title="Full Stack Developer",
        student_skills=["React", "Node.js", "MongoDB"],
        missing_skills=["Docker", "CI/CD"],
        interview_type="technical",
        difficulty=1,
        asked_questions=[],
        user_id="live_smoke",
    )
    t_q = round((time.perf_counter() - t0) * 1000.0, 1)
    print(f"Question ({q_src}, {t_q} ms, meta={q_meta}): {q['text']}")
    print("Expected points:", q["expected_points"])

    t1 = time.perf_counter()
    judged = score_answer(
        question=q["text"],
        expected_points=q["expected_points"],
        transcript="In React and Node applications we use Docker containers so local development matches production, and CI pipelines run automated tests before deploying.",
        user_id="live_smoke",
    )
    t_j = round((time.perf_counter() - t1) * 1000.0, 1)
    print(f"Judge ({judged['scoring_mode']}, {t_j} ms): rubric={judged['rubric']} feedback={judged['feedback']}")


if __name__ == "__main__":
    main()
