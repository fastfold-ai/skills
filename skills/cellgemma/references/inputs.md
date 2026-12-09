# CellGemma inputs and results

Base URL: `https://api.fastfold.ai`. Auth: `X-API-Key: $FASTFOLD_API_KEY`
(or `Authorization: Bearer $FASTFOLD_API_KEY`).

## Create a run

`POST /v1/workflows`

```json
{
  "name": "CellGemma IFNG on K562",
  "workflow_name": "cellgemma_v1",
  "workflow_input": {
    "intervention": "cytokine",
    "gene": "IFNG",
    "dataset": "k562",
    "cell_index": 0,
    "use_expression_decoder": true,
    "decoder": "k562",
    "temperature": 0
  }
}
```

Response: `{ "workflow_id": "...", "status": "QUEUED", ... }`.

## `workflow_input` fields

| Field | Type | Notes |
|---|---|---|
| `intervention` | string | `small_molecule`, `crispr`, `cytokine` or `clinical` |
| `drug_name` | string | Required for `small_molecule` |
| `smiles` | string | Required for `small_molecule` |
| `concentration` | string | `small_molecule`, for example `0.05 uM` |
| `gene` | string | Required for `crispr` (gene knocked down) and `cytokine` (cytokine gene) |
| `treatment` | string | Required for `clinical` |
| `dataset` | string | Bundled control cells: `tahoe` or `k562` |
| `cell_index` | integer | Which bundled control cell, 0 to 99 (default 0) |
| `source_genes` | string[] | Your own control cell: gene symbols. Replaces `dataset` |
| `source_expression` | number[] | One expression value per gene in `source_genes` |
| `use_expression_decoder` | boolean | `true` to get predicted expression values |
| `decoder` | string | See the list below |
| `temperature` | number | 0 to 2. `0` is greedy and repeatable |
| `max_new_tokens` | integer | 1 to 8192 (default 4096) |
| `seed` | integer | Used when `temperature` is above 0 |

### ExpressionDecoders

Pick the one trained on the assay the control cell comes from:

`tahoe`, `l1000`, `emeraldbay`, `sciplex`, `k562`, `hepg2`, `jurkat`, `rpe1`, `vcc`, `norman`,
`parse`, `dong`, `tisch`

For the bundled datasets use the decoder with the same name (`tahoe` → `tahoe`, `k562` → `k562`).

## More examples

Small molecule:

```json
{
  "intervention": "small_molecule",
  "drug_name": "Trametinib",
  "smiles": "CC1=C2C(=C(N(C1=O)C)NC3=C(C=C(C=C3)I)F)C(=O)N(C(=O)N2C4=CC(=CC=C4)NC(=O)C)C5CC5",
  "concentration": "0.05 uM",
  "dataset": "tahoe",
  "cell_index": 0,
  "use_expression_decoder": true,
  "decoder": "tahoe",
  "temperature": 0
}
```

CRISPR knockdown:

```json
{
  "intervention": "crispr",
  "gene": "TP53",
  "dataset": "k562",
  "cell_index": 0,
  "use_expression_decoder": true,
  "decoder": "k562",
  "temperature": 0
}
```

Your own control cell:

```json
{
  "intervention": "crispr",
  "gene": "TP53",
  "source_genes": ["ACTB", "GAPDH", "TP53"],
  "source_expression": [5.21, 4.87, 1.02],
  "use_expression_decoder": true,
  "decoder": "k562",
  "temperature": 0
}
```

## Status and result

`GET /v1/workflows/{workflow_id}` until `status` is `COMPLETED`, `FAILED` or `STOPPED`.

The status can turn `COMPLETED` a few seconds before the result is saved. If
`tasks[0].result_raw_json.result` is empty, read the run again.

`tasks[0].result_raw_json`:

| Key | Content |
|---|---|
| `result.text` | Raw model output |
| `result.up`, `result.down` | Ranked gene lists, each gene once |
| `result.expression.genes` | With a decoder: rows of `gene`, `direction`, `rank`, `control`, `baseline`, `predicted`, `change` |
| `artifacts` | `path`, `sizeBytes`, `url` for `result.json`, `input.json`, and with a decoder `predicted_expression.csv` |
| `input` | The `workflow_input` that ran |
| `log_excerpt` | Tail of the job log |

All expression values are log1p-normalized. `change` is `predicted - control`. `baseline` is the
control shifted by the dataset-wide mean response; `direction` and `rank` are relative to that
baseline, so they can disagree with the sign of `change`.

## Other calls

- Logs: `GET /v1/workflows/logs/{workflow_id}`
- Replay: `POST /v1/workflows/{workflow_id}/rerun`
- Share: `PATCH /v1/workflows/{workflow_id}/public` with `{"isPublic": true}`
- Dashboard: `https://cloud.fastfold.ai/cellgemma/results/{workflow_id}`
