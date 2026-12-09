#!/usr/bin/env python3
"""
Read a finished CodonFM-5B run: variant scores, the codon scan, sequence
likelihoods, and optionally the saved files.

Examples:
  fetch_results.py <workflow_id>                   # JSON summary
  fetch_results.py <workflow_id> --table           # readable tables on stdout
  fetch_results.py <workflow_id> --top 20 --table  # more synonymous swaps
  fetch_results.py <workflow_id> --download ./out  # result.json, site_scores.csv, embeddings.csv

A variant score is reference minus alternate: positive favours the original codon,
negative favours the replacement. In the scan, a negative synonymous score is a
codon the model prefers over the one in your sequence.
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


def better_synonymous(result: dict) -> list[dict]:
    """Positions where a synonymous codon outscores the one in the sequence."""
    scan = result.get("scan") if isinstance(result.get("scan"), dict) else {}
    rows: list[dict] = []
    for site in scan.get("sites") or []:
        if not isinstance(site, dict):
            continue
        options = [row for row in (site.get("synonymous") or []) if isinstance(row, dict)]
        negative = [row for row in options if isinstance(row.get("score"), int | float) and row["score"] < 0]
        if not negative:
            continue
        best = min(negative, key=lambda row: row["score"])
        rows.append(
            {
                "codon_position": site.get("codon_position"),
                "ref_codon": site.get("ref_codon"),
                "alt_codon": best.get("codon"),
                "aa": site.get("aa"),
                "score": best.get("score"),
            }
        )
    rows.sort(key=lambda row: row["score"])
    return rows


def site_count(result: dict) -> int:
    scan = result.get("scan") if isinstance(result.get("scan"), dict) else {}
    sites = scan.get("sites")
    return len(sites) if isinstance(sites, list) else 0


def print_tables(result: dict, swaps: list[dict], top: int) -> None:
    variants = [item for item in (result.get("variants") or []) if isinstance(item, dict)]
    if variants:
        print("\nVariants  (positive favours the original codon)")
        print(f"  {'codon':>6}  {'change':<12}{'effect':<22}{'score':>9}")
        for item in variants:
            position = item.get("codon_position")
            label = f"{item.get('ref_codon')} -> {item.get('alt_codon')}"
            print(
                f"  {('' if position is None else position + 1):>6}  {label:<12}"
                f"{str(item.get('kind') or ''):<22}{float(item.get('score') or 0):>9.3f}"
            )

    sites = site_count(result)
    if sites:
        print(f"\nCodon scan  ({len(swaps)} of {sites} codons have a synonymous codon the model likes better)")
        if swaps:
            print(f"  {'codon':>6}  {'swap':<12}{'amino acid':<16}{'score':>9}")
            for row in swaps[:top]:
                position = row.get("codon_position")
                label = f"{row.get('ref_codon')} -> {row.get('alt_codon')}"
                print(
                    f"  {('' if position is None else position + 1):>6}  {label:<12}"
                    f"{str(row.get('aa') or ''):<16}{float(row.get('score') or 0):>9.3f}"
                )

    sequences = [item for item in (result.get("sequences") or []) if isinstance(item, dict)]
    if sequences:
        ranked = sorted(sequences, key=lambda item: float(item.get("mean_log_likelihood") or 0), reverse=True)
        print("\nSequence likelihood  (higher is more natural to the model)")
        print(f"  {'#':>2}  {'name':<28}{'codons':>8}{'mean log-lik':>14}")
        for index, item in enumerate(ranked, start=1):
            print(
                f"  {index:>2}  {str(item.get('name') or ''):<28}"
                f"{int(item.get('codons') or 0):>8}{float(item.get('mean_log_likelihood') or 0):>14.3f}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Read a CodonFM-5B result.")
    parser.add_argument("workflow_id", help="Workflow ID (UUID).")
    parser.add_argument("--table", action="store_true", help="Print readable tables instead of JSON.")
    parser.add_argument("--top", type=int, default=10, help="Synonymous swaps to show.")
    parser.add_argument("--download", help="Directory to save the run's files.")
    parser.add_argument("--base-url", default="https://api.fastfold.ai", help="API base URL.")
    args = parser.parse_args()

    api_key = resolve_fastfold_api_key()
    if not api_key:
        sys.exit(MISSING_KEY_MESSAGE)
    base_url = validate_base_url(args.base_url)
    workflow_id = validate_workflow_id(args.workflow_id)

    workflow = get_workflow(base_url, api_key, workflow_id)
    status = str(workflow.get("status") or "").upper()
    result = task_result(workflow)
    if not result:
        print(f"[codonfm] {workflow_id} status: {status}, no result yet", file=sys.stderr)
        sys.exit(1 if status in ("FAILED", "STOPPED") else 3)

    swaps = better_synonymous(result)
    top = max(1, args.top)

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

    if args.table:
        print_tables(result, swaps, top)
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
                "variants": result.get("variants") or [],
                "scanned_sites": site_count(result),
                "sites_with_better_synonymous": len(swaps),
                "top_synonymous_swaps": swaps[:top],
                "sequences": result.get("sequences") or [],
                "embed_shape": result.get("embed_shape"),
                "local_paths": local_paths,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
