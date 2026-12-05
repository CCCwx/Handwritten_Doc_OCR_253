# Shadow study figures and data

The [module report](../README.md) describes ten PNG figures. The `data/` directory contains frozen parameters, per-input measurements for tuning and test, input metadata and SHA-256 identifiers. The camera and phone cohorts use separate frozen configurations. Physical pages are the independent units.

| Files in `data/` | Contents |
|---|---|
| `pilot-test.json`, `extension-test.json` | Held-out per-method, per-input scores |
| `pilot-tuning.json`, `extension-tuning.json` | Tuning scores |
| `pilot-frozen.json`, `extension-frozen.json` | Selected configurations and selection records |
| `pilot-inputs.json`, `extension-inputs.json` | Real and synthetic inputs, splits, boxes and condition metadata |
| `report-statistics.json` | Aggregate counts and case selection |
| `source-manifest.json` | SHA-256 identifiers for the source records |

```shell
python -m shadow_removal.build_readme_report --charts-only
```

This reads saved JSON and rebuilds figures 1–6 without model inference. Omit `--charts-only` to rebuild figures 7–10 from restored images in the two historical run directories. `--refresh-snapshots` refreshes the portable data from those directories. The photographed cases were chosen after testing using the largest gain or loss in fixed-window character errors relative to the input.
