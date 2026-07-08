# AgentPN-Loop Dataset — License Audit

Audit date: 2026-07-02.

## Redistribution policy

**No raw rows from any external dataset are redistributed with this
benchmark.** The only real-data-derived artifact shipped is
`data/provenance/processed_anchors.json`, which contains aggregate
statistics only:

- normalized hourly/monthly intensity profiles (24- or 12-element arrays),
- distribution shares (severity mix, congestion buckets, alert classes),
- percentiles (request rates, token loads, footfall ratios),
- scalar rates (failure rate, ransomware share).

These aggregates cannot be inverted to recover any individual record,
person, vehicle, device, or incident.

## Per-source audit

| Source | License | Raw redistribution allowed? | What we ship |
|---|---|---|---|
| NYC EMS Incident Dispatch | NYC Open Data terms (free use, attribution encouraged) | Yes, but we do not | Aggregate hourly profile + severity shares |
| SFO Air Traffic Passenger Statistics | PDDL (public domain dedication) | Yes, but we do not | 12-element monthly load index |
| NYC DOT Traffic Speeds | NYC Open Data terms | Yes, but we do not | 4-bucket congestion distribution + median |
| CISA KEV catalog | U.S. Government public feed | Yes, but we do not | Alert-class distribution + ransomware share + vendor category list |
| UCI SECOM | CC BY 4.0 | Yes (with attribution), but we do not | Failure rate + inter-failure gap stats |
| Azure LLM Inference Trace | CC BY 4.0 | Yes (with attribution), but we do not | Request-rate and token-load percentiles |
| Melbourne Pedestrian Counting System | CC BY 4.0 | Yes (with attribution), but we do not | 24-element footfall profile + peak hours |

## Attribution obligations honored

CC BY 4.0 sources (SECOM, Azure trace, Melbourne) and all others are cited
with publisher, URL, and citation strings in `real_data_sources.json` and in
the dataset card.

## Benchmark license

The AgentPN-Loop synthetic episodes, ground truth, schemas, scripts, and
documentation are released under **CC BY 4.0** (see `LICENSE`). Because only
non-invertible aggregates of the upstream sources are included, this license
choice does not conflict with any upstream term identified above.
