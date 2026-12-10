# Changelog

All notable changes to the Fastfold AI Skills catalog are documented here.

This catalog is versioned as a whole (one release tag per catalog version).
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the catalog adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.4.1] - 2026-12-10

### Changed

- The README points setup at `fastfold-cli login` instead of a script piped into Python.

## [1.4.0] - 2026-12-10

### Added

- Skills use the key saved by `fastfold-cli login`, in `~/.fastfold/credentials.json`.
  An agent can now set everything up from one prompt: "Set up Fastfold for me. Fetch
  https://fastfold.ai/get-started.md and follow it." `FASTFOLD_API_KEY`, a project
  `.env` and the key Sandwalk manages still come first, in that order.
- README: the one-prompt setup, and the Fastfold MCP server at `https://mcp.fastfold.ai`
  as another way to run the same models.

## [1.3.1] - 2026-12-09

### Changed

- Share, dashboard, viewer, and API-key links now use `https://fastfold.ai`. Older
  `cloud.fastfold.ai` links still open through the permanent redirect.
- `admet` and `bioemu2` send `User-Agent: fastfold-skills/<skill>`, so those runs
  are named in usage instead of showing up as an unknown client.

## [1.3.0] - 2026-12-08

### Added

- `bioemu2`: new skill for BioEmu2 equilibrium ensembles (`bioemu2_v1`) — sample from a
  PDB entry or your own sequences with CCD, SMILES or InChI ligands, then read RMSD and
  Rg spread, per-residue RMSF, physicality checks, and download the topology, the
  trajectory (XTC and DCD) and the analysis plots. Says plainly that samples are
  independent draws, so no rate, timescale or free-energy landscape is read off them.
- `admet`: new skill for ADMET-AI (`admet_v1`) — score one molecule or a whole series on
  41 TDC endpoints from SMILES, pick out single properties, and read the percentile
  against approved drugs. Explains which endpoints are probabilities and which are values.
- `codonfm`: new skill for CodonFM-5B (`codonfm_v1`) — score any number of codon variants
  (synonymous or not), scan every position for a synonymous codon the model prefers,
  rank several encodings of the same protein by mean log-likelihood, and export codon
  embeddings. Covers the sign of the score and the 0-based codon positions.
- `cellgemma`: new skill for CellGemma perturbation predictions (`cellgemma_v1`) —
  submit a small-molecule, CRISPR, cytokine or clinical run against a bundled control
  cell or your own, wait for it, list the largest predicted expression changes, and
  download `predicted_expression.csv`.
- `fold`: SimpleFold 2 (`simplefold2_155m` … `simplefold2_3b_pdbonly`) — model catalog
  row, params, a protein-with-ligand payload example, and the note that it folds from a
  single sequence with no MSA search.
- `fold`: Mol-1 (`mol1`) — model catalog row, params (`diffusionSample`, `numModelSeeds`,
  `seed`), a protein / DNA / RNA / ligand / ion payload example, and how to read the
  per-sample `samples` list in the metrics JSON.

## [1.2.0] - 2026-12-07

### Added

- `boltz`: run sizing guidance for de novo design — 20k / 50k / 100k tiers with
  50,000 as the recommended default, and an explicit warning that the
  `num_proteins` floor of 10 is a smoke test rather than a campaign.
- `boltz`: `references/target_exploration.md` — optional pre-design scouting pass
  that compares crop / epitope / domain framings with 50-design runs, picks a
  winner by max `binding_confidence`, and sizes the full campaign from its yield.
  Adapted from boltz-bio/boltz-api-skills (MIT), kept dependency-free.
- `boltz`: per-mode payload schemas in `references/api.md` — entity shape,
  `binding` variants, all three `binder_specification` variants, the designed-protein
  sequence DSL, `rules`, `molecule_filters`, `target` variants, and the
  `num_proteins` 10-1,000,000 range.
- `boltz`: ranking guidance — `binding_confidence` desc with `iptm` /
  `min_interaction_pae` tiebreakers, `optimization_score` not emitted for
  `protein:design`, and the designed binder returning as `type: "protein"`.
- `boltz`: async submit path (`start --raw-output --transform id` ->
  `download-results` -> `download-status`) alongside the existing blocking `run`,
  with per-mode poll intervals and non-blocking launch guidance.
- `boltz`: device-code authentication (`boltz-api auth status` /
  `auth login --device-code`) as an alternative to `BOLTZ_API_KEY`, plus
  `boltz-api --version`, the Windows PowerShell installer, and CLI update handling.
- `boltz`: library normalization guidance for small-molecule screens (CSV / `.smi`
  / `.txt`), and setting per-item `id` so results carry `external_id` for
  reconciling filtered-out inputs.
- `boltz`: ADME pricing ($0.01/molecule) and `--workspace-id` for admin keys.

### Changed

- `boltz`: hardened the spending gate — a fresh explicit approval is required for
  every billable submit (an earlier plan or phase approval does not carry over),
  the gate still applies under auto-accept / bypass modes, and no dollar figure may
  be quoted or extrapolated unless `estimate-cost` returned it.

### Fixed

- `boltz`: the curated nanobody example sent `modality` inside a `boltz_curated`
  `binder_specification`, which the API rejects — `binder` carries the modality.
- `boltz`: `references/results.md` documented one run layout for all modes.
  `sab` / `adme` write `outputs/archive.tar.gz`; design and screen write `results/`
  with an `index.jsonl` that was previously undocumented.
- `boltz`: documented the nested `metrics.json` shape for structure-and-binding
  (`best_sample.metrics`, top-level `binding_metrics`) instead of implying flat keys.
- `boltz`: added the payload rules behind opaque `400 VALIDATION_ERROR` responses —
  `value` vs `sequence`, `chain_ids` vs `chain_id`, 0-based residue indices,
  flat `binding` block, `@yaml://` / `@json://` / `@data://` input forms, absolute
  paths, and keeping calls top-level in permission-gated runtimes.

## [1.1.5] - 2026-08-05

### Changed

- Download-heavy skills now emit absolute `local_paths` /
  `DOWNLOADED_LOCAL_PATHS:` early in script stdout/JSON so agents can cite
  clickable full paths (survives tool-result truncation of long URL lists):
  `fold` (`collect_artifacts.py`, `download_cif.py`),
  `protein_design_boltzgen` (`workflow_api.py` download / wait auto-download),
  `md_openmmdl` / `md_openmm_calvados` (`extract_frame.py --download`),
  `md_openmm_calvados` (`fetch_uniprot.py`).
- Matching `SKILL.md` cite rules: copy `local_paths` verbatim; never
  middle-truncate filenames/ids; prefer `Label: https://…` / absolute local
  paths over markdown `[Label](url)` for sandwalk TUI click-to-open.

## [1.1.4] - 2026-08-02

### Added

- `fold`: ESMFold2 support (`esmfold2-fast-2026-05`, `esmfold2-2026-05`) with
  optional `recyclingSteps` / `samplingSteps` / `diffusionSample`.
- `fold`: Nesso-1 affinity support (`modelName: nesso`) — affinity metrics only
  (no CIF/PDB); native protein–ligand jobs and `constraints.webhooks.nesso`
  (`event: on_start`) on structure parents.
- `fold`: `scripts/wait_for_nesso_linked.py` for fold + linked Nesso affinity
  waits; `collect_artifacts.py` exports Nesso webhook affinity JSON.
- Catalog eval harness under `evals/` for re-runnable API baselines (`fold`,
  `md_openmm_calvados`, `md_openmmdl`, `protein_design_boltzgen`) plus fold
  instruction-eval helpers and skill-creator HTML viewer.

### Changed

- `fold`: slimmed `SKILL.md` via progressive disclosure — model catalog table
  (structure vs affinity-only) at the top; payload examples and params moved to
  `references/payload_examples.md` and `references/params_by_model.md`.
- `fold`: OpenAPI/schema docs updated for new model names and Nesso webhook
  fields (`references/jobs.yaml`, `references/schema_summary.md`).

## [1.1.3] - 2026-07-24

### Changed

- `fold`: require downloading into the chat Files panel with
  `collect_artifacts.py … --download-dir "$SANDWALK_SESSION_WORKSPACE/artifacts/fold/<job_id>"`
  (or `download_cif.py --dir …`). Link-only `--json` must not be treated as
  “artifacts saved”; do not mark the save step complete until files exist
  under the session workspace.

## [1.1.2] - 2026-07-24

### Changed

- Sandwalk-first auth + invoke guidance across core FastFold skills (`fold`,
  `protein_design_boltzgen`, `md_openmm_calvados`, `md_openmmdl`, `slack_report`,
  `boltz`): agent instructions use env vars only (`FASTFOLD_API_KEY`,
  `SANDWALK_SESSION_WORKSPACE`, `SANDWALK_SKILLS_DIR`) — no hardcoded
  `~/.sandwalk/...` paths. `.env` / export remain alternatives; ask for a key
  only after a script auth failure. `load_env.py` prefers
  `$SANDWALK_CONFIG_DIR` when set.
- Prefer `~/.sandwalk/config.json` for `FASTFOLD_API_KEY` resolution (legacy `~/.fastfold-cli/config.json` still works).
- Docs and install examples now point at [sandwalk](https://github.com/fastfold-ai/sandwalk) instead of the Fastfold Agent CLI.

## [1.1.1] - 2026-06-22

### Changed

- Made `skills/boltz` runtime-aware: results go to a project-relative output dir
  (`${OUTPUT_DIR:-./outputs}/boltz`) on local agents (Fastfold Agent CLI, Claude Code, Codex, Cursor),
  and to the S3-backed `/workspace` via `scripts/persist.sh` only on hosted sandboxes. Updated
  `SKILL.md` and references (`api.md`, `results.md`, `examples.md`); `persist.sh` is now marked
  hosted-sandbox-only.
- Rewrote `README.md`: clearer positioning, a compute-providers/API-keys inventory
  (`FASTFOLD_API_KEY` for Fastfold Cloud, `BOLTZ_API_KEY` for the Boltz API), `BOLTZ_API_KEY` setup,
  and links to the skills and Agent CLI docs.

## [1.1.0] - 2026-06-22

### Changed
- Reworked `skills/boltz` to drive the official `boltz-api` CLI directly instead of a bundled runner.
  Rewrote `SKILL.md` around a mode→resource table, three guardrails (estimate→confirm before billing;
  persist to the S3-backed `/workspace`; recover from the API without re-submitting), and a raw-CLI cheat-sheet.
- Simplified `skills/boltz/references` (`api.md`, `results.md`, `examples.md`) to use raw `boltz-api` commands.

### Added
- `skills/boltz/scripts/persist.sh`: S3-safe copy of a finished run directory from
  `/tmp/boltz-runs/<slug>` to `/workspace/boltz-artifacts/boltz/<slug>/` (the `/workspace` mount is not
  a full POSIX filesystem, so the CLI cannot download into it directly).

### Removed
- `skills/boltz/scripts/run.py` (the end-to-end runner wrapper). Workflows now use the `boltz-api` CLI
  directly plus `persist.sh`.

## [1.0.6] - 2026-06-22

### Changed

- Generalized `skills/boltz/SKILL.md` CLI bootstrap wording to be runtime-agnostic (no product-specific install references).

## [1.0.5] - 2026-06-22

### Changed

- `skills/boltz/scripts/run.py` now auto-installs `boltz-api` with the official Boltz
  installer (`curl -fsSL https://install.boltz.bio/boltz-api/install.sh | sh`) when
  the CLI is missing, matching Modal sandbox and Fastfold Agent CLI bootstrap behavior.
- Updated `skills/boltz/SKILL.md` and catalog README to require bundled-runner bootstrap
  instead of manual/pip CLI installation.

## [1.0.4] - 2026-06-20

### Added
- Added `skills/boltz/references/examples.md` with 1-2 small, copy-paste examples per Boltz mode (`sab`, protein design/screen, small-molecule design/screen, `adme`, status/recovery/stop), including user prompt phrasing and runnable commands.
- Added Boltz quick example prompts and examples-reference links to the catalog `README.md`.

### Changed
- Upgraded Boltz examples to use real UniProt-backed target sequence fragments (with accession and residue ranges) and known small molecules for auditable quick runs.
- Extended unified Boltz runner with `status --action stop` support for design/screen jobs.
- Simplified `skills/boltz/references/api.md` to focus on API contract/mapping (removed non-contract launch/report links).

## [1.0.3] - 2026-06-20

### Changed
- Updated `skills/boltz/SKILL.md` authentication guidance to be runtime-agnostic: accepts env injection or local `.env`/shell env usage for `BOLTZ_API_KEY`, with Fastfold Cloud setup as an optional path.

## [1.0.2] - 2026-06-20

### Added
- New unified skill: `boltz` for direct Boltz API workflows (structure-and-binding, protein/small-molecule design and screen, ADME, status/recovery) with one end-to-end runner.

### Changed
- Standardized Boltz skill runtime behavior for deterministic execution on Modal sandboxes: tmp-first downloads/checkpoints (`/tmp/boltz-runs`) with persistence mirror to `/workspace/boltz-artifacts/boltz/<run_dir_name>/`.
- Added first-party Boltz API endpoint reference mapping and updated skill guidance for `BOLTZ_API_KEY` setup + sandbox restart flow.

## [1.0.1] - 2026-06-18

### Added
- New skill: `diagrams_mermaid` for on-demand and proactive Mermaid diagram generation, including workflow templates for computational biology pipelines.

## [1.0.0] - 2026-06-18

### Added
- Initial versioned release of the Fastfold AI Skills catalog.
- Skills: `fold`, `protein_design_boltzgen`, `md_openmm_calvados`, `md_openmmdl`, `slack_report`.

[Unreleased]: https://github.com/fastfold-ai/skills/compare/v1.1.4...HEAD
[1.1.4]: https://github.com/fastfold-ai/skills/releases/tag/v1.1.4
[1.1.3]: https://github.com/fastfold-ai/skills/releases/tag/v1.1.3
[1.1.2]: https://github.com/fastfold-ai/skills/releases/tag/v1.1.2
[1.1.1]: https://github.com/fastfold-ai/skills/releases/tag/v1.1.1
[1.1.0]: https://github.com/fastfold-ai/skills/releases/tag/v1.1.0
[1.0.6]: https://github.com/fastfold-ai/skills/releases/tag/v1.0.6
[1.0.5]: https://github.com/fastfold-ai/skills/releases/tag/v1.0.5
[1.0.4]: https://github.com/fastfold-ai/skills/releases/tag/v1.0.4
[1.0.3]: https://github.com/fastfold-ai/skills/releases/tag/v1.0.3
[1.0.2]: https://github.com/fastfold-ai/skills/releases/tag/v1.0.2
[1.0.1]: https://github.com/fastfold-ai/skills/releases/tag/v1.0.1
[1.0.0]: https://github.com/fastfold-ai/skills/releases/tag/v1.0.0
