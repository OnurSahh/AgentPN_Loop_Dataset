#!/usr/bin/env python3
"""Probe the candidate real-data sources considered for AgentPN-Loop and
report their current accessibility. This documents (and lets reviewers
replay) the dataset-discovery step recorded in
data/provenance/dataset_search_log.md.

Usage:
    python scripts/find_datasets.py
"""
import json
import urllib.request
import urllib.error

CANDIDATES = [
    # (source_id, probe_url, status_in_benchmark)
    ("nyc_ems_incident_dispatch",
     "https://data.cityofnewyork.us/resource/76xm-jjuj.json?$limit=1",
     "INCLUDED - Healthcare anchor"),
    ("sfo_air_traffic_passenger_stats",
     "https://data.sfgov.org/resource/rkru-6vcg.json?$limit=1",
     "INCLUDED - Airport/Port anchor"),
    ("nyc_dot_traffic_speeds",
     "https://data.cityofnewyork.us/resource/i4gi-tjb9.json?$limit=1",
     "INCLUDED - Warehouse logistics congestion anchor"),
    ("cisa_kev_catalog",
     "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json",
     "INCLUDED - security alert class anchor (cross-vertical)"),
    ("uci_secom",
     "https://archive.ics.uci.edu/static/public/179/secom.zip",
     "INCLUDED - Smart factory anomaly cadence anchor"),
    ("azure_llm_inference_trace",
     "https://raw.githubusercontent.com/Azure/AzurePublicDataset/master/data/AzureLLMInferenceTrace_conv.csv",
     "INCLUDED - Data center workload anchor"),
    ("melbourne_pedestrian_counts",
     "https://data.melbourne.vic.gov.au/api/explore/v2.1/catalog/datasets/pedestrian-counting-system-monthly-counts-per-hour/records?limit=1",
     "INCLUDED - Campus footfall anchor"),
    ("phmsa_pipeline_incidents",
     "https://www.phmsa.dot.gov/sites/phmsa.dot.gov/files/data_statistics/pipeline/PHMSA_Pipeline_Safety_Flagged_Incidents.zip",
     "EXCLUDED - full GET returns 403 (bot-gated; only byte-range probes "
     "succeed), so the file cannot be retrieved in-pipeline; OilGas is "
     "synthetic-only"),
]


def probe(url):
    req = urllib.request.Request(url, method="GET", headers={
        "User-Agent": "AgentPN-Loop-Dataset/1.0", "Range": "bytes=0-256"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            head = r.read(256)
            ct = r.headers.get("Content-Type", "")
            if b"<html" in head.lower() and "zip" in url:
                return "REACHABLE_BUT_HTML_INTERSTITIAL"
            return f"OK ({r.status}, {ct.split(';')[0]})"
    except urllib.error.HTTPError as e:
        return f"HTTP_{e.code}"
    except Exception as e:
        return f"ERROR {type(e).__name__}"


def main():
    results = []
    for sid, url, status in CANDIDATES:
        r = probe(url)
        results.append({"source_id": sid, "url": url,
                        "benchmark_status": status, "probe_result": r})
        print(f"{sid:38s} {r:34s} {status}")
    with open("dataset_probe_results.json", "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
