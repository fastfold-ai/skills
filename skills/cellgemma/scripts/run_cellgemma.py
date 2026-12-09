#!/usr/bin/env python3
"""
Submit a CellGemma run (cellgemma_v1) and optionally wait for the result.

Examples:
  # Small molecule on the bundled Tahoe control cell 0
  run_cellgemma.py small_molecule --drug-name Trametinib \\
      --smiles 'CC1=C2C(=C(N(C1=O)C)NC3=C(C=C(C=C3)I)F)C(=O)N(C(=O)N2C4=CC(=CC=C4)NC(=O)C)C5CC5' \\
      --concentration '0.05 uM' --dataset tahoe --wait

  # Cytokine stimulation and CRISPR knockdown on K562
  run_cellgemma.py cytokine --gene IFNG --dataset k562 --wait
  run_cellgemma.py crispr --gene TP53 --dataset k562 --wait

  # Your own control cell: JSON with "source_genes" and "source_expression"
  run_cellgemma.py crispr --gene TP53 --control-json my_cell.json --decoder k562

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

INTERVENTIONS = ("small_molecule", "crispr", "cytokine", "clinical")
DATASETS = ("tahoe", "k562")
DECODERS = (
    "tahoe", "l1000", "emeraldbay", "sciplex", "k562", "hepg2", "jurkat",
    "rpe1", "vcc", "norman", "parse", "dong", "tisch",
)  # fmt: skip


def build_workflow_input(args: argparse.Namespace) -> dict:
    payload: dict = {"intervention": args.intervention}

    if args.intervention == "small_molecule":
        if not args.drug_name or not args.smiles:
            sys.exit("Error: small_molecule needs --drug-name and --smiles.")
        payload["drug_name"] = args.drug_name
        payload["smiles"] = args.smiles
        if args.concentration:
            payload["concentration"] = args.concentration
    elif args.intervention in ("crispr", "cytokine"):
        if not args.gene:
            sys.exit(f"Error: {args.intervention} needs --gene.")
        payload["gene"] = args.gene
    else:
        if not args.treatment:
            sys.exit("Error: clinical needs --treatment.")
        payload["treatment"] = args.treatment

    if args.control_json:
        try:
            control = json.loads(Path(args.control_json).read_text())
        except (OSError, json.JSONDecodeError) as error:
            sys.exit(f"Error: could not read --control-json: {error}")
        genes = control.get("source_genes") if isinstance(control, dict) else None
        expression = control.get("source_expression") if isinstance(control, dict) else None
        if not isinstance(genes, list) or not genes:
            sys.exit('Error: --control-json needs a non-empty "source_genes" list.')
        if not isinstance(expression, list) or len(expression) != len(genes):
            sys.exit('Error: --control-json needs "source_expression" with one value per gene.')
        payload["source_genes"] = genes
        payload["source_expression"] = expression
    else:
        if not args.dataset:
            sys.exit("Error: choose a bundled control with --dataset tahoe|k562, or pass --control-json.")
        if not 0 <= args.cell_index <= 99:
            sys.exit("Error: --cell-index must be 0 to 99 for a bundled control dataset.")
        payload["dataset"] = args.dataset
        payload["cell_index"] = args.cell_index

    # The decoder turns the predicted gene ranking into expression values.
    # Default to the one trained on the same assay as the bundled control.
    decoder = None if args.no_decoder else (args.decoder or args.dataset)
    if decoder:
        payload["use_expression_decoder"] = True
        payload["decoder"] = decoder
    else:
        payload["use_expression_decoder"] = False

    payload["temperature"] = args.temperature
    if args.max_new_tokens is not None:
        payload["max_new_tokens"] = args.max_new_tokens
    if args.seed is not None:
        payload["seed"] = args.seed
    return payload


def summarize(workflow: dict, top: int) -> dict:
    result = task_result(workflow)
    up = result.get("up") if isinstance(result.get("up"), list) else []
    down = result.get("down") if isinstance(result.get("down"), list) else []
    return {
        "genes_up": len(up),
        "genes_down": len(down),
        "top_up": up[:top],
        "top_down": down[:top],
        "has_expression": isinstance(result.get("expression"), dict),
        "artifacts": [str(item.get("path") or "") for item in task_artifacts(workflow)],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Submit a CellGemma perturbation prediction.")
    parser.add_argument("intervention", choices=INTERVENTIONS, help="Kind of perturbation.")
    parser.add_argument("--drug-name", help="small_molecule: drug name.")
    parser.add_argument("--smiles", help="small_molecule: SMILES string.")
    parser.add_argument("--concentration", help="small_molecule: for example '0.05 uM'.")
    parser.add_argument("--gene", help="crispr: gene knocked down. cytokine: cytokine gene (for example IFNG).")
    parser.add_argument("--treatment", help="clinical: treatment description.")
    parser.add_argument("--dataset", choices=DATASETS, help="Bundled control dataset.")
    parser.add_argument("--cell-index", type=int, default=0, help="Control cell in the bundled dataset (0-99).")
    parser.add_argument("--control-json", help="Your own control cell: JSON with source_genes + source_expression.")
    parser.add_argument("--decoder", choices=DECODERS, help="ExpressionDecoder (default: same as --dataset).")
    parser.add_argument("--no-decoder", action="store_true", help="Return only the ranked gene lists.")
    parser.add_argument("--temperature", type=float, default=0.0, help="0 is greedy and repeatable (0-2).")
    parser.add_argument("--max-new-tokens", type=int, help="1-8192 (default 4096).")
    parser.add_argument("--seed", type=int, help="Sampling seed (used when temperature > 0).")
    parser.add_argument("--name", help="Run name shown in the dashboard.")
    parser.add_argument("--wait", action="store_true", help="Wait for the run and print a summary.")
    parser.add_argument("--timeout", type=float, default=1800.0, help="Seconds to wait with --wait.")
    parser.add_argument("--poll-interval", type=float, default=8.0, help="Seconds between status checks.")
    parser.add_argument("--top", type=int, default=15, help="Genes per direction in the --wait summary.")
    parser.add_argument("--base-url", default="https://api.fastfold.ai", help="API base URL.")
    args = parser.parse_args()

    if not 0.0 <= args.temperature <= 2.0:
        sys.exit("Error: --temperature must be between 0 and 2.")
    if args.max_new_tokens is not None and not 1 <= args.max_new_tokens <= 8192:
        sys.exit("Error: --max-new-tokens must be 1 to 8192.")

    api_key = resolve_fastfold_api_key()
    if not api_key:
        sys.exit(MISSING_KEY_MESSAGE)
    base_url = validate_base_url(args.base_url)

    workflow_input = build_workflow_input(args)
    target = args.drug_name or args.gene or args.treatment or "run"
    name = args.name or f"CellGemma {args.intervention} {target}"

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
    print(f"[cellgemma] submitted {workflow_id}", file=sys.stderr)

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
            output["summary"] = summarize(workflow, max(1, args.top))
        else:
            exit_code = 1
    print(json.dumps(output, indent=2))
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
