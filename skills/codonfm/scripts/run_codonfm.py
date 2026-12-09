#!/usr/bin/env python3
"""
Submit a CodonFM-5B run (codonfm_v1) and optionally wait for the result.

Examples:
  # One synonymous variant
  run_codonfm.py --sequence ATGGAATTTTAA --variant 1:GAG --wait

  # Score two changes and scan every codon of a gene in a file
  run_codonfm.py --sequence-file insulin.txt --variant 30:CAT --variant 46:TTA --scan --wait

  # Rank two encodings of the same protein and export embeddings
  run_codonfm.py --sequence-file native.txt --compare recoded=ATGGCC...TAG --embeddings --wait

Codon positions are 0-based: codon 1 in the dashboard is position 0.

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

MAX_CODONS = 2046  # the model reads 2048 tokens; two are the start and end markers
MAX_SEQUENCES = 64


def clean_cds(raw: str, label: str) -> str:
    sequence = "".join(str(raw or "").split()).upper().replace("U", "T")
    if not sequence:
        sys.exit(f"Error: {label} is empty.")
    bad = sorted(set(sequence) - set("ACGT"))
    if bad:
        sys.exit(f"Error: {label} may only contain A, C, G, T (or U). Found: {''.join(bad)[:10]}")
    if len(sequence) % 3:
        sys.exit(f"Error: {label} has {len(sequence)} bases. A coding sequence is a multiple of 3.")
    if len(sequence) // 3 > MAX_CODONS:
        sys.exit(f"Error: {label} has {len(sequence) // 3} codons. The limit is {MAX_CODONS}.")
    return sequence


def read_sequence(inline: str | None, path: str | None, label: str) -> str:
    if inline and path:
        sys.exit(f"Error: pass either --{label} or --{label}-file, not both.")
    if path:
        try:
            raw = Path(path).read_text()
        except OSError as error:
            sys.exit(f"Error: could not read --{label}-file: {error}")
        # Accept a FASTA file by dropping its header lines.
        raw = "".join(line for line in raw.splitlines() if not line.startswith(">"))
    else:
        raw = inline or ""
    return clean_cds(raw, "the coding sequence")


def parse_variants(entries: list[str], sequence: str) -> list[dict]:
    codons = [sequence[i : i + 3] for i in range(0, len(sequence), 3)]
    variants: list[dict] = []
    for entry in entries:
        if ":" not in entry:
            sys.exit(f"Error: --variant must be POSITION:CODON, for example 1:GAG (got '{entry}').")
        raw_position, raw_codon = entry.split(":", 1)
        try:
            position = int(raw_position.strip())
        except ValueError:
            sys.exit(f"Error: '{raw_position}' is not a codon position. Positions are 0-based.")
        if not 0 <= position < len(codons):
            sys.exit(f"Error: codon position {position} is outside the sequence (0 to {len(codons) - 1}).")
        alt = raw_codon.strip().upper().replace("U", "T")
        if len(alt) != 3 or set(alt) - set("ACGT"):
            sys.exit(f"Error: '{raw_codon}' is not a codon. Use three DNA letters, for example GAG.")
        if alt == codons[position]:
            sys.exit(f"Error: codon {position} is already {alt}. Pick a different replacement.")
        variants.append({"codon_position": position, "ref_codon": codons[position], "alt_codon": alt})
    return variants


def parse_compare(entries: list[str]) -> list[dict]:
    sequences: list[dict] = []
    for index, entry in enumerate(entries, start=2):
        name, _, raw = entry.partition("=")
        if not raw:
            name, raw = f"Sequence {index}", entry
        sequences.append({"name": name.strip() or f"Sequence {index}", "sequence": clean_cds(raw, name.strip() or entry)})
    return sequences


def parse_scan(scan_all: bool, positions: str | None, codon_count: int):
    if positions:
        parsed = []
        for item in positions.split(","):
            item = item.strip()
            if not item:
                continue
            try:
                value = int(item)
            except ValueError:
                sys.exit(f"Error: '{item}' is not a codon position.")
            if not 0 <= value < codon_count:
                sys.exit(f"Error: scan position {value} is outside the sequence (0 to {codon_count - 1}).")
            parsed.append(value)
        if parsed:
            return parsed
    return "all" if scan_all else None


def summarize(workflow: dict, top: int) -> dict:
    result = task_result(workflow)
    variants = [item for item in (result.get("variants") or []) if isinstance(item, dict)]
    scan = result.get("scan") if isinstance(result.get("scan"), dict) else {}
    sites = [item for item in (scan.get("sites") or []) if isinstance(item, dict)]

    better = []
    for site in sites:
        options = [row for row in (site.get("synonymous") or []) if isinstance(row, dict)]
        negative = [row for row in options if isinstance(row.get("score"), int | float) and row["score"] < 0]
        if not negative:
            continue
        best = min(negative, key=lambda row: row["score"])
        better.append(
            {
                "codon_position": site.get("codon_position"),
                "ref_codon": site.get("ref_codon"),
                "alt_codon": best.get("codon"),
                "aa": site.get("aa"),
                "score": best.get("score"),
            }
        )
    better.sort(key=lambda row: row["score"])

    return {
        "variants": [
            {key: item.get(key) for key in ("codon_position", "ref_codon", "alt_codon", "kind", "score")}
            for item in variants
        ],
        "scanned_sites": len(sites),
        "sites_with_better_synonymous": len(better),
        "top_synonymous_swaps": better[:top],
        "sequences": [
            {key: item.get(key) for key in ("name", "codons", "mean_log_likelihood")}
            for item in (result.get("sequences") or [])
            if isinstance(item, dict)
        ],
        "embed_shape": result.get("embed_shape"),
        "artifacts": [str(item.get("path") or "") for item in task_artifacts(workflow)],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score codon variants, scan codons, rank encodings.")
    parser.add_argument("--sequence", help="Coding sequence (DNA or RNA letters).")
    parser.add_argument("--sequence-file", help="File holding the coding sequence (plain or FASTA).")
    parser.add_argument(
        "--variant",
        action="append",
        default=[],
        metavar="POS:CODON",
        help="Codon change to score, 0-based position, for example 1:GAG. Repeatable.",
    )
    parser.add_argument("--scan", action="store_true", help="Score all 64 codons at every position.")
    parser.add_argument("--scan-positions", help="Scan only these 0-based positions, comma-separated.")
    parser.add_argument(
        "--compare",
        action="append",
        default=[],
        metavar="NAME=SEQUENCE",
        help="Another encoding of the same protein to rank. Repeatable.",
    )
    parser.add_argument("--embeddings", action="store_true", help="Publish embeddings.csv.")
    parser.add_argument("--name", help="Run name shown in the dashboard.")
    parser.add_argument("--wait", action="store_true", help="Wait for the run and print a summary.")
    parser.add_argument("--timeout", type=float, default=1800.0, help="Seconds to wait with --wait.")
    parser.add_argument("--poll-interval", type=float, default=8.0, help="Seconds between status checks.")
    parser.add_argument("--top", type=int, default=10, help="Synonymous swaps in the --wait summary.")
    parser.add_argument("--base-url", default="https://api.fastfold.ai", help="API base URL.")
    args = parser.parse_args()

    sequence = read_sequence(args.sequence, args.sequence_file, "sequence")
    codon_count = len(sequence) // 3
    variants = parse_variants(args.variant, sequence)
    extras = parse_compare(args.compare)
    if len(extras) + 1 > MAX_SEQUENCES:
        sys.exit(f"Error: up to {MAX_SEQUENCES} sequences per run, including the main one.")
    scan = parse_scan(args.scan, args.scan_positions, codon_count)

    api_key = resolve_fastfold_api_key()
    if not api_key:
        sys.exit(MISSING_KEY_MESSAGE)
    base_url = validate_base_url(args.base_url)

    workflow_input: dict = {"sequence": sequence}
    if variants:
        workflow_input["variants"] = variants
    if scan is not None:
        workflow_input["scan"] = scan
    if extras:
        workflow_input["sequences"] = extras
    if args.embeddings:
        workflow_input["return_embeddings"] = True

    parts = [f"{codon_count} codons"]
    if variants:
        parts.append(f"{len(variants)} variants")
    if scan is not None:
        parts.append("scan")
    name = args.name or f"CodonFM {', '.join(parts)}"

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
    print(f"[codonfm] submitted {workflow_id} ({', '.join(parts)})", file=sys.stderr)

    output: dict = {
        "workflow_id": workflow_id,
        "status": created.get("status"),
        "results_url": RESULTS_URL_TEMPLATE.format(workflow_id=workflow_id),
        "codons": codon_count,
        "variants": len(variants),
        "scan": scan if scan is not None else False,
        "sequences": len(extras) + 1,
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
