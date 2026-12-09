---
name: bioemu2
description: Samples the equilibrium ensemble of a protein with BioEmu2 on FastFold Cloud (Workflows API `bioemu2_v1`). Use when the user asks how flexible a protein is, wants several conformations or an ensemble rather than one structure, asks about RMSD, radius of gyration or RMSF across samples, or mentions BioEmu, BioEmu2 or equilibrium sampling.
---

# BioEmu2

## Overview

BioEmu2 (Microsoft) generates independent samples of the shapes a protein takes at rest. Each
sample is a separate draw from the model's equilibrium distribution, not a frame of a trajectory,
so the set shows where a protein is rigid and where it moves.

Input is a **PDB entry** (biological assembly 1, every chain and ligand) or your **own sequences**
with optional ligands. One run returns a topology, a trajectory file holding every sample,
physicality checks, ensemble metrics and analysis plots.

This skill submits a run through the FastFold Workflows API (`workflow_name: bioemu2_v1`), waits
for it, and reads the result. Field reference and payload examples:
[references/inputs.md](references/inputs.md).

A small protein with 10 samples takes a few minutes on a GPU; runtime grows with the sample count.

## Authentication

**Preferred (Sandwalk agent):** Integrations → Fastfold AI Cloud, exposed as `FASTFOLD_API_KEY`
in the chat shell.

Do **not** ask users to paste secrets in chat. Do **not** create `.env` or ask for `export` until
a bundled script fails with a clear "not configured" or auth error.

**Alternatives:** workspace `.env` (`references/.env.example`), shell export, or a key from
https://cloud.fastfold.ai/api-keys.

## When to Use This Skill

- User asks how flexible or dynamic a protein is, or which part moves.
- User wants several conformations, an ensemble, or alternative states rather than one structure.
- User asks for RMSD spread, radius of gyration, or per-residue RMSF without running a simulation.
- User references `/bioemu2/results/<workflow_id>` and wants the metrics or the files.

Do **not** use it for a single best structure (use a fold model), for binding affinity, or for a
time-resolved trajectory. BioEmu2 samples are **independent draws, not a time series**: never
report a rate, a timescale, ns/day, or a free-energy landscape from them.

## Running Scripts

Scripts are stdlib-only Python under `scripts/`.

1. If `SANDWALK_SKILLS_DIR` is set: `python3 "$SANDWALK_SKILLS_DIR/bioemu2/scripts/<name>.py" ...`
2. Else use the skill directory from the Skills listing or skill-mention context.
3. Put downloads under `"$SANDWALK_SESSION_WORKSPACE"` when set.

## Workflow

0. Make sure the API key is set (only ask if a script reports it missing).
1. **Pick the input.** Either a PDB id (`--pdb-id 1UBQ`) or sequences (`--protein SEQ`, repeatable,
   with `--ligand-ccd HEM` / `--ligand-smiles 'CC(=O)O'`). A PDB entry brings its own ligands.
2. **Pick the sample count.** `--num-samples` from 1 to 64; the model's default is 8. More samples
   give a steadier picture of flexibility and take longer.
3. **Leave the rest alone unless asked.** `--sampler` (default `edm`), `--num-steps`,
   `--batch-size` (speed and GPU memory only) and `--mode` have sensible defaults.
4. **Submit and wait:**
   - `python scripts/run_bioemu2.py --pdb-id 1UBQ --num-samples 10 --wait`
5. **Read the result:**
   - `python scripts/fetch_results.py <workflow_id> --table`
   - add `--download <dir>` to save `topology.cif`, `samples.xtc`, `samples.dcd`, the plots and
     `result.json`
6. **Report** the RMSD and Rg spread, the most mobile residue, how many samples passed the
   physicality checks, and the dashboard link.

### Commands

- PDB entry: `python scripts/run_bioemu2.py --pdb-id 1UBQ --num-samples 10 --wait`
- Sequences: `python scripts/run_bioemu2.py --protein MQIFVKTLTGK... --num-samples 8 --wait`
- With ligands: add `--ligand-ccd ATP --ligand-ccd MG`, or `--ligand-smiles 'CC(=O)Oc1ccccc1C(=O)O'`
- Wait for an existing run: `python scripts/wait_for_workflow.py <workflow_id>`
- Results: `python scripts/fetch_results.py <workflow_id> --table`
- Download: `python scripts/fetch_results.py <workflow_id> --download "$SANDWALK_SESSION_WORKSPACE/bioemu2"`

All scripts accept `--base-url` (default `https://api.fastfold.ai`).

## Reading the Result

- `ensemble` holds `rmsd_mean_a` / `rmsd_std_a` (Cα RMSD of each sample to the first one),
  `rg_mean_a` / `rg_std_a` (radius of gyration), `rmsf_mean_a`, and `rmsf_max_a` with the residue
  and chain that moves most. All lengths are **ångström**.
- `samples` is one row per sample with its own `rmsd_a`, `rg_a` and PCA coordinates `pc1`/`pc2`.
  Sample order is arbitrary; **do not read it as time**.
- `physicality` reports, per sample, whether bond lengths, clashes, chirality and chain breaks look
  right. **Every sample is kept either way** — `frames_passed` out of `num_frames` tells you how
  many are clean. Mention it when the number is low.
- `files` names what was published: `topology.cif`, `samples.xtc`, `samples.dcd` (for viewers that
  need DCD), `system.yaml`, and PNG plots.
- A wide RMSD or Rg spread means a flexible protein; a tight one means a rigid fold. Say that the
  spread is over independent samples.

## Results + Links

After completion, always give:

- Dashboard: `https://cloud.fastfold.ai/bioemu2/results/<workflow_id>`
- Public share (only if the run is public): `https://cloud.fastfold.ai/bioemu2/results/<workflow_id>?shared=true`

Write links as `Label: https://…` with the bare URL visible. Copy downloaded paths from
`local_paths` / `DOWNLOADED_LOCAL_PATHS:` verbatim, one per line.

## Troubleshooting

- **`num_samples must be 1 to 64`**: lower the count.
- **`a ligand needs a CCD code, a SMILES string, or an InChI`**: BioEmu2 takes a CCD code
  (`HEM`, `ATP`, `MG`), a SMILES string or an InChI. It does **not** take an SDF file; OpenMMDL
  does, because that simulation starts from the ligand's 3D coordinates.
- **Out of GPU memory on a large system**: pass a smaller `--batch-size`. It changes speed and
  memory only, not the result.
- **`ensemble_error` in the result**: the metrics step failed but the samples are still there;
  report the files and the error.
- **FAILED**: read the log with `GET /v1/workflows/logs/<workflow_id>` and report the last lines.

## Resources

- [references/inputs.md](references/inputs.md) — every `workflow_input` field, result shape, raw API calls
- [references/.env.example](references/.env.example)
