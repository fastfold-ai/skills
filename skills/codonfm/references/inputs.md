# CodonFM-5B inputs and results

Workflow name: `codonfm_v1`. Model: CodonFM-5B (NVIDIA), a codon language model. Runs on GPU.

Limits: **2,046 codons** per sequence, **64 sequences** and **2,000 variants** per run.

## workflow_input

| Field | Type | Notes |
|---|---|---|
| `sequence` | string | The coding sequence. DNA or RNA letters; `U` is read as `T`. Length must be a multiple of 3. Variants and the scan apply to this sequence. |
| `sequences` | list | More encodings to rank: `["ATG…", …]` or `[{"name": "Recoded", "sequence": "ATG…"}, …]`. |
| `variants` | list | `[{"codon_position": 0-based int, "alt_codon": "GAG", "ref_codon": "GAA"}]`. `ref_codon` is optional and is checked against the sequence when given. |
| `codon_position`, `ref_codon`, `alt_codon` | int, string, string | The original single-variant form. Still accepted; equivalent to one entry in `variants`. |
| `scan` | `"all"`, `true`, or a list of 0-based positions | Score all 64 codons at those positions. |
| `return_embeddings` | bool | Publish `embeddings.csv`, one 4,096-number row per sequence. |

Everything except a sequence is optional. A run with only `sequence` still reports that
sequence's mean log-likelihood.

```json
{
  "name": "Insulin: variants, codon scan, recoding",
  "workflow_name": "codonfm_v1",
  "workflow_input": {
    "sequence": "ATGGCCCTGTGGATGCGCCTC…TAG",
    "variants": [
      { "codon_position": 30, "ref_codon": "TGC", "alt_codon": "CAT" },
      { "codon_position": 46, "alt_codon": "TTA" }
    ],
    "scan": "all",
    "sequences": [{ "name": "Insulin, recoded", "sequence": "ATGGCCCTGTGGATGCGCCTA…TAG" }],
    "return_embeddings": true
  }
}
```

**Positions are 0-based.** Codon 1 in the dashboard is `codon_position: 0`.

## Result

`tasks[0].result_raw_json.result`:

```json
{
  "variants": [
    {
      "codon_position": 30,
      "ref_codon": "TGC", "alt_codon": "CAT",
      "ref_aa": "C", "alt_aa": "H",
      "kind": "missense",
      "ref_logprob": -0.21, "alt_logprob": -15.53,
      "score": 15.319
    }
  ],
  "variant_score": 15.319,
  "scan": {
    "file": "site_scores.csv",
    "sites": [
      {
        "codon_position": 32,
        "ref_codon": "TCA", "aa": "S",
        "ref_logprob": -6.1,
        "top_codon": "TCC", "top_aa": "S", "top_logprob": -0.6,
        "synonymous": [{ "codon": "TCC", "score": -5.515 }]
      }
    ]
  },
  "sequences": [
    { "name": "sequence", "codons": 111, "protein": "MALWMRLL…", "mean_log_likelihood": -0.270 },
    { "name": "Insulin, recoded", "codons": 111, "protein": "MALWMRLL…", "mean_log_likelihood": -0.359 }
  ],
  "embed_shape": [2, 4096],
  "embeddings_file": "embeddings.csv"
}
```

- `score` = `ref_logprob - alt_logprob`. **Positive favours the original codon**, negative favours
  the replacement.
- `kind` is `synonymous`, `missense`, `nonsense` or `stop_lost`.
- In `scan.sites[].synonymous`, a **negative** score means the model prefers that synonymous codon
  over the one in your sequence — a codon-optimization candidate.
- `variant_score` repeats the first variant's score, for runs written against the older
  single-variant shape.
- `mean_log_likelihood` is comparable **between encodings of the same protein**, not across
  different proteins.

Artifacts on the task: `result.json`, `input.json`, plus `site_scores.csv` (one row per scanned
position, all 64 codon log-probabilities) and `embeddings.csv` when asked for.

## Raw API

```bash
BASE=https://api.fastfold.ai

curl -sS -X POST "$BASE/v1/workflows" \
  -H "X-API-Key: $FASTFOLD_API_KEY" -H "Content-Type: application/json" \
  -d '{"name":"CodonFM","workflow_name":"codonfm_v1","workflow_input":{"sequence":"ATGGAATTTTAA","variants":[{"codon_position":1,"alt_codon":"GAG"}],"scan":"all"}}'

curl -sS "$BASE/v1/workflows/<workflow_id>" -H "X-API-Key: $FASTFOLD_API_KEY"
curl -sS "$BASE/v1/workflows/logs/<workflow_id>" -H "X-API-Key: $FASTFOLD_API_KEY"
```

Poll until `status` is `COMPLETED`, `FAILED` or `STOPPED`. The result is written a few seconds
after the status turns `COMPLETED`.

## Genetic code notes

- `ATG` (methionine) and `TGG` (tryptophan) have no synonymous alternative, so there is nothing to
  swap at those positions.
- Scoring a change to a stop codon (`TAA`, `TAG`, `TGA`) is allowed and comes back as `nonsense`.
