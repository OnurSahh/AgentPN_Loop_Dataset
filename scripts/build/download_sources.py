#!/usr/bin/env python3
"""Download the real public data sources that anchor AgentPN-Loop episodes.

Raw files are stored OUTSIDE the dataset folder (in ../raw_data by default)
because raw data is NOT redistributed with this benchmark. Only transformed
aggregate features (data/provenance/processed_anchors.json) are shipped.

Usage:
    python scripts/download_sources.py [--out ../raw_data]
"""
import argparse
import json
import os
import sys
import urllib.request

SOURCES = {
    "nyc_ems_incident_dispatch": {
        "url": ("https://data.cityofnewyork.us/resource/76xm-jjuj.json"
                "?$limit=8000&$order=incident_datetime%20DESC"),
        "file": "ems_full.json",
    },
    "sfo_air_traffic_passenger_stats": {
        "url": "https://data.sfgov.org/resource/rkru-6vcg.json?$limit=8000",
        "file": "sfo_full.json",
    },
    "nyc_dot_traffic_speeds": {
        "url": "https://data.cityofnewyork.us/resource/i4gi-tjb9.json?$limit=6000",
        "file": "traffic_full.json",
    },
    "cisa_kev_catalog": {
        "url": ("https://www.cisa.gov/sites/default/files/feeds/"
                "known_exploited_vulnerabilities.json"),
        "file": "cisa_kev.json",
    },
    "uci_secom": {
        "url": "https://archive.ics.uci.edu/static/public/179/secom.zip",
        "file": "secom.zip",
    },
    "azure_llm_inference_trace": {
        "url": ("https://raw.githubusercontent.com/Azure/AzurePublicDataset/"
                "master/data/AzureLLMInferenceTrace_conv.csv"),
        "file": "azure_llm.csv",
    },
}

MELB_BASE = ("https://data.melbourne.vic.gov.au/api/explore/v2.1/catalog/datasets/"
             "pedestrian-counting-system-monthly-counts-per-hour/records"
             "?limit=100&order_by=id&offset={offset}")


def fetch(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "AgentPN-Loop-Dataset/1.0"})
    with urllib.request.urlopen(req, timeout=180) as r, open(dest, "wb") as f:
        f.write(r.read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "..", "..", "raw_data"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    for sid, spec in SOURCES.items():
        dest = os.path.join(args.out, spec["file"])
        print(f"[download] {sid} -> {dest}")
        fetch(spec["url"], dest)

    # Melbourne pedestrian counts: API pages at 100 rows; fetch 30 pages.
    recs = []
    for i in range(30):
        tmp = os.path.join(args.out, "_melb_page.json")
        fetch(MELB_BASE.format(offset=i * 100), tmp)
        with open(tmp, encoding="utf-8") as f:
            recs.extend(json.load(f).get("results", []))
    os.remove(tmp)
    with open(os.path.join(args.out, "melb_full.json"), "w") as f:
        json.dump(recs, f)
    print(f"[download] melbourne_pedestrian_counts -> {len(recs)} records")

    # Unzip SECOM
    import zipfile
    zipfile.ZipFile(os.path.join(args.out, "secom.zip")).extractall(
        os.path.join(args.out, "secom"))
    print("[download] done")


if __name__ == "__main__":
    sys.exit(main())
