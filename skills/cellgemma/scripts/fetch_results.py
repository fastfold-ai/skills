#!/usr/bin/env python3
"""
Read a finished CellGemma run: ranked genes, predicted expression changes,
and optionally download the saved files.

Examples:
  fetch_results.py <workflow_id>                    # top 20 up and down, as JSON
  fetch_results.py <workflow_id> --top 50 --table   # readable table on stdout
  fetch_results.py <workflow_id> --download ./out   # save result.json, input.json, predicted_expression.csv

Expression values are log1p-normalized. `change` is predicted minus control.
`direction` and `rank` are the model's own ranking, which is relative to the
dataset-wide mean response: a gene ranked "down" can still sit above its
control level, so report `change` when the user asks what went up or down.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from _api import (
    MISSING_KEY_MESSAGE,
    RESULTS_URL_TEMPLATE,
    download_artifact,
    get_workflow,
    task_artifacts,
    task_result,
)
from load_env import resolve_fastfold_api_key
from security_utils import validate_base_url, validate_workflow_id


def expression_rows(result: dict) -> list[dict]:
    expression = result.get("expression")
    rows = expression.get("genes") if isinstance(expression, dict) else None
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def top_changes(rows: list[dict], top: int) -> tuple[list[dict], list[dict]]:
    """Largest predicted increases and decreases versus the control cell."""
    scored = [row for row in rows if isinstance(row.get("change"), int | float)]
    increases = sorted((r for r in scored if r["change"] > 0), key=lambda r: r["change"], reverse=True)[:top]
    decreases = sorted((r for r in scored if r["change"] < 0), key=lambda r: r["change"])[:top]
    return increases, decreases


def print_table(title: str, rows: list[dict]) -> None:
    print(f"\n{title}")
    if not rows:
        print("  (none)")
        return
    print(f"  {'gene':<14}{'control':>9}{'predicted':>11}{'change':>9}  rank")
    for row in rows:
        rank = f"{row.get('direction') or ''} {row.get('rank') if row.get('rank') is not None else ''}".strip()
        print(
            f"  {str(row.get('gene') or ''):<14}"
            f"{float(row.get('control') or 0):>9.3f}"
            f"{float(row.get('predicted') or 0):>11.3f}"
            f"{float(row.get('change') or 0):>+9.3f}  {rank}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch CellGemma results.")
    parser.add_argument("workflow_id", help="Workflow ID (UUID).")
    parser.add_argument("--top", type=int, default=20, help="Genes per direction (default 20).")
    parser.add_argument("--table", action="store_true", help="Print readable tables instead of JSON.")
    parser.add_argument("--download", metavar="DIR", help="Save the run's files into this directory.")
    parser.add_argument("--base-url", default="https://api.fastfold.ai", help="API base URL.")
    args = parser.parse_args()

    api_key = resolve_fastfold_api_key()
    if not api_key:
        sys.exit(MISSING_KEY_MESSAGE)
    base_url = validate_base_url(args.base_url)
    workflow_id = validate_workflow_id(args.workflow_id)
    top = max(1, args.top)

    workflow = get_workflow(base_url, api_key, workflow_id)
    status = str(workflow.get("status") or "").upper()
    if status != "COMPLETED":
        sys.exit(f"Error: run is {status or 'UNKNOWN'}, not COMPLETED. Use wait_for_workflow.py first.")
    result = task_result(workflow)
    if not result:
        sys.exit("Error: the run is COMPLETED but its result is not saved yet. Try again in a few seconds.")

    up = result.get("up") if isinstance(result.get("up"), list) else []
    down = result.get("down") if isinstance(result.get("down"), list) else []
    rows = expression_rows(result)
    increases, decreases = top_changes(rows, top)
    artifacts = task_artifacts(workflow)

    downloaded: list[str] = []
    if args.download:
        os.makedirs(args.download, exist_ok=True)
        for artifact in artifacts:
            name = os.path.basename(str(artifact.get("path") or ""))
            url = str(artifact.get("url") or "")
            if not name or not url:
                continue
            destination = os.path.abspath(os.path.join(args.download, name))
            size = download_artifact(url, destination)
            print(f"[cellgemma] saved {destination} ({size} bytes)", file=sys.stderr)
            downloaded.append(destination)

    if args.table:
        print(f"CellGemma run {workflow_id}")
        print(f"Results: {RESULTS_URL_TEMPLATE.format(workflow_id=workflow_id)}")
        print(f"Model ranking: {len(up)} genes up, {len(down)} genes down")
        if rows:
            print_table(f"Largest predicted increases (top {len(increases)})", increases)
            print_table(f"Largest predicted decreases (top {len(decreases)})", decreases)
        else:
            print("\nNo expression values: the run used no ExpressionDecoder.")
            print(f"Top up:   {', '.join(map(str, up[:top])) or '(none)'}")
            print(f"Top down: {', '.join(map(str, down[:top])) or '(none)'}")
        if downloaded:
            print("\nDOWNLOADED_LOCAL_PATHS:")
            for path in downloaded:
                print(path)
        return

    print(
        json.dumps(
            {
                "workflow_id": workflow_id,
                "status": status,
                "results_url": RESULTS_URL_TEMPLATE.format(workflow_id=workflow_id),
                "genes_up": len(up),
                "genes_down": len(down),
                "ranked_up": up[:top],
                "ranked_down": down[:top],
                "has_expression": bool(rows),
                "largest_increases": increases,
                "largest_decreases": decreases,
                "artifacts": [
                    {"path": a.get("path"), "sizeBytes": a.get("sizeBytes"), "url": a.get("url")} for a in artifacts
                ],
                "local_paths": downloaded,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
