#!/usr/bin/env python3
"""
Read a finished ADMET-AI run: the property table, and optionally the saved files.

Examples:
  fetch_results.py <workflow_id>                              # whole table as JSON
  fetch_results.py <workflow_id> --table                      # readable columns on stdout
  fetch_results.py <workflow_id> --properties logP,QED,hERG   # only these endpoints
  fetch_results.py <workflow_id> --download ./out             # save result.json, input.json, admet.csv

Classification endpoints are probabilities from 0 to 1. Regression endpoints are in
their own units. Each `<endpoint>_drugbank_approved_percentile` says where the molecule
sits among approved drugs; read the direction per endpoint.
"""

from __future__ import annotations

import argparse
import csv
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

PERCENTILE_SUFFIX = "_drugbank_approved_percentile"


def rows_of(workflow: dict) -> list[dict]:
    rows = task_result(workflow).get("rows")
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def label(row: dict, index: int) -> str:
    return str(row.get("name") or "").strip() or f"Molecule {index + 1}"


def select_properties(rows: list[dict], wanted: list[str]) -> list[str]:
    """Property columns to show, in the order ADMET-AI wrote them."""
    keys = [key for key in rows[0] if key not in ("smiles", "name") and not key.endswith(PERCENTILE_SUFFIX)]
    if not wanted:
        return keys
    lowered = {key.lower(): key for key in keys}
    chosen = []
    for item in wanted:
        key = lowered.get(item.strip().lower())
        if key is None:
            sys.exit(f"Error: no property named '{item}'. Run without --properties to see them all.")
        chosen.append(key)
    return chosen


def print_table(rows: list[dict], properties: list[str]) -> None:
    names = [label(row, index) for index, row in enumerate(rows)]
    width = max([len("property")] + [len(key) for key in properties]) + 2
    column = max(14, max(len(name) for name in names) + 2)
    print()
    print("property".ljust(width) + "".join(name.rjust(column) for name in names))
    for key in properties:
        cells = []
        for row in rows:
            value = row.get(key)
            percentile = row.get(f"{key}{PERCENTILE_SUFFIX}")
            text = f"{value:.3f}" if isinstance(value, float) else str(value if value is not None else "-")
            if isinstance(percentile, int | float):
                text = f"{text} ({percentile:.0f}pct)"
            cells.append(text.rjust(column))
        print(key.ljust(width) + "".join(cells))
    print()
    for index, row in enumerate(rows):
        print(f"{label(row, index)}: {row.get('smiles') or ''}")


def write_csv(rows: list[dict], path: str) -> None:
    keys: list[str] = []
    for row in rows:
        for key in row:
            if key not in keys:
                keys.append(key)
    with open(path, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Read an ADMET-AI result.")
    parser.add_argument("workflow_id", help="Workflow ID (UUID).")
    parser.add_argument("--table", action="store_true", help="Print a readable table instead of JSON.")
    parser.add_argument("--properties", help="Comma-separated property names to show.")
    parser.add_argument("--download", help="Directory to save result.json, input.json and admet.csv.")
    parser.add_argument("--base-url", default="https://api.fastfold.ai", help="API base URL.")
    args = parser.parse_args()

    api_key = resolve_fastfold_api_key()
    if not api_key:
        sys.exit(MISSING_KEY_MESSAGE)
    base_url = validate_base_url(args.base_url)
    workflow_id = validate_workflow_id(args.workflow_id)

    workflow = get_workflow(base_url, api_key, workflow_id)
    status = str(workflow.get("status") or "").upper()
    rows = rows_of(workflow)
    if not rows:
        print(f"[admet] {workflow_id} status: {status}, no table yet", file=sys.stderr)
        sys.exit(1 if status in ("FAILED", "STOPPED") else 3)

    wanted = [item for item in (args.properties or "").split(",") if item.strip()]
    properties = select_properties(rows, wanted)

    local_paths: list[str] = []
    if args.download:
        os.makedirs(args.download, exist_ok=True)
        for artifact in task_artifacts(workflow):
            url = str(artifact.get("url") or "")
            path = str(artifact.get("path") or "")
            if not url or not path:
                continue
            destination = os.path.join(args.download, os.path.basename(path))
            download_artifact(url, destination)
            local_paths.append(destination)
        csv_path = os.path.join(args.download, "admet.csv")
        write_csv(rows, csv_path)
        local_paths.append(csv_path)

    if args.table:
        print_table(rows, properties)
        print(f"\nResults: {RESULTS_URL_TEMPLATE.format(workflow_id=workflow_id)}")
        if local_paths:
            print("DOWNLOADED_LOCAL_PATHS:")
            for path in local_paths:
                print(path)
        return

    print(
        json.dumps(
            {
                "workflow_id": workflow_id,
                "status": status,
                "results_url": RESULTS_URL_TEMPLATE.format(workflow_id=workflow_id),
                "molecules": [
                    {"name": label(row, index), "smiles": row.get("smiles")}
                    | {key: row.get(key) for key in properties}
                    | {
                        f"{key}{PERCENTILE_SUFFIX}": row.get(f"{key}{PERCENTILE_SUFFIX}")
                        for key in properties
                        if f"{key}{PERCENTILE_SUFFIX}" in row
                    }
                    for index, row in enumerate(rows)
                ],
                "local_paths": local_paths,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
