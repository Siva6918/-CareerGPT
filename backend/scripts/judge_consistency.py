"""Score 10 fixed question/answer pairs 3 times each with the real LLM and report per-dimension std dev."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_ROOT / ".env")
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from modules.interview.judge import score_answer

SAMPLES = [
    ("How does a hash table handle collisions?", ["Hash function maps keys to buckets", "Chaining or open addressing resolves collisions", "O(n) worst case"], "A hash table hashes keys to buckets. Collisions happen when two keys map to the same index, solved by chaining with linked lists or open addressing like linear probing. Worst case is O(n)."),
    ("Explain the difference between TCP and UDP.", ["Connection-oriented vs connectionless", "Reliability and ordering", "Use cases"], "TCP creates a connection with a three-way handshake and guarantees ordered delivery. UDP just sends packets without handshake or retries, so it is faster for video streaming or gaming."),
    ("What are ACID properties in DBMS?", ["Atomicity", "Consistency", "Isolation", "Durability"], "ACID stands for Atomicity, Consistency, Isolation, and Durability. Atomicity means all or nothing, and durability means committed changes survive crashes."),
    ("What happens in React when state changes?", ["Re-render", "Reconciliation", "Stable keys"], "When setState runs, React re-renders the component and compares virtual DOM trees using keys to update only changed DOM nodes."),
    ("Difference between process and thread?", ["Isolated address space vs shared heap", "Separate stack"], "Processes have separate memory spaces while threads inside one process share heap memory and code, each having its own stack."),
    ("What is CORS?", ["Same-origin policy", "Access-Control-Allow-Origin", "Preflight OPTIONS"], "CORS allows a backend server to tell the browser which frontend origins are permitted to read responses via Access-Control-Allow-Origin headers."),
    ("Explain binary search preconditions.", ["Sorted input", "O(log n)"], "Binary search requires a sorted array and halves the range every step, running in O(log n) time."),
    ("What is a deadlock?", ["Mutual exclusion", "Hold and wait", "No preemption", "Circular wait"], "A deadlock occurs when threads wait forever for resources held by each other under mutual exclusion, hold and wait, no preemption, and circular wait."),
    ("Describe a bug you debugged.", ["Context", "Action", "Result"], "In our Flask app, numpy 2.x broke scipy imports. I pinned numpy 1.26.4 and verified all pytest tests passed."),
    ("Why should we hire you?", ["Fundamentals", "Projects", "Learning mindset"], "I built a full-stack ML career platform with React, Flask, and MongoDB, and I learn new codebases quickly."),
]


def main() -> None:
    dims = ("correctness", "completeness", "relevance", "clarity")
    stds = {d: [] for d in dims}
    for idx, (q, pts, ans) in enumerate(SAMPLES, start=1):
        runs = [score_answer(q, pts, ans, user_id="consistency_check") for _ in range(3)]
        if any(r["scoring_mode"] != "llm" for r in runs):
            print(f"[{idx}] Non-LLM mode ({runs[0]['scoring_mode']}); check GEMINI_API_KEY/GROQ_API_KEY.")
            continue
        for d in dims:
            vals = [r["rubric"][d] for r in runs]
            stds[d].append(float(np.std(vals)))
    for d in dims:
        mean_std = float(np.mean(stds[d])) if stds[d] else float("nan")
        print(f"Dimension {d}: mean std dev over 3 runs = {mean_std:.3f}")


if __name__ == "__main__":
    main()
