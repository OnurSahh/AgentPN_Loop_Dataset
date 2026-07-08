# AgentPN-Loop Dataset — Real-Data Search Log

Search performed 2026-07-02 by the dataset construction pipeline. Every
candidate was probed by actually downloading (or attempting to download) the
data; nothing below is claimed from memory alone. `scripts/find_datasets.py`
replays these probes.

## Included sources (7)

| Source | Domain | License | Probe result |
|---|---|---|---|
| NYC EMS Incident Dispatch (76xm-jjuj) | Healthcare/EMS | NYC Open Data terms | OK — 8,000 rows sampled via Socrata API |
| SFO Air Traffic Passenger Statistics (rkru-6vcg) | Airport/Port | PDDL | OK — 8,000 rows sampled |
| NYC DOT Traffic Speeds NBE (i4gi-tjb9) | Transport congestion → Warehouse Logistics | NYC Open Data terms | OK — 6,000 rows sampled |
| CISA Known Exploited Vulnerabilities catalog | Cybersecurity (cross-vertical) | U.S. Gov public feed | OK — full catalog v2026.07.01 (1,631 CVEs) |
| UCI SECOM | Smart Factory | CC BY 4.0 | OK — full zip (1,567 lots) |
| Azure LLM Inference Trace 2023 (conv) | Data Center | CC BY 4.0 | OK — full CSV (19,366 requests) |
| Melbourne Pedestrian Counting System | University Campus | CC BY 4.0 | OK — 3,003 rows paginated |

## Excluded candidates and reasons

| Candidate | Domain | Reason for exclusion |
|---|---|---|
| PHMSA pipeline incident flagged files | Oil & Gas | Direct downloads are bot-gated (Akamai 403 / HTML interstitial); could not verify or retrieve programmatically. Domain kept as **synthetic-only**, clearly labeled. |
| DOE OE-417 electric emergency incidents | Energy | Download endpoint timed out repeatedly; not verifiable in-pipeline. |
| NEMSIS public EMS data | Healthcare | Requires a data-request process (no direct programmatic access); NYC EMS dispatch used instead. |
| SWaT / WADI (iTrust, SUTD) | Industrial control | Access requires signed request form; license does not permit unattended redistribution. |
| CICIDS 2017/2018 | Cybersecurity | Very large downloads with registration friction; CISA KEV chosen as a lighter, authoritative anchor for alert-class frequencies. |
| CRAWDAD wireless traces | Campus | Registration wall (IEEE DataPort); Melbourne pedestrian counts used as an openly licensed footfall proxy. |
| Alibaba/Google cluster traces | Data Center | Multi-GB downloads unnecessary given the Azure LLM trace covers the workload-spike anchor need at ~2 MB. |
| Kaggle mirrors of the above | various | Provenance unclear relative to primary sources; primary sources preferred. |

## Reliability notes

- All included sources are official government portals, a university ML
  repository, or a first-party vendor research dataset.
- All were accessed programmatically on 2026-07-02; sample sizes recorded in
  `real_data_sources.json`.
- Raw rows are **not** redistributed. Only aggregate features
  (`processed_anchors.json`) ship with the benchmark.

## Missing-data problems

- No suitably licensed, programmatically verifiable public incident feed was
  found for Oil & Gas within this pipeline's constraints. The 14 OilGas
  episodes are fully synthetic and are labeled `anchor_type: synthetic_only`
  in the public file.
