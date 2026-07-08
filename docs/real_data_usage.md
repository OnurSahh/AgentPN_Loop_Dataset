# Real Data Usage

Real public datasets anchor **event patterns only** — timing, intensity,
severity mix, alert-class frequency. Everything private-network-specific
(slices, devices, edge nodes, UPFs, policies, expected actions, scoring
labels, rollback checkpoints) is deterministic synthetic generation
(seed 42). This is unchanged from the original dataset build; see
`reports/final_dataset_report.md` for the full construction history.

| Vertical | Episodes | Real anchor | License |
|---|---|---|---|
| Healthcare | 15 | NYC EMS Incident Dispatch | NYC Open Data terms |
| SmartFactory | 15 | UCI SECOM | CC BY 4.0 |
| WarehouseLogistics | 14 | NYC DOT Traffic Speeds | NYC Open Data terms |
| OilGas | 14 | **synthetic-only** (PHMSA bot-gated; documented) | — |
| AirportPort | 14 | SFO Air Traffic Passenger Statistics | PDDL |
| DataCenter | 14 | Azure LLM Inference Trace | CC BY 4.0 |
| UniversityCampus | 14 | Melbourne Pedestrian Counts | CC BY 4.0 |
| *(cross-vertical)* | — | CISA KEV catalog (security alert classes) | US Gov public feed |

**No raw rows are redistributed.** Only non-invertible aggregates ship in
`data/provenance/processed_anchors.json` (normalized hourly/monthly
profiles, distribution shares, percentiles). Full per-source citations,
license terms, and redistribution status: `data/provenance/real_data_sources.json`.
Search/exclusion log: `data/provenance/dataset_search_log.md`. License
audit: `data/provenance/license_audit.md`. Per-episode transformation
mapping: `data/provenance/transformation_log.jsonl`.

**Honest claim:** AgentPN-Loop uses public real-world operational signals
to seed deterministic private-network management episodes. It is **not**
real private-5G control-plane telemetry, and it does **not** simulate 5G
radio-layer (PHY/MAC) behavior.

To regenerate the aggregate anchors from scratch (not required — the
shipped `processed_anchors.json` is the frozen reference used to build
v1.0.0/v1.1.0):

```bash
python scripts/build/find_datasets.py
python scripts/build/download_sources.py
python scripts/build/process_real_data.py
python scripts/build/generate_episodes.py   # regenerates episodes_public.jsonl
                                             # and hidden_ground_truth.jsonl
```

`scripts/build/` is one-time dataset-construction tooling, kept separate
from the five researcher-facing scripts in `scripts/` so it doesn't need to
be touched to run or score an agent.
