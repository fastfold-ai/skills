---
name: cellgemma
description: Predicts how a cell's gene expression changes after a perturbation with CellGemma on FastFold Cloud (Workflows API `cellgemma_v1`). Use when the user asks what a drug, small molecule, CRISPR knockdown, cytokine, or clinical treatment does to gene expression, wants up- or down-regulated genes, a perturbation or single-cell response prediction, or mentions CellGemma, Tahoe, K562, or an ExpressionDecoder.
---

# CellGemma

## Overview

CellGemma (`google/cellgemma-e4b`, Google DeepMind) takes one control cell and a perturbation and
predicts the perturbed cell. It returns a ranked list of genes going up and down, and, with an
ExpressionDecoder, a predicted expression value for every gene.

This skill submits a run through the FastFold Workflows API (`workflow_name: cellgemma_v1`), waits
for it, and reads the result. Field reference and payload examples:
[references/inputs.md](references/inputs.md).

A run takes about one to two minutes on a GPU.

## Authentication

**Preferred (Sandwalk agent):** Integrations → Fastfold AI Cloud, exposed as `FASTFOLD_API_KEY`
in the chat shell.

Do **not** ask users to paste secrets in chat. Do **not** create `.env` or ask for `export` until
a bundled script fails with a clear "not configured" or auth error.

**Alternatives:** workspace `.env` (`references/.env.example`), shell export, or a key from
https://cloud.fastfold.ai/api-keys.

## When to Use This Skill

- User asks what a drug or small molecule does to gene expression in a cell.
- User wants the genes up- or down-regulated by a CRISPR knockdown or a cytokine.
- User mentions CellGemma, a perturbation prediction, Tahoe, K562, or an ExpressionDecoder.
- User has their own control cell (genes + expression) and wants the perturbed profile.
- User references `/cellgemma/results/<workflow_id>` and wants the genes or the CSV.

Do **not** use it for protein structure, binding affinity, or ADMET properties.

## Running Scripts

Scripts are stdlib-only Python under `scripts/`.

1. If `SANDWALK_SKILLS_DIR` is set: `python3 "$SANDWALK_SKILLS_DIR/cellgemma/scripts/<name>.py" ...`
2. Else use the skill directory from the Skills listing or skill-mention context.
3. Put downloads under `"$SANDWALK_SESSION_WORKSPACE"` when set.

## Workflow

0. Make sure the API key is set (only ask if a script reports it missing).
1. **Pick the intervention and its required fields.**

   | Intervention | Required | Example |
   |---|---|---|
   | `small_molecule` | `--drug-name`, `--smiles` (and usually `--concentration`) | Trametinib, `0.05 uM` |
   | `crispr` | `--gene` (gene knocked down) | `TP53` |
   | `cytokine` | `--gene` (cytokine gene) | `IFNG` |
   | `clinical` | `--treatment` | free text |

2. **Pick the control cell.** Either a bundled dataset (`--dataset tahoe` or `k562`, with
   `--cell-index` 0–99), or the user's own cell via `--control-json` (a JSON file with
   `source_genes` and `source_expression`, one value per gene).
3. **Pick the decoder.** By default the script uses the decoder matching `--dataset`. With the
   user's own control cell, ask which assay it comes from and pass `--decoder`. Use `--no-decoder`
   only when the user wants just the ranked gene lists.
4. **Submit and wait:**
   - `python scripts/run_cellgemma.py cytokine --gene IFNG --dataset k562 --wait`
5. **Read the result:**
   - `python scripts/fetch_results.py <workflow_id> --top 20 --table`
   - add `--download <dir>` to save `result.json`, `input.json` and `predicted_expression.csv`
6. **Report** the largest increases and decreases, the dashboard link, and any downloaded paths.

### Commands

- Submit (add `--wait` to block until done and print a summary):
  - `python scripts/run_cellgemma.py small_molecule --drug-name Trametinib --smiles '<SMILES>' --concentration '0.05 uM' --dataset tahoe --wait`
  - `python scripts/run_cellgemma.py crispr --gene TP53 --dataset k562 --wait`
  - `python scripts/run_cellgemma.py crispr --gene TP53 --control-json my_cell.json --decoder k562`
- Wait for an existing run:
  - `python scripts/wait_for_workflow.py <workflow_id> --timeout 1800`
- Results:
  - `python scripts/fetch_results.py <workflow_id> --table`
  - `python scripts/fetch_results.py <workflow_id> --download "$SANDWALK_SESSION_WORKSPACE/cellgemma"`

All scripts accept `--base-url` (default `https://api.fastfold.ai`).

## Reading the Result

- `up` / `down`: the model's ranked gene lists, each gene once.
- With a decoder, each gene row has `control`, `baseline`, `predicted` and `change`, all in
  **log1p-normalized expression**. `change` is predicted minus control.
- **`direction` and `rank` are relative to the dataset-wide mean response**, not to the control
  cell. A gene ranked "down" can still sit above its control level. When the user asks what went
  up or down, report by `change` (this is what `fetch_results.py --table` sorts by) and say which
  one you are using.
- `predicted_expression.csv` covers every gene; `result.json` covers the genes the model named.
- `--temperature 0` (the default) is greedy and repeatable. Above 0, results vary with `--seed`.
- These are model predictions, not measurements. Say so when reporting.

## Results + Links

After completion, always give:

- Dashboard: `https://cloud.fastfold.ai/cellgemma/results/<workflow_id>`
- Public share (only if the run is public): `https://cloud.fastfold.ai/cellgemma/results/<workflow_id>?shared=true`

Write links as `Label: https://…` with the bare URL visible. Copy downloaded paths from
`local_paths` / `DOWNLOADED_LOCAL_PATHS:` verbatim, one per line.

## Troubleshooting

- **`dataset must be tahoe or k562`**: pass `--dataset`, or supply `--control-json`.
- **`cell_index must be 0 to 99`**: each bundled dataset ships 100 control cells.
- **`decoder must be one of ...`**: see the decoder list in [references/inputs.md](references/inputs.md).
- **COMPLETED but no result**: the result is written a few seconds after the status changes.
  `wait_for_workflow.py` and `run_cellgemma.py --wait` already handle this; re-run
  `fetch_results.py` after a moment.
- **FAILED**: read the log with `GET /v1/workflows/logs/<workflow_id>` and report the last lines.

## Resources

- [references/inputs.md](references/inputs.md) — every `workflow_input` field, decoders, result shape, raw API calls
- [references/.env.example](references/.env.example)
