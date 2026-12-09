# ADMET-AI inputs and results

Workflow name: `admet_v1`. Model: ADMET-AI (Greenstone Biosciences), 41 Therapeutics Data Commons
endpoints. Runs on CPU in a few seconds.

## workflow_input

| Field | Type | Notes |
|---|---|---|
| `smiles` | list of strings, or one newline-separated string | Required. One entry per molecule. |
| `names` | list of strings | Optional labels, positional against `smiles`. Blank entries are allowed. |

```json
{
  "name": "Aspirin and paracetamol",
  "workflow_name": "admet_v1",
  "workflow_input": {
    "smiles": ["CC(=O)Oc1ccccc1C(=O)O", "CC(=O)Nc1ccc(O)cc1"],
    "names": ["Aspirin", "Paracetamol"]
  }
}
```

## Result

`tasks[0].result_raw_json.result.rows` is one object per molecule:

```json
{
  "rows": [
    {
      "smiles": "CC(=O)Oc1ccccc1C(=O)O",
      "name": "Aspirin",
      "molecular_weight": 180.159,
      "logP": 1.31,
      "QED": 0.55,
      "hydrogen_bond_acceptors": 3,
      "hydrogen_bond_donors": 1,
      "Lipinski": 4,
      "stereo_centers": 0,
      "tpsa": 63.6,
      "hERG": 0.08,
      "hERG_drugbank_approved_percentile": 12.4
    }
  ]
}
```

Artifacts on the task: `result.json`, `input.json`. The dashboard also offers the table as CSV.

### Reading the numbers

- **Physicochemical**: `molecular_weight`, `logP`, `QED` (0 to 1, drug-likeness), `tpsa` (Å²),
  `hydrogen_bond_donors` / `acceptors`, `Lipinski` (rules passed, 0 to 4), `stereo_centers`.
- **Classification endpoints** are probabilities from 0 to 1 that the label is positive, for
  example `hERG`, `BBB_Martins`, `CYP2D6_Veith`, `AMES`, `DILI`, `ClinTox`, `Bioavailability_Ma`,
  `HIA_Hou`, `Pgp_Broccatelli`.
- **Regression endpoints** are in their own units, for example `Solubility_AqSolDB` (log mol/L),
  `Lipophilicity_AstraZeneca` (logD), `Clearance_Hepatocyte_AZ` (µL/min/10⁶ cells),
  `Half_Life_Obach` (hours), `LD50_Zhu` (log(1/(mol/kg))), `Caco2_Wang` (log cm/s),
  `PPBR_AZ` (percent bound), `VDss_Lombardo` (L/kg).
- Every endpoint has a `<endpoint>_drugbank_approved_percentile`: where this molecule sits among
  approved drugs. Read the direction per endpoint — high toxicity percentile is bad, high
  solubility percentile is good.

The endpoint set is whatever ADMET-AI ships; read the row keys rather than assuming a fixed list.

## Raw API

```bash
BASE=https://api.fastfold.ai

# create
curl -sS -X POST "$BASE/v1/workflows" \
  -H "X-API-Key: $FASTFOLD_API_KEY" -H "Content-Type: application/json" \
  -d '{"name":"ADMET","workflow_name":"admet_v1","workflow_input":{"smiles":["CC(=O)Oc1ccccc1C(=O)O"],"names":["Aspirin"]}}'

# poll
curl -sS "$BASE/v1/workflows/<workflow_id>" -H "X-API-Key: $FASTFOLD_API_KEY"

# logs
curl -sS "$BASE/v1/workflows/logs/<workflow_id>" -H "X-API-Key: $FASTFOLD_API_KEY"

# replay a finished run
curl -sS -X POST "$BASE/v1/workflows/<workflow_id>/rerun" -H "X-API-Key: $FASTFOLD_API_KEY"
```

Poll until `status` is `COMPLETED`, `FAILED` or `STOPPED`. The result is written a few seconds
after the status turns `COMPLETED`.
