# BioEmu2 inputs and results

Workflow name: `bioemu2_v1`. Model: BioEmu2 (Microsoft), checkpoint `bioemu2-preview`. Runs on GPU.

## workflow_input

| Field | Type | Notes |
|---|---|---|
| `pdb_id` | string | A 4-character RCSB id, for example `1UBQ`. Downloaded as biological assembly 1, so every chain and ligand in the entry is included. Use this **or** `system`. |
| `system` | object | `{"entities": [...]}` for your own molecules. See below. |
| `mode` | string | `equilibrium` (default) samples the range of shapes at rest; `folded` samples close to one predicted fold. |
| `num_samples` | int | 1 to 64. The model's default is 8. |
| `batch_size` | int | How many structures are denoised together. Speed and GPU memory only, never the result. Defaults to `num_samples`. |
| `num_steps` | int | Denoising steps. Defaults to the sampler's own value, 200 or 500. |
| `sampler` | string | `edm` (default, unsteered), `edm_gd` (gradient guidance), `edm_fk` (Feynman-Kac resampling), `edm_fkc` (Feynman-Kac corrector). The steered ones take longer. |
| `physicality_filter` | string | `high_quality` (default) checks every sample; `no_filter` skips the checks. Samples are kept either way. |
| `seed` | int | Fixes the random draw so a run repeats. Omit for a new draw each time. |

### `system.entities`

```json
{
  "system": {
    "entities": [
      { "entity_type": "protein", "asym_ids": ["A"], "sequence": "VIGPPGCGKGTQCEKLAEAGVEVVAA" },
      { "entity_type": "ligand", "asym_ids": ["B"], "ccd_code": "ATP" },
      { "entity_type": "ligand", "asym_ids": ["C"], "smiles": "CC(=O)Oc1ccccc1C(=O)O" }
    ]
  }
}
```

A ligand entity carries **exactly one** of `ccd_code`, `smiles` or `inchi`. There is no SDF input.
`asym_ids` are the chain labels: one per entity, `A`, `B`, `C`, … in order.

```json
{
  "name": "BioEmu2 ubiquitin",
  "workflow_name": "bioemu2_v1",
  "workflow_input": {
    "pdb_id": "1UBQ",
    "mode": "equilibrium",
    "num_samples": 10,
    "sampler": "edm",
    "physicality_filter": "high_quality",
    "seed": 1
  }
}
```

## Result

`tasks[0].result_raw_json.result`:

```json
{
  "mode": "equilibrium",
  "pdb_id": "1UBQ",
  "sampler": "edm",
  "num_samples": 10,
  "seed": 1,
  "files": {
    "topology": "topology.cif",
    "trajectory": "samples.xtc",
    "trajectory_dcd": "samples.dcd",
    "system": "system.yaml"
  },
  "num_frames": 10,
  "frames_passed": 10,
  "physicality": [{ "frame": 1, "passed": true }],
  "ensemble": {
    "n_frames": 10,
    "n_residues": 76,
    "rmsd_mean_a": 0.98,
    "rmsd_std_a": 0.41,
    "rg_mean_a": 11.28,
    "rg_std_a": 0.19,
    "rmsf_mean_a": 0.87,
    "rmsf_max_a": 4.84,
    "rmsf_max_residue": 76,
    "rmsf_max_chain": "A",
    "pca_variance": [0.41, 0.19],
    "samples": [{ "sample": 1, "rmsd_a": 0.0, "rg_a": 11.3, "pc1": -1.2, "pc2": 0.4 }],
    "rmsf": [{ "residue": 1, "chain": "A", "rmsf_a": 1.4 }]
  },
  "ensemble_error": null
}
```

All lengths are ångström. `rmsd_a` is the Cα RMSD of that sample to the first sample.

Artifacts on the task: `result.json`, `input.json`, `topology.cif`, `samples.xtc`, `samples.dcd`,
`system.yaml` and the analysis PNGs.

### What the numbers do and do not mean

- Samples are **independent draws** from the equilibrium distribution. They are **not** a
  trajectory: there is no time axis, no rate, no ns/day, and no free-energy landscape to read off
  the PCA coordinates.
- A wide RMSD or Rg spread means the protein takes many shapes; a tight one means a rigid fold.
- `rmsf_max_residue` is the residue that varies most across samples, usually a terminus or a loop.
- `frames_passed` counts samples that passed the physicality checks. All samples are published.

## Raw API

```bash
BASE=https://api.fastfold.ai

curl -sS -X POST "$BASE/v1/workflows" \
  -H "X-API-Key: $FASTFOLD_API_KEY" -H "Content-Type: application/json" \
  -d '{"name":"BioEmu2","workflow_name":"bioemu2_v1","workflow_input":{"pdb_id":"1UBQ","num_samples":10}}'

curl -sS "$BASE/v1/workflows/<workflow_id>" -H "X-API-Key: $FASTFOLD_API_KEY"
curl -sS "$BASE/v1/workflows/logs/<workflow_id>" -H "X-API-Key: $FASTFOLD_API_KEY"
```

Poll until `status` is `COMPLETED`, `FAILED` or `STOPPED`. The result is written a few seconds
after the status turns `COMPLETED`.
