---
name: admet
description: Scores small molecules on 41 TDC ADMET endpoints with ADMET-AI on FastFold Cloud (Workflows API `admet_v1`). Use when the user asks about absorption, distribution, metabolism, excretion or toxicity, drug-likeness, solubility, hERG, BBB penetration, CYP inhibition, clearance or half-life, wants to compare molecules by SMILES, or mentions ADMET, ADMET-AI or TDC.
---

# ADMET-AI

## Overview

ADMET-AI (Greenstone Biosciences) predicts 41 Therapeutics Data Commons ADMET endpoints plus
physicochemical properties from a SMILES string. One run scores any number of molecules, so a
series can be compared side by side.

This skill submits a run through the FastFold Workflows API (`workflow_name: admet_v1`), waits for
it, and reads the table. Field reference and the endpoint list:
[references/inputs.md](references/inputs.md).

A run takes a few seconds on CPU.

## Authentication

**Preferred (Sandwalk agent):** Integrations → Fastfold AI Cloud, exposed as `FASTFOLD_API_KEY`
in the chat shell.

Do **not** ask users to paste secrets in chat. Do **not** create `.env` or ask for `export` until
a bundled script fails with a clear "not configured" or auth error.

**Alternatives:** workspace `.env` (`references/.env.example`), shell export, or a key from
https://cloud.fastfold.ai/api-keys.

## When to Use This Skill

- User asks whether a molecule is orally available, brain-penetrant, soluble, or toxic.
- User wants drug-likeness (QED), Lipinski, logP, clearance, half-life, hERG or CYP numbers.
- User wants to rank or compare several compounds by ADMET profile.
- User references `/admet/results/<workflow_id>` and wants the table or the CSV.

Do **not** use it for structure prediction, binding affinity, or synthesis planning. Affinity to a
named protein is a fold job with Nesso-1 or Boltz-2 (see the `fold` skill).

## Running Scripts

Scripts are stdlib-only Python under `scripts/`.

1. If `SANDWALK_SKILLS_DIR` is set: `python3 "$SANDWALK_SKILLS_DIR/admet/scripts/<name>.py" ...`
2. Else use the skill directory from the Skills listing or skill-mention context.
3. Put downloads under `"$SANDWALK_SESSION_WORKSPACE"` when set.

## Workflow

0. Make sure the API key is set (only ask if a script reports it missing).
1. **Collect the molecules.** One SMILES per molecule, with an optional name. A name is only a
   label; it does not affect the prediction.
2. **Submit and wait:**
   - `python scripts/run_admet.py --smiles 'CC(=O)Oc1ccccc1C(=O)O' --name Aspirin --wait`
   - several at once: repeat `--smiles`/`--name`, or pass `--smiles-file molecules.txt`
     (one `SMILES[<tab>|,]name` per line)
3. **Read the result:**
   - `python scripts/fetch_results.py <workflow_id> --table`
   - add `--properties logP,QED,hERG` to show only the endpoints you care about
   - add `--download <dir>` to save `result.json`, `input.json` and `admet.csv`
4. **Report** the endpoints the user asked about, flag anything outside the usual drug-like range,
   give the dashboard link, and say these are model predictions.

### Commands

- Submit: `python scripts/run_admet.py --smiles '<SMILES>' [--name NAME] [--wait]`
- Several: `python scripts/run_admet.py --smiles 'A' --name a --smiles 'B' --name b --wait`
- From a file: `python scripts/run_admet.py --smiles-file molecules.txt --wait`
- Wait for an existing run: `python scripts/wait_for_workflow.py <workflow_id>`
- Results: `python scripts/fetch_results.py <workflow_id> --table`
- Download: `python scripts/fetch_results.py <workflow_id> --download "$SANDWALK_SESSION_WORKSPACE/admet"`

All scripts accept `--base-url` (default `https://api.fastfold.ai`).

## Reading the Result

- `result.rows` is one row per molecule. Every row carries `smiles`, `name`, the physicochemical
  properties, each endpoint's score, and a `*_drugbank_approved_percentile` companion column.
- **Classification endpoints** (hERG, BBB, CYP inhibition, toxicity, …) are **probabilities from 0
  to 1**: the model's chance the label is positive. **Regression endpoints** (logP, solubility,
  clearance, half-life, …) are values in that endpoint's own unit.
- A **percentile** says where the molecule sits among approved drugs. 90 pct for a toxicity
  endpoint is a warning; 90 pct for solubility is good. Read the direction per endpoint.
- Higher is not uniformly better. Name the endpoint and its direction when you report a number.
- These are model estimates, not assay measurements. Say so.

## Results + Links

After completion, always give:

- Dashboard: `https://cloud.fastfold.ai/admet/results/<workflow_id>`
- Public share (only if the run is public): `https://cloud.fastfold.ai/admet/results/<workflow_id>?shared=true`

Write links as `Label: https://…` with the bare URL visible. Copy downloaded paths from
`local_paths` / `DOWNLOADED_LOCAL_PATHS:` verbatim, one per line.

## Troubleshooting

- **`smiles is required`**: at least one non-empty SMILES must be sent.
- **A molecule scores oddly**: check the SMILES parses. ADMET-AI does not reject a syntactically
  valid but chemically odd structure.
- **FAILED**: read the log with `GET /v1/workflows/logs/<workflow_id>` and report the last lines.

## Resources

- [references/inputs.md](references/inputs.md) — payload, endpoint groups, result shape, raw API calls
- [references/.env.example](references/.env.example)
