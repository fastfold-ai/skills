#!/usr/bin/env python3
"""
Submit a BioEmu2 equilibrium sampling run (bioemu2_v1) and optionally wait for it.

Examples:
  # A PDB entry, with all of its chains and ligands
  run_bioemu2.py --pdb-id 1UBQ --num-samples 10 --wait

  # Your own sequence
  run_bioemu2.py --protein MQIFVKTLTGKTITLEVEPSDTIENVKAKIQDKEGIPPDQQRLIFAGKQLEDGRTLSDYNIQKESTLHLVLRLRGG --wait

  # Protein with a cofactor and an ion
  run_bioemu2.py --protein VIGPPGCGKGTQCEKLAEAGVEVVAA --ligand-ccd ATP --ligand-ccd MG --wait

Samples are independent draws from the equilibrium distribution, not a trajectory.

stdout: one JSON object (workflow_id, status, results_url, and with --wait a summary).
stderr: progress.
Exit codes: 0 ok, 1 run FAILED/STOPPED or bad input, 2 timeout.
"""

from __future__ import annotations

import argparse
import json
import re
import string
import sys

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

MODES = ("equilibrium", "folded")
SAMPLERS = ("edm", "edm_gd", "edm_fk", "edm_fkc")
PHYSICALITY = ("high_quality", "no_filter")
MAX_SAMPLES = 64


def chain_id(index: int) -> str:
    """A, B, ... Z, then AA, AB, ... for long systems."""
    letters = string.ascii_uppercase
    if index < len(letters):
        return letters[index]
    return letters[index // len(letters) - 1] + letters[index % len(letters)]


def build_system(args: argparse.Namespace) -> dict:
    entities: list[dict] = []
    for sequence in args.protein:
        clean = re.sub(r"\s+", "", sequence).upper()
        if not clean or not clean.isalpha():
            sys.exit("Error: --protein takes one-letter amino acids.")
        entities.append({"entity_type": "protein", "asym_ids": [chain_id(len(entities))], "sequence": clean})
    for code in args.ligand_ccd:
        value = code.strip().upper()
        if not value.isalnum():
            sys.exit(f"Error: '{code}' is not a CCD code. Use letters and numbers, for example HEM.")
        entities.append({"entity_type": "ligand", "asym_ids": [chain_id(len(entities))], "ccd_code": value})
    for smiles in args.ligand_smiles:
        value = smiles.strip()
        if not value:
            continue
        entities.append({"entity_type": "ligand", "asym_ids": [chain_id(len(entities))], "smiles": value})
    for inchi in args.ligand_inchi:
        value = inchi.strip()
        if not value:
            continue
        entities.append({"entity_type": "ligand", "asym_ids": [chain_id(len(entities))], "inchi": value})
    return {"entities": entities}


def summarize(workflow: dict) -> dict:
    result = task_result(workflow)
    ensemble = result.get("ensemble") if isinstance(result.get("ensemble"), dict) else {}
    return {
        "num_frames": result.get("num_frames"),
        "frames_passed": result.get("frames_passed"),
        "ensemble": {
            key: ensemble.get(key)
            for key in (
                "n_residues",
                "rmsd_mean_a",
                "rmsd_std_a",
                "rg_mean_a",
                "rg_std_a",
                "rmsf_mean_a",
                "rmsf_max_a",
                "rmsf_max_residue",
                "rmsf_max_chain",
            )
            if key in ensemble
        },
        "ensemble_error": result.get("ensemble_error"),
        "files": result.get("files"),
        "artifacts": [str(item.get("path") or "") for item in task_artifacts(workflow)],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Sample a protein's equilibrium ensemble with BioEmu2.")
    parser.add_argument("--pdb-id", help="RCSB entry, for example 1UBQ. Brings all chains and ligands.")
    parser.add_argument("--protein", action="append", default=[], help="Protein sequence; repeat for more chains.")
    parser.add_argument("--ligand-ccd", action="append", default=[], help="Ligand or ion by CCD code (HEM, ATP, MG).")
    parser.add_argument("--ligand-smiles", action="append", default=[], help="Ligand as a SMILES string.")
    parser.add_argument("--ligand-inchi", action="append", default=[], help="Ligand as an InChI string.")
    parser.add_argument("--mode", choices=MODES, default="equilibrium", help="What to sample.")
    parser.add_argument("--num-samples", type=int, default=10, help=f"Structures to generate (1-{MAX_SAMPLES}).")
    parser.add_argument("--batch-size", type=int, help="Structures denoised together; speed and memory only.")
    parser.add_argument("--num-steps", type=int, help="Denoising steps (default: the sampler's own value).")
    parser.add_argument("--sampler", choices=SAMPLERS, default="edm", help="Sampling algorithm.")
    parser.add_argument("--physicality", choices=PHYSICALITY, default="high_quality", help="Per-sample checks.")
    parser.add_argument("--seed", type=int, help="Fixes the random draw so the run repeats.")
    parser.add_argument("--name", help="Run name shown in the dashboard.")
    parser.add_argument("--wait", action="store_true", help="Wait for the run and print a summary.")
    parser.add_argument("--timeout", type=float, default=3600.0, help="Seconds to wait with --wait.")
    parser.add_argument("--poll-interval", type=float, default=10.0, help="Seconds between status checks.")
    parser.add_argument("--base-url", default="https://api.fastfold.ai", help="API base URL.")
    args = parser.parse_args()

    has_sequences = bool(args.protein or args.ligand_ccd or args.ligand_smiles or args.ligand_inchi)
    if bool(args.pdb_id) == has_sequences:
        sys.exit("Error: pass either --pdb-id or at least one --protein, not both.")
    if args.pdb_id and not re.fullmatch(r"[0-9][A-Za-z0-9]{3}", args.pdb_id.strip()):
        sys.exit("Error: a PDB id is 4 characters and starts with a number, for example 1UBQ.")
    if has_sequences and not args.protein:
        sys.exit("Error: a system needs at least one --protein.")
    if not 1 <= args.num_samples <= MAX_SAMPLES:
        sys.exit(f"Error: --num-samples must be 1 to {MAX_SAMPLES}.")
    if args.batch_size is not None and not 1 <= args.batch_size <= args.num_samples:
        sys.exit("Error: --batch-size must be 1 up to --num-samples.")
    if args.num_steps is not None and args.num_steps < 1:
        sys.exit("Error: --num-steps must be 1 or more.")

    api_key = resolve_fastfold_api_key()
    if not api_key:
        sys.exit(MISSING_KEY_MESSAGE)
    base_url = validate_base_url(args.base_url)

    workflow_input: dict = {
        "mode": args.mode,
        "num_samples": args.num_samples,
        "sampler": args.sampler,
        "physicality_filter": args.physicality,
    }
    if args.pdb_id:
        workflow_input["pdb_id"] = args.pdb_id.strip().upper()
    else:
        workflow_input["system"] = build_system(args)
    if args.batch_size is not None:
        workflow_input["batch_size"] = args.batch_size
    if args.num_steps is not None:
        workflow_input["num_steps"] = args.num_steps
    if args.seed is not None:
        workflow_input["seed"] = args.seed

    target = workflow_input.get("pdb_id") or f"{len(args.protein)} chains"
    name = args.name or f"BioEmu2 {target} x{args.num_samples}"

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
    print(f"[bioemu2] submitted {workflow_id} ({args.num_samples} samples)", file=sys.stderr)

    output: dict = {
        "workflow_id": workflow_id,
        "status": created.get("status"),
        "results_url": RESULTS_URL_TEMPLATE.format(workflow_id=workflow_id),
        "workflow_input": workflow_input,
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
