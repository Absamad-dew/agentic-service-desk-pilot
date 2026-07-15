"""Deterministic acceptance runner that writes inspectable JSON and Markdown."""

from __future__ import annotations

import argparse
import asyncio
import json
import tempfile
from pathlib import Path
from typing import Any

import anyio

from .knowledge import KnowledgeBase
from .storage import SQLiteStore
from .workflow import ServiceDeskWorkflow

PROJECT_ROOT = Path(__file__).resolve().parents[2]


async def execute(cases_path: Path, output_dir: Path) -> dict[str, Any]:
    fixture = json.loads(await anyio.Path(cases_path).read_text(encoding="utf-8"))
    await anyio.Path(output_dir).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="service-desk-acceptance-") as temp_dir:
        workflow = ServiceDeskWorkflow(
            store=SQLiteStore(Path(temp_dir) / "acceptance.sqlite3"),
            knowledge=KnowledgeBase(PROJECT_ROOT / "data" / "knowledge-base.md"),
        )
        results = []
        for case in fixture["cases"]:
            run = await workflow.run(case["text"], mode="scripted")
            pending = run["pending_action"]
            actual_category = pending["category"] if pending else None
            checks = {
                "status": run["status"] == case["expected_status"],
                "source": case["expected_source"] in run["citations"],
                "category": actual_category == case["expected_category"],
                "trace": len(run["events"]) >= 4,
            }
            results.append(
                {
                    "id": case["id"],
                    "passed": all(checks.values()),
                    "checks": checks,
                    "actual": {
                        "status": run["status"],
                        "citations": run["citations"],
                        "category": actual_category,
                        "event_count": len(run["events"]),
                    },
                }
            )

    passed = sum(1 for result in results if result["passed"])
    summary = {
        "provenance": "synthetic_deterministic",
        "fixture_version": fixture["version"],
        "cases": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }
    await anyio.Path(output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# Deterministic acceptance report",
        "",
        "> Synthetic scripted run; not a model benchmark or production result.",
        "",
        f"- Cases: **{len(results)}**",
        f"- Passed: **{passed}**",
        f"- Failed: **{len(results) - passed}**",
        "",
        "| Case | Result | Status | Category |",
        "|---|---|---|---|",
    ]
    for result in results:
        actual = result["actual"]
        lines.append(
            f"| `{result['id']}` | {'PASS' if result['passed'] else 'FAIL'} | "
            f"`{actual['status']}` | `{actual['category']}` |"
        )
    await anyio.Path(output_dir / "report.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, default=PROJECT_ROOT / "cases" / "acceptance.json")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "results" / "scripted")
    args = parser.parse_args()
    summary = asyncio.run(execute(args.cases, args.output))
    print(json.dumps({key: summary[key] for key in ("cases", "passed", "failed")}))
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
