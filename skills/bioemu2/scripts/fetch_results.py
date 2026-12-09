#!/usr/bin/env python3
"""
Read a finished BioEmu2 run: ensemble metrics, per-sample spread, physicality
checks, and optionally download the structures and plots.

Examples:
  fetch_results.py <workflow_id>                   # JSON summary
  fetch_results.py <workflow_id> --table           # readable tables on stdout
  fetch_results.py <workflow_id> --top 10 --table  # most mobile residues
  fetch_results.py <workflow_id> --download ./out  # topology.cif, samples.xtc/.dcd, plots

Samples are independent draws, not a trajectory: sample order is not time.
All lengths are angstrom.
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

ENSEMBLE_KEYS = (
    ("n_residues", "residues", ""),
    ("n_frames", "samples", ""),
    ("rmsd_mean_a", "Ca RMSD mean", "A"),
    ("rmsd_std_a", "Ca RMSD sd", "A"),
    ("rg_mean_a", "radius of gyration", "A"),
    ("rg_std_a", "Rg sd", "A"),
    ("rmsf_mean_a", "RMSF mean", "A"),
    ("rmsf_max_a", "RMSF max", "A"),
)


def print_tables(result: dict, top: int) -> None:
    ensemble = result.get("ensemble") if isinstance(result.get("ensemble"), dict) else {}
    print("\nEnsemble  (spread over independent samples, not over time)")
    if not ensemble:
        print("  (no metrics; see ensemble_error)")
    for key, label, unit in ENSEMBLE_KEYS:
        value = ensemble.get(key)
        if value is None:
            continue
        text = f"{value:.3f}" if isinstance(value, float) else str(value)
        print(f"  {label:<22}{text:>10} {unit}")
    if ensemble.get("rmsf_max_residue") is not None:
        print(
            f"  {'most mobile residue':<22}"
            f"{str(ensemble.get('rmsf_max_chain') or '')}{ensemble.get('rmsf_max_residue')}".rstrip()
        )

    passed = result.get("frames_passed")
    frames = result.get("num_frames")
    if frames is not None:
        print(f"\nPhysicality: {passed} of {frames} samples passed every check (all samples are kept).")

    rmsf = [row for row in (ensemble.get("rmsf") or []) if isinstance(row, dict)]
    if rmsf:
        mobile = sorted(rmsf, key=lambda row: float(row.get("rmsf_a") or 0), reverse=True)[:top]
        print("\nMost mobile residues")
        print(f"  {'chain':<8}{'residue':>8}{'RMSF (A)':>12}")
        for row in mobile:
            print(f"  {str(row.get('chain') or ''):<8}{row.get('residue'):>8}{float(row.get('rmsf_a') or 0):>12.3f}")

    samples = [row for row in (ensemble.get("samples") or []) if isinstance(row, dict)]
    if samples:
        print("\nPer sample  (order is arbitrary)")
        print(f"  {'sample':>7}{'RMSD (A)':>11}{'Rg (A)':>10}")
        for row in samples:
            print(f"  {row.get('sample'):>7}{float(row.get('rmsd_a') or 0):>11.3f}{float(row.get('rg_a') or 0):>10.3f}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Read a BioEmu2 result.")
    parser.add_argument("workflow_id", help="Workflow ID (UUID).")
    parser.add_argument("--table", action="store_true", help="Print readable tables instead of JSON.")
    parser.add_argument("--top", type=int, default=10, help="Most mobile residues to show.")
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
        print(f"[bioemu2] {workflow_id} status: {status}, no result yet", file=sys.stderr)
        sys.exit(1 if status in ("FAILED", "STOPPED") else 3)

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
        print_tables(result, max(1, args.top))
        print(f"\nResults: {RESULTS_URL_TEMPLATE.format(workflow_id=workflow_id)}")
        if local_paths:
            print("DOWNLOADED_LOCAL_PATHS:")
            for path in local_paths:
                print(path)
        return

    ensemble = result.get("ensemble") if isinstance(result.get("ensemble"), dict) else {}
    print(
        json.dumps(
            {
                "workflow_id": workflow_id,
                "status": status,
                "results_url": RESULTS_URL_TEMPLATE.format(workflow_id=workflow_id),
                "mode": result.get("mode"),
                "pdb_id": result.get("pdb_id"),
                "sampler": result.get("sampler"),
                "num_frames": result.get("num_frames"),
                "frames_passed": result.get("frames_passed"),
                "ensemble": {key: value for key, value in ensemble.items() if key not in ("rmsf", "samples")},
                "ensemble_error": result.get("ensemble_error"),
                "files": result.get("files"),
                "local_paths": local_paths,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
