"""Check every URL in backend/modules/skillgap/catalog/learning_resources.json and write docs/results/link_check.csv."""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent


def _check_url(url: str) -> tuple[bool, int | str, str]:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            code = getattr(resp, "status", 200)
            return (200 <= int(code) < 400, int(code), resp.geturl())
    except urllib.error.HTTPError as exc:
        # Treat 403/429 Cloudflare/bot-challenge as reachable only if needed; report exact code honestly
        return (False, int(exc.code), str(exc.reason))
    except Exception as exc:
        return (False, "ERR", str(exc))


def main() -> None:
    cat_path = BACKEND_ROOT / "modules" / "skillgap" / "catalog" / "learning_resources.json"
    out_path = REPO_ROOT / "docs" / "results" / "link_check.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    catalog = json.loads(cat_path.read_text(encoding="utf-8"))
    seen_urls: dict[str, tuple[bool, int | str, str]] = {}
    rows = []

    for item in catalog:
        skill = item["skill"]
        for res in item.get("resources", []):
            url = res["url"]
            if url not in seen_urls:
                seen_urls[url] = _check_url(url)
            ok, status, note = seen_urls[url]
            rows.append({
                "skill": skill,
                "resource_id": res["id"],
                "title": res["title"],
                "provider": res["provider"],
                "url": url,
                "ok": ok,
                "status": status,
                "note": note,
            })

    df = pd.DataFrame(rows)
    df.to_csv(out_path, index=False)
    total = len(df)
    passed = int(df["ok"].sum()) if total else 0
    pct = round((passed / total) * 100, 1) if total else 0.0
    print(f"Link check complete: {passed}/{total} passed ({pct}%) -> {out_path}")
    failed = df[~df["ok"]]
    if not failed.empty:
        print("Failed URLs:")
        for _, r in failed.iterrows():
            print(f"  [{r['status']}] {r['skill']} ({r['resource_id']}): {r['url']} -> {r['note']}")


if __name__ == "__main__":
    main()
