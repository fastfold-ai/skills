#!/usr/bin/env python3
"""
Submit an ADMET-AI run (admet_v1) and optionally wait for the table.

Examples:
  run_admet.py --smiles 'CC(=O)Oc1ccccc1C(=O)O' --name Aspirin --wait
  run_admet.py --smiles 'CC(=O)Oc1ccccc1C(=O)O' --name Aspirin \\
               --smiles 'CC(=O)Nc1ccc(O)cc1' --name Paracetamol --wait
  run_admet.py --smiles-file molecules.txt --wait

--smiles-file takes one molecule per line, as "SMILES" or "SMILES<tab or comma>name".
Lines starting with # are ignored.

stdout: one JSON object (workflow_id, status, results_url, and with --wait a summary).
stderr: progress.
Exit codes: 0 ok, 1 run FAILED/STOPPED or bad input, 2 timeout.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from _api import (
    MISSING_KEY_MESSAGE,
    RESULTS_URL_TEMPLATE,
    WORKFLOW_NAME,
    http_json,
    task_artifacts,
    task_result,
    wait_for_result,
)
from load_env import resolve_fastfold_api_key
from security_utils import validate_base_url

# Shown in the --wait summary; everything else is in the full table.
SUMMARY_KEYS = ("molecular_weight", "logP", "QED", "Lipinski", "hERG", "BBB_Martins")


def read_smiles_file(path: str) -> tuple[list[str], list[str]]:
    try:
        text = Path(path).read_text()
    except OSError as error:
        sys.exit(f"Error: could not read --smiles-file: {error}")
    smiles: list[str] = []
    names: list[str] = []
    for line in text.splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        parts = entry.replace("\t", ",").split(",", 1)
        smiles.append(parts[0].strip())
        names.append(parts[1].strip() if len(parts) > 1 else "")
    return smiles, names


def summarize(workflow: dict) -> dict:
    rows = task_result(workflow).get("rows")
    rows = [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
    return {
        "molecules": len(rows),
        "properties": len(rows[0]) if rows else 0,
        "preview": [
            {"name": row.get("name") or "", "smiles": row.get("smiles") or ""}
            | {key: row.get(key) for key in SUMMARY_KEYS if key in row}
            for row in rows
        ],
        "artifacts": [str(item.get("path") or "") for item in task_artifacts(workflow)],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score molecules on 41 TDC ADMET endpoints.")
    parser.add_argument("--smiles", action="append", default=[], help="A molecule; repeat for several.")
    parser.add_argument("--name", action="append", default=[], help="Label for the matching --smiles.")
    parser.add_argument("--smiles-file", help="File with one SMILES (optionally ,name) per line.")
    parser.add_argument("--run-name", help="Run name shown in the dashboard.")
    parser.add_argument("--wait", action="store_true", help="Wait for the run and print a summary.")
    parser.add_argument("--timeout", type=float, default=900.0, help="Seconds to wait with --wait.")
    parser.add_argument("--poll-interval", type=float, default=5.0, help="Seconds between status checks.")
    parser.add_argument("--base-url", default="https://api.fastfold.ai", help="API base URL.")
    args = parser.parse_args()

    smiles = [item.strip() for item in args.smiles if item.strip()]
    names = list(args.name)
    if args.smiles_file:
        file_smiles, file_names = read_smiles_file(args.smiles_file)
        smiles += file_smiles
        names += file_names
    if not smiles:
        sys.exit("Error: pass at least one --smiles or a --smiles-file.")
    if len(names) > len(smiles):
        sys.exit("Error: more --name values than --smiles values.")
    names += [""] * (len(smiles) - len(names))

    api_key = resolve_fastfold_api_key()
    if not api_key:
        sys.exit(MISSING_KEY_MESSAGE)
    base_url = validate_base_url(args.base_url)

    workflow_input = {"smiles": smiles, "names": names}
    first = names[0] or smiles[0][:24]
    extra = f" +{len(smiles) - 1}" if len(smiles) > 1 else ""
    name = args.run_name or f"ADMET {first}{extra}"

    created = http_json(
        base_url,
        "POST",
        "/v1/workflows",
        api_key=api_key,
        body={"name": name, "workflow_name": WORKFLOW_NAME, "workflow_input": workflow_input},
    )
    workflow_id = str(created.get("workflow_id") or "")
    if not workflow_id:
        sys.exit("Error: the API did not return a workflow_id.")
    print(f"[admet] submitted {workflow_id} ({len(smiles)} molecules)", file=sys.stderr)

    output: dict = {
        "workflow_id": workflow_id,
        "status": created.get("status"),
        "results_url": RESULTS_URL_TEMPLATE.format(workflow_id=workflow_id),
        "molecules": len(smiles),
    }
    exit_code = 0
    if args.wait:
        workflow = wait_for_result(
            base_url, api_key, workflow_id, timeout=args.timeout, poll_interval=args.poll_interval
        )
        output["status"] = workflow.get("status")
        if str(workflow.get("status") or "").upper() == "COMPLETED":
            output["summary"] = summarize(workflow)
        else:
            exit_code = 1
    print(json.dumps(output, indent=2))
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
