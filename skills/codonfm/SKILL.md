---
name: codonfm
description: Scores codon variants, scans every codon for a better synonymous choice, and ranks encodings of the same protein with CodonFM-5B on FastFold Cloud (Workflows API `codonfm_v1`). Use when the user asks about synonymous or missense codon changes, codon optimization, expression from a coding sequence, mRNA or CDS likelihood, codon embeddings, or mentions CodonFM or Encodon.
---

# CodonFM-5B

## Overview

CodonFM-5B (NVIDIA) is a codon language model for coding sequences. One run can do any
combination of:

- **Score variants** — a codon swapped for another, synonymous or not, with a log-likelihood ratio.
- **Scan every codon** — mask each position and read the model's preference over all 64 codons, to
  find positions where a synonymous codon scores better than the one in your sequence.
- **Rank sequences** — mean log-likelihood for several encodings of the same protein, the signal
  used for codon optimization.
- **Export embeddings** — one 4,096-number vector per sequence, as features for your own model.

This skill submits a run through the FastFold Workflows API (`workflow_name: codonfm_v1`), waits
for it, and reads the result. Field reference and payload examples:
[references/inputs.md](references/inputs.md).

A 111-codon gene with a full scan takes well under a minute on a GPU.

## Authentication

**Preferred (Sandwalk agent):** Integrations → Fastfold AI Cloud, exposed as `FASTFOLD_API_KEY`
in the chat shell.

Do **not** ask users to paste secrets in chat. Do **not** create `.env` or ask for `export` until
a bundled script fails with a clear "not configured" or auth error.

**Alternatives:** workspace `.env` (`references/.env.example`), shell export, or a key from
https://cloud.fastfold.ai/api-keys.

## When to Use This Skill

- User asks what a codon change does, synonymous or amino-acid-changing.
- User wants to codon-optimize a gene, or asks which codons to swap for better expression.
- User wants to compare a native gene with a recoded one.
- User wants codon embeddings for a downstream model.
- User references `/codonfm/results/<workflow_id>` and wants the scores or the CSV.

Do **not** use it for protein structure, for non-coding RNA, or for expression of a whole cell
(that is CellGemma).

## Running Scripts

Scripts are stdlib-only Python under `scripts/`.

1. If `SANDWALK_SKILLS_DIR` is set: `python3 "$SANDWALK_SKILLS_DIR/codonfm/scripts/<name>.py" ...`
2. Else use the skill directory from the Skills listing or skill-mention context.
3. Put downloads under `"$SANDWALK_SESSION_WORKSPACE"` when set.

## Workflow

0. Make sure the API key is set (only ask if a script reports it missing).
1. **Get the coding sequence.** DNA or RNA letters, length a multiple of 3, up to 2,046 codons.
   `U` is read as `T`.
2. **Decide what to ask for.** Any combination:

   | Goal | Flag |
   |---|---|
   | Score one or more codon changes | `--variant POS:ALT` (0-based codon position), repeatable |
   | Find better synonymous codons | `--scan` (all positions) or `--scan-positions 10,42` |
   | Compare encodings | `--compare name=SEQUENCE`, repeatable |
   | Features for your own model | `--embeddings` |

   With no flags the run still reports the sequence's mean log-likelihood.
3. **Submit and wait:**
   - `python scripts/run_codonfm.py --sequence-file insulin.txt --variant 30:CAT --scan --wait`
4. **Read the result:**
   - `python scripts/fetch_results.py <workflow_id> --table`
   - add `--download <dir>` to save `result.json`, `site_scores.csv` and `embeddings.csv`
5. **Report** the variant scores with their sign explained, the strongest synonymous swaps, the
   sequence ranking, and the dashboard link.

### Commands

- Variant only: `python scripts/run_codonfm.py --sequence ATGGAATTTTAA --variant 1:GAG --wait`
- Full scan: `python scripts/run_codonfm.py --sequence-file cds.txt --scan --wait`
- Compare: `python scripts/run_codonfm.py --sequence-file native.txt --compare recoded=ATG... --wait`
- Everything: add `--scan --embeddings` and several `--variant` flags to one call.
- Wait for an existing run: `python scripts/wait_for_workflow.py <workflow_id>`
- Results: `python scripts/fetch_results.py <workflow_id> --table --top 10`

All scripts accept `--base-url` (default `https://api.fastfold.ai`).

## Reading the Result

- **Variant `score` is a log-likelihood ratio, reference minus alternate.** A **positive** score
  means the model prefers the **original** codon; a **negative** score means it prefers the
  replacement. Always say which way round it is.
- `kind` is `synonymous`, `missense`, `nonsense` or `stop_lost`. A large positive score at a
  structurally important residue is the expected reading, not a surprise.
- **Scan**: each site lists the reference codon's log-probability, the model's top codon, and the
  synonymous alternatives with their scores. A **negative** synonymous score is a candidate swap
  for codon optimization. The full 64-codon matrix per position is `site_scores.csv`.
- **Sequence likelihood** is a mean log-likelihood; higher (closer to zero) means the model finds
  that encoding more natural. Compare encodings of the **same protein**; the value is not
  comparable across different proteins or lengths.
- These are model scores, not expression measurements. Say so.

## Results + Links

After completion, always give:

- Dashboard: `https://cloud.fastfold.ai/codonfm/results/<workflow_id>`
- Public share (only if the run is public): `https://cloud.fastfold.ai/codonfm/results/<workflow_id>?shared=true`

Write links as `Label: https://…` with the bare URL visible. Copy downloaded paths from
`local_paths` / `DOWNLOADED_LOCAL_PATHS:` verbatim, one per line.

## Troubleshooting

- **`A coding sequence is a multiple of 3`**: trim or complete the last codon.
- **`codon_position … is outside the sequence`**: positions are **0-based**; codon 1 in the
  dashboard is position 0 here.
- **`alt_codon is the same as the codon in the sequence`**: pick a different replacement.
- **`Up to 64 sequences per run`** / **`The limit is 2046 codons`**: split the work.
- **FAILED**: read the log with `GET /v1/workflows/logs/<workflow_id>` and report the last lines.

## Resources

- [references/inputs.md](references/inputs.md) — every `workflow_input` field, result shape, raw API calls
- [references/.env.example](references/.env.example)
