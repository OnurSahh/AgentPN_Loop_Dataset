"""Path constants and JSON/JSONL I/O helpers shared across the package."""
import json
import os

# src/agentpn_loop/io_utils.py -> project root is two levels up.
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                     "..", ".."))

DATA_DIR = os.path.join(ROOT, "data")
PUBLIC_DIR = os.path.join(DATA_DIR, "public")
HIDDEN_DIR = os.path.join(DATA_DIR, "hidden")
PROVENANCE_DIR = os.path.join(DATA_DIR, "provenance")
EXAMPLES_DIR = os.path.join(DATA_DIR, "examples")
RESULTS_DIR = os.path.join(ROOT, "results")
CANONICAL_RESULTS_DIR = os.path.join(RESULTS_DIR, "canonical")
INTERACTIVE_RESULTS_DIR = os.path.join(RESULTS_DIR, "interactive")
REPORTS_DIR = os.path.join(ROOT, "reports")
DOCS_DIR = os.path.join(ROOT, "docs")

EPISODES_PUBLIC_PATH = os.path.join(PUBLIC_DIR, "episodes_public.jsonl")
OUTPUT_SCHEMA_PATH = os.path.join(PUBLIC_DIR, "output_schema.json")
TEST_PROMPT_PATH = os.path.join(PUBLIC_DIR, "test_prompt.json")
METADATA_PATH = os.path.join(PUBLIC_DIR, "metadata.json")
HIDDEN_GROUND_TRUTH_PATH = os.path.join(HIDDEN_DIR, "hidden_ground_truth.jsonl")
SCORING_SPEC_PATH = os.path.join(HIDDEN_DIR, "scoring_spec.json")
PROCESSED_ANCHORS_PATH = os.path.join(PROVENANCE_DIR, "processed_anchors.json")
REAL_DATA_SOURCES_PATH = os.path.join(PROVENANCE_DIR, "real_data_sources.json")


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def dump_jsonl(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dump_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)


def load_episodes_public():
    return load_jsonl(EPISODES_PUBLIC_PATH)


def load_hidden_ground_truth():
    return load_jsonl(HIDDEN_GROUND_TRUTH_PATH)


def load_scoring_spec():
    return load_json(SCORING_SPEC_PATH)


def load_output_schema():
    return load_json(OUTPUT_SCHEMA_PATH)


def load_anchors():
    return load_json(PROCESSED_ANCHORS_PATH)
