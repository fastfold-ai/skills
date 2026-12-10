# Fastfold AI Skills

Open skills where computational scientists and AI agents work together, with well-tested integrations.

[![skills.sh](https://skills.sh/b/fastfold-ai/skills)](https://www.skills.sh/fastfold-ai/skills)

> Run them anywhere. Locally with [sandwalk](https://github.com/fastfold-ai/sandwalk) on your own compute, or in the [Fastfold Cloud Agent](https://fastfold.ai/agents/skills), where they run in [Modal](https://modal.com/) sandboxes with a persistent filesystem workspace.

Built on the open [Agent Skills](https://www.skills.sh/) ecosystem from Vercel, so they work in any compatible agent: Claude Code, Cursor, Codex, GitHub Copilot, Gemini, sandwalk, and [many more](https://www.skills.sh/).

## Set up with one prompt

Paste this into Claude Code, Cursor, Codex or another agent:

```
Set up Fastfold for me. Fetch https://fastfold.ai/get-started.md and follow it.
```

The agent connects your Fastfold account (you approve once in the browser), installs these
skills, and adds the Fastfold MCP server (`https://mcp.fastfold.ai`). No API key to copy.

## Install

Install all skills with the open [Skills CLI](https://www.skills.sh/) (Node/`npx`), which works across every supported agent:

```bash
npx skills add fastfold-ai/skills
```

Or with [sandwalk](https://github.com/fastfold-ai/sandwalk) (native, no Node required):

```bash
sandwalk skills add fastfold-ai/skills                      # all skills
sandwalk skills add fastfold-ai/skills@skills/fold          # a single skill
```

These are the same catalog skills used by sandwalk. See:
- [sandwalk](https://github.com/fastfold-ai/sandwalk)
- Skills registry: [skills.sh/fastfold-ai/skills](https://www.skills.sh/fastfold-ai/skills)

## Usage

Once installed, the agent uses a skill when the task matches its description and “Use when” triggers.

**Example:**

With `.env` set up (or the key exported), run scripts without passing the key each time. Your agent can help you set this up. See [Setting your API keys](#setting-your-api-keys) below. 


Just Ask:

```
Use Boltz-2 in Fastfold with affinity property to the ligand. Fold this protein: PQITLWQRPLVTIKIGGQLKEALLDTGADDTVLEEMSLPGRWKPKMIGGIGGFIKVRQYDQILIEICGHKAIGTVLVGPTPVNIIGRNLLTQIGCTLNF and this ligand: CC1CN(CC(C1)NC(=O)C2=CC=CC=C2N)C(=O)NC(C)(C)C
```


## Compute providers & API keys

These skills run against two compute providers. Set the key for whichever skills you use (a local `.env` is easiest), then see [Setting your API keys](#setting-your-api-keys).

| Provider | API key | Used by | Get a key |
|---|---|---|---|
| Fastfold Cloud (Jobs & Workflows API) | `FASTFOLD_API_KEY` | `fold`, `protein_design_boltzgen`, `md_openmm_calvados`, `md_openmmdl`, `bioemu2`, `admet`, `codonfm`, `cellgemma`, `slack_report` | [fastfold.ai/api-keys](https://fastfold.ai/api-keys) |
| Boltz API | `BOLTZ_API_KEY` | `boltz` | [Boltz Console](https://api.boltz.bio/console), or enable the [Fastfold Boltz provider](https://fastfold.ai/integrations/providers?provider=boltz) |

## Available Skills

Skills in this repo live in the **`skills/`** folder.

| Skill | Primary use |
|---|---|
| `boltz` | Direct Boltz API workflows (SAB, protein/small-molecule design/screen, ADME, status/recovery) |
| `fold` | FastFold Jobs API submission, waiting, and result retrieval |
| `protein_design_boltzgen` | BoltzGen protein design workflow orchestration |
| `md_openmm_calvados` | CALVADOS + OpenMM molecular dynamics workflows |
| `md_openmmdl` | OpenMMDL protein-ligand molecular dynamics workflows |
| `bioemu2` | BioEmu2 equilibrium ensembles: how flexible a protein is, with RMSD, Rg and RMSF |
| `admet` | ADMET-AI: 41 TDC ADMET endpoints for one molecule or a series |
| `codonfm` | CodonFM-5B codon variants, codon scan for optimization, and encoding likelihood |
| `cellgemma` | CellGemma gene-expression response to a drug, CRISPR knockdown, or cytokine |
| `slack_report` | Post markdown reports to Slack and save library copies |
| `diagrams_mermaid` | Generate Mermaid diagrams for complex workflows and pipeline explanations |

Install a single skill with `sandwalk skills add fastfold-ai/skills@skills/<skill>` (or `npx skills add fastfold-ai/skills`).

### boltz

Drives the official `boltz-api` CLI directly for:

- structure-and-binding
- protein design and protein library screen
- small-molecule design and library screen
- ADME
- status / retrieve / list / recovery flows

**Use when:**
- The user explicitly wants direct Boltz API execution (`boltz-api` flows)
- You need an estimate -> confirm -> submit -> wait/download flow
- You need run recovery and durable artifact persistence

**Key runtime behavior:**
- Always estimates cost and waits for a fresh explicit approval before every billable submit — including in auto-accept / bypass modes, where the skill is the only cost gate
- Installs `boltz-api` via the official Boltz installer when missing (`curl -fsSL https://install.boltz.bio/boltz-api/install.sh | sh`; PowerShell `irm https://install.boltz.bio/boltz-api/install.ps1 | iex`)
- Downloads into `/tmp/boltz-runs/<slug>` (the `/workspace` mount is S3-backed, not POSIX), then persists with `scripts/persist.sh`
- Recovers from the API by `idempotency_key` instead of re-submitting a billable job
- Proposes campaign sizing tiers for de novo design (20k / 50k / 100k) instead of the 10-design floor, and offers a target-exploration scouting pass for new targets
- Carries the payload gotchas that cause opaque `400 VALIDATION_ERROR`s: `value`/`chain_ids` entity shape, 0-based residue indices, flat `binding` block, `@yaml://` / `@data://` input forms

**Scripts:**
- `persist.sh` – S3-safe copy of a finished run directory from `/tmp/boltz-runs/<slug>` to `/workspace/boltz-artifacts/boltz/<slug>/`

**Example prompts (small runnable examples):**
- "Run a simple ROR1-style Boltz-2 structure-and-binding smoke test with aspirin; estimate first, then execute."
- "Run a minimal AMBP-style protein design job with 10 proteins and return top metrics/artifact paths."
- "Screen aspirin, ibuprofen, and caffeine against a PknB-style target with small-molecule library screen and summarize top hits."
- "Run ADME quick triage for aspirin, ibuprofen, phenol, and caffeine."
- "Recover my earlier Boltz job by idempotency key, re-download results, and persist them to workspace."

Reference examples:
- [skills/boltz/references/examples.md](https://github.com/fastfold-ai/skills/blob/main/skills/boltz/references/examples.md)
- [skills/boltz/references/api.md](https://github.com/fastfold-ai/skills/blob/main/skills/boltz/references/api.md) — per-mode payload schemas and raw HTTP endpoints
- [skills/boltz/references/results.md](https://github.com/fastfold-ai/skills/blob/main/skills/boltz/references/results.md) — run layout, ranking, persistence and recovery
- [skills/boltz/references/target_exploration.md](https://github.com/fastfold-ai/skills/blob/main/skills/boltz/references/target_exploration.md) — pre-design scouting pass

**Requires:** `BOLTZ_API_KEY` in the sandbox/runtime environment (device-code login via `boltz-api auth login --device-code` also works on interactive machines).
If missing, configure provider access at [Fastfold Boltz Provider](https://fastfold.ai/integrations/providers?provider=boltz), create/get a key at [Boltz Console](https://api.boltz.bio/console), and restart the sandbox.

### fold

Submits and manages FastFold protein folding jobs via the Jobs API across Boltz-2, OpenFold 3, Chai-1, IntelliFold, Mol-1, SimpleFold 2, ESMFold2, Nesso-1, AlphaFold2 and SimpleFold. Covers authentication, creating jobs, polling for completion, and fetching CIF/PDB URLs, metrics, and 3D viewer links.

**Use when:**
- Folding a protein sequence with FastFold (API or scripts)
- Mentioning FastFold API, fold job, CIF/PDB results, or viewer link
- Scripting: create job → wait for completion → download results / metrics / viewer URL

**Features:**
- Create Job (POST `/v1/jobs`) with sequences and params; optional constraints, library `from` ID
- Wait for completion with configurable polling and timeout
- Fetch results (JSON or summary), download CIF(s), get 3D viewer link
- Self-contained OpenAPI schema in `references/jobs.yaml`

**Scripts:**
- `wait_for_completion.py` – poll until COMPLETED/FAILED/STOPPED
- `fetch_results.py` – get job results summary (or `--json` for raw output)
- `download_cif.py` – download CIF file(s) for completed jobs
- `get_viewer_link.py` – print Mol* viewer URL: `https://fastfold.ai/mol/new?from=jobs&job_id=<id>`

**Requires:** `FASTFOLD_API_KEY` from `.env` or environment. Agent will ask the user to set it locally before continuing if missing.

### protein_design_boltzgen

BoltzGen protein design workflow automation (draft -> upsert -> execute -> ranked candidates).

**Use when:**
- Running BoltzGen design workflows from presets or custom specs
- Asking for example-first setup with bundled workflow examples
- Fetching ranked candidates, metrics, and Mol* links

**Key scripts:**
- `workflow_api.py` – create/upload/build/upsert/execute/wait/results
- `fetch_cif.py` – fetch candidate CIF artifacts

### md_openmm_calvados

CALVADOS + OpenMM workflow automation via the Workflows API (`calvados_openmm_v1`).

**Use when:**
- Running OpenMM simulations from completed fold jobs
- Submitting manual PDB + PAE simulation inputs
- Fetching workflow metrics, artifacts, and extracted frames

### md_openmmdl

OpenMMDL protein-ligand workflow automation via the Workflows API (`openmmdl_v1`).

**Use when:**
- Submitting topology + ligand based MD jobs
- Preparing/executing draft OpenMMDL scripts
- Fetching analysis artifacts and trajectory frames

### bioemu2

BioEmu2 equilibrium ensemble sampling via the Workflows API (`bioemu2_v1`).

**Use when:**
- Asking how flexible a protein is, or which part of it moves
- Wanting several conformations or an ensemble instead of one structure
- Reading RMSD spread, radius of gyration or per-residue RMSF without running a simulation

**Scripts:** `run_bioemu2.py` (PDB entry or your own sequences with CCD/SMILES ligands),
`wait_for_workflow.py`, `fetch_results.py` (metrics tables, structure and trajectory downloads)

Samples are independent draws, not a trajectory: there is no time axis and no rate to read off them.

### admet

ADMET-AI property prediction via the Workflows API (`admet_v1`).

**Use when:**
- Asking whether a molecule is orally available, brain-penetrant, soluble or toxic
- Wanting drug-likeness, Lipinski, logP, clearance, half-life, hERG or CYP numbers
- Comparing several compounds by ADMET profile in one run

**Scripts:** `run_admet.py` (one or many SMILES, or a file), `wait_for_workflow.py`,
`fetch_results.py` (property table, percentile versus approved drugs, CSV)

### codonfm

CodonFM-5B codon language model via the Workflows API (`codonfm_v1`).

**Use when:**
- Scoring a codon change, synonymous or amino-acid-changing
- Codon-optimizing a gene: scan every position for a synonymous codon the model prefers
- Ranking several encodings of the same protein, or exporting codon embeddings

**Scripts:** `run_codonfm.py` (variants, scan, compare, embeddings), `wait_for_workflow.py`,
`fetch_results.py` (variant scores, strongest synonymous swaps, sequence ranking)

### cellgemma

CellGemma perturbation predictions via the Workflows API (`cellgemma_v1`).

**Use when:**
- Asking what a drug, CRISPR knockdown, or cytokine does to a cell's gene expression
- Listing the genes predicted to go up or down, with expression values
- Downloading the full predicted expression profile as CSV

### slack_report

Share markdown reports to Slack and save a copy to Fastfold library.

**Use when:**
- Sharing an agent/session report to a Slack channel
- Posting markdown summaries to team updates
- Saving the same report in library and Slack in one step

**Features:**
- Sends report via `POST /v1/slack/messages/agent-cli-report`
- Uses configured `agent_cli_report` channel in Slack integrations
- Returns friendly guidance when Slack is not configured
- Includes library open link when `library_item_id` is returned

**Scripts:**
- `send_agent_cli_report.py` – send markdown report to Slack report channel and save to library

**Requires:** `FASTFOLD_API_KEY` from environment or `.env`.

### diagrams_mermaid

Generate Mermaid diagrams on demand and proactively for multi-step workflows.

**Use when:**
- User explicitly asks for flowcharts, sequence diagrams, Mermaid output, or architecture maps
- You are explaining complex pipelines with branching/dependencies
- You need visual workflow summaries for computational biology runs (for example BoltzGen, fold -> MD chains)

**Features:**
- Diagram type selection guidance (flowchart, sequence, state, ER)
- Syntax guardrails for reliable Mermaid rendering
- Reusable templates for FastFold and general multi-step workflow explanations

**Requires:** No API key.

## Setting your API keys

The quickest way for Fastfold Cloud is to sign in once: `fastfold-cli login` (from `pip install fastfold-ai`), or `curl -fsSL https://fastfold.ai/connect.py | python3 - login`. The key is saved to `~/.fastfold/credentials.json` and the skills find it there.

Skills also read keys from a **`.env`** file in the project (current directory or any parent), so you don't need to export them in the shell. `FASTFOLD_API_KEY` in the environment or in `.env` takes priority over the saved login. Set only the key(s) for the providers you use (see [Compute providers & API keys](#compute-providers--api-keys)).

**Fastfold Cloud, `FASTFOLD_API_KEY`** (skills: `fold`, `protein_design_boltzgen`, `md_openmm_calvados`, `md_openmmdl`, `bioemu2`, `admet`, `codonfm`, `cellgemma`, `slack_report`)

1. **Copy the template:** `cp skills/fold/references/.env.example .env`
2. **Add your key:** `FASTFOLD_API_KEY=sk-your-actual-key-here`
3. Get a key at [Fastfold API Keys](https://fastfold.ai/api-keys).

**Boltz API, `BOLTZ_API_KEY`** (skill: `boltz`)

1. **Add to the same `.env`:** `BOLTZ_API_KEY=sk-your-boltz-key-here`
2. Create or get a key at the [Boltz Console](https://api.boltz.bio/console), or enable the provider in [Fastfold Cloud](https://fastfold.ai/integrations/providers?provider=boltz).
3. In a hosted sandbox, set it as an environment variable and restart the session so it becomes visible.

**Shell alternative:** `export FASTFOLD_API_KEY="sk-..."` or `export BOLTZ_API_KEY="sk-..."`. Environment variables take precedence over `.env`.

**Do not commit `.env`** (it's in `.gitignore`), and don't paste keys in chat. Keep secrets in local `.env` only.

## License

MIT
