"""Evaluate Mentor Agent policy vs LLM choices across 12 synthetic student states."""

from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import llm_client
from modules.mentor import policy, service
from tests.test_mentor import SYNTHETIC_STATES


def main() -> None:
    load_dotenv(BACKEND_DIR / ".env")
    providers = llm_client.get_configured_providers()
    print(f"Configured LLM providers: {[p['name'] + ':' + p['model'] for p in providers]}")

    rows = []
    valid_count = 0
    agree_count = 0
    latencies_ms = []

    for name, obs, expected_type in SYNTHETIC_STATES:
        candidates = policy.decide_candidates(obs)
        policy_top = candidates[0]["type"]
        assert policy_top == expected_type, f"{name}: policy mismatch {policy_top} != {expected_type}"

        t0 = time.perf_counter()
        chosen, rationale, message, _tip, mode = service._try_llm_decision("eval-user", obs, candidates)
        dt_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        latencies_ms.append(dt_ms)

        llm_valid = mode == "llm"
        agreed = llm_valid and (chosen["type"] == policy_top)
        if llm_valid:
            valid_count += 1
        if agreed:
            agree_count += 1

        rows.append(
            {
                "state": name,
                "policy_top": policy_top,
                "chosen_type": chosen["type"],
                "mode": mode,
                "valid_llm": llm_valid,
                "agreed_with_policy_top": agreed,
                "latency_ms": dt_ms,
                "rationale": rationale,
            }
        )
        print(f"  {name:24s} | policy={policy_top:18s} | chosen={chosen['type']:18s} | mode={mode:4s} | {dt_ms} ms")

    out_path = REPO_ROOT / "docs" / "results" / "mentor_eval.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    total = len(rows)
    invalid_share = round((total - valid_count) / total * 100.0, 1)
    agree_rate = round((agree_count / valid_count * 100.0), 1) if valid_count else 0.0
    mean_lat = round(sum(latencies_ms) / total, 1)
    sorted_lat = sorted(latencies_ms)
    p95_lat = sorted_lat[min(total - 1, int(0.95 * total))]
    print(f"\nSummary ({total} states): valid_llm={valid_count}/{total}, invalid_fallback={invalid_share}%, agreement_when_valid={agree_rate}%, mean_latency={mean_lat}ms, p95_latency={p95_lat}ms")
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
