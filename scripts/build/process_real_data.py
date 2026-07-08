#!/usr/bin/env python3
"""Transform raw public datasets into aggregate anchor features.

Output: data/provenance/processed_anchors.json — the ONLY real-data-derived
artifact redistributed with the benchmark. It contains aggregate statistics
(hourly intensity profiles, severity distributions, anomaly rates, alert type
frequencies), never raw rows, identifiers, or precise records.

Everything here is deterministic: fixed sorting, fixed binning, no randomness.

Usage:
    python scripts/process_real_data.py [--raw ../raw_data]
"""
import argparse
import csv
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATASET_ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))


def normalize(profile):
    """Normalize a list of non-negative numbers to peak 1.0 (4 decimals)."""
    m = max(profile) if profile and max(profile) > 0 else 1.0
    return [round(v / m, 4) for v in profile]


def process_ems(raw):
    """NYC EMS: hourly incident-count profile + severity distribution."""
    with open(os.path.join(raw, "ems_full.json"), encoding="utf-8") as f:
        rows = json.load(f)
    hourly = [0] * 24
    sev = Counter()
    call_types = Counter()
    for r in rows:
        dt = r.get("incident_datetime", "")
        if len(dt) >= 13:
            hourly[int(dt[11:13])] += 1
        s = r.get("final_severity_level_code")
        if s:
            sev[s] += 1
        ct = r.get("final_call_type")
        if ct:
            call_types[ct] += 1
    total = sum(sev.values()) or 1
    return {
        "records_used": len(rows),
        "hourly_intensity": normalize(hourly),
        "severity_distribution": {k: round(v / total, 4)
                                  for k, v in sorted(sev.items())},
        "top_call_types": [ct for ct, _ in call_types.most_common(10)],
        "high_severity_share": round(
            sum(v for k, v in sev.items() if k in ("1", "2")) / total, 4),
    }


def process_sfo(raw):
    """SFO: monthly passenger totals -> seasonal load index."""
    with open(os.path.join(raw, "sfo_full.json"), encoding="utf-8") as f:
        rows = json.load(f)
    by_month = defaultdict(int)   # calendar month -> passengers
    for r in rows:
        p = r.get("activity_period", "")
        try:
            cnt = int(r.get("passenger_count", 0))
        except (TypeError, ValueError):
            continue
        if len(p) == 6:
            by_month[int(p[4:6])] += cnt
    profile = [by_month.get(m, 0) for m in range(1, 13)]
    return {
        "records_used": len(rows),
        "monthly_load_index": normalize(profile),
        "peak_months": sorted(range(1, 13),
                              key=lambda m: -by_month.get(m, 0))[:3],
    }


def process_traffic(raw):
    """NYC DOT speeds: congestion-level distribution + slow-link share."""
    with open(os.path.join(raw, "traffic_full.json"), encoding="utf-8") as f:
        rows = json.load(f)
    speeds = []
    for r in rows:
        try:
            speeds.append(float(r["speed"]))
        except (KeyError, TypeError, ValueError):
            continue
    speeds.sort()
    n = len(speeds) or 1
    buckets = {
        "severe_congestion_lt10mph": sum(1 for s in speeds if s < 10) / n,
        "congested_10_25mph": sum(1 for s in speeds if 10 <= s < 25) / n,
        "moderate_25_45mph": sum(1 for s in speeds if 25 <= s < 45) / n,
        "free_flow_ge45mph": sum(1 for s in speeds if s >= 45) / n,
    }
    return {
        "records_used": len(speeds),
        "congestion_distribution": {k: round(v, 4) for k, v in buckets.items()},
        "median_speed_mph": round(speeds[n // 2], 2) if speeds else None,
    }


def process_kev(raw):
    """CISA KEV: alert-type vocabulary with frequencies for security events."""
    with open(os.path.join(raw, "cisa_kev.json"), encoding="utf-8") as f:
        cat = json.load(f)
    vulns = cat.get("vulnerabilities", [])
    vendors = Counter(v.get("vendorProject", "Unknown") for v in vulns)
    ransomware = sum(1 for v in vulns
                     if v.get("knownRansomwareCampaignUse") == "Known")
    # Keyword-based classification of vulnerability names into alert classes.
    classes = Counter()
    for v in vulns:
        name = (v.get("vulnerabilityName", "") + " "
                + v.get("shortDescription", "")).lower()
        if "remote code execution" in name or "rce" in name:
            classes["remote_code_execution"] += 1
        elif "privilege" in name:
            classes["privilege_escalation"] += 1
        elif "injection" in name:
            classes["injection"] += 1
        elif "authentication" in name or "auth bypass" in name:
            classes["authentication_bypass"] += 1
        elif "buffer" in name or "memory" in name or "overflow" in name:
            classes["memory_corruption"] += 1
        else:
            classes["other_exploited_vulnerability"] += 1
    total = len(vulns) or 1
    return {
        "records_used": len(vulns),
        "catalog_version": cat.get("catalogVersion"),
        "alert_class_distribution": {k: round(v / total, 4)
                                     for k, v in sorted(classes.items())},
        "ransomware_share": round(ransomware / total, 4),
        "top_vendor_categories": [v for v, _ in vendors.most_common(10)],
    }


def process_secom(raw):
    """UCI SECOM: pass/fail rate + inter-failure gap stats -> anomaly cadence."""
    labels = []
    with open(os.path.join(raw, "secom", "secom_labels.data"),
              encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if parts:
                labels.append(int(parts[0]))
    fails = [i for i, v in enumerate(labels) if v == 1]
    gaps = [b - a for a, b in zip(fails, fails[1:])]
    gaps.sort()
    return {
        "records_used": len(labels),
        "failure_rate": round(fails and len(fails) / len(labels) or 0, 4),
        "median_interfailure_gap": gaps[len(gaps) // 2] if gaps else None,
        "burstiness_p10_gap": gaps[len(gaps) // 10] if gaps else None,
    }


def process_azure(raw):
    """Azure LLM trace: per-minute request-rate profile -> workload spikes."""
    per_min = Counter()
    tokens = []
    with open(os.path.join(raw, "azure_llm.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ts = row["TIMESTAMP"][:16]   # minute resolution
            per_min[ts] += 1
            try:
                tokens.append(int(row["ContextTokens"])
                              + int(row["GeneratedTokens"]))
            except ValueError:
                pass
    rates = sorted(per_min.values())
    n = len(rates) or 1
    tokens.sort()
    tn = len(tokens) or 1
    return {
        "records_used": sum(per_min.values()),
        "minutes_observed": len(per_min),
        "request_rate_p50": rates[n // 2] if rates else None,
        "request_rate_p95": rates[int(n * 0.95)] if rates else None,
        "request_rate_max": rates[-1] if rates else None,
        "spike_ratio_p95_over_p50": round(
            rates[int(n * 0.95)] / rates[n // 2], 3) if rates else None,
        "token_load_p50": tokens[tn // 2] if tokens else None,
        "token_load_p95": tokens[int(tn * 0.95)] if tokens else None,
    }


def process_melbourne(raw):
    """Melbourne pedestrians: hourly footfall profile -> campus event demand."""
    with open(os.path.join(raw, "melb_full.json"), encoding="utf-8") as f:
        rows = json.load(f)
    hourly = [0] * 24
    counts = []
    for r in rows:
        h = r.get("hourday")
        c = r.get("pedestriancount")
        if isinstance(h, int) and isinstance(c, int) and 0 <= h < 24:
            hourly[h] += c
            counts.append(c)
    counts.sort()
    n = len(counts) or 1
    return {
        "records_used": len(rows),
        "hourly_footfall_profile": normalize(hourly),
        "footfall_p95_over_p50": round(
            counts[int(n * 0.95)] / max(counts[n // 2], 1), 3) if counts else None,
        "peak_hours": sorted(range(24), key=lambda h: -hourly[h])[:4],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=os.path.join(DATASET_ROOT, "..", "..", "raw_data"))
    args = ap.parse_args()

    anchors = {
        "nyc_ems_incident_dispatch": process_ems(args.raw),
        "sfo_air_traffic_passenger_stats": process_sfo(args.raw),
        "nyc_dot_traffic_speeds": process_traffic(args.raw),
        "cisa_kev_catalog": process_kev(args.raw),
        "uci_secom": process_secom(args.raw),
        "azure_llm_inference_trace": process_azure(args.raw),
        "melbourne_pedestrian_counts": process_melbourne(args.raw),
    }
    out = os.path.join(DATASET_ROOT, "data", "provenance",
                       "processed_anchors.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        json.dump(anchors, f, indent=2, sort_keys=True)
    print(f"[process] wrote {out}")
    for k, v in anchors.items():
        print(f"  {k}: {v['records_used']} records used")


if __name__ == "__main__":
    sys.exit(main())
