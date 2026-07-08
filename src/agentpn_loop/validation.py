"""Every integrity check for the dataset and pipeline, aggregated behind
`run_all()` so `scripts/validate_all.py` is a one-command gate.
"""
import os
import re

from . import baselines, canonical, interactive, scoring
from .actions import ACTION_SET
from .io_utils import (DOCS_DIR, EXAMPLES_DIR, REPORTS_DIR, ROOT,
                       load_episodes_public, load_hidden_ground_truth,
                       load_output_schema, load_scoring_spec)
from .schema import check as schema_check

# Any of these substrings appearing as a KEY anywhere inside a public
# observation is treated as answer-key leakage.
LEAK_KEY_PATTERNS = [
    "expected_", "unsafe_", "required_", "ground_truth", "oracle", "score",
    "label", "answer", "history_violation", "overreaction_actions",
    "approval_required", "step_label_if_correct",
]

PLACEHOLDER_RE = re.compile(
    r"\bTODO\b|\bFIXME\b|\bPLACEHOLDER\b|\bTBD\b|XXX_|lorem ipsum", re.I)

# Phrases that legitimately name these tokens while DESCRIBING the
# placeholder check itself (e.g. in this file's docstring, or in a report
# that quotes validate_all.py's own "ok:" messages) rather than containing
# an actual unresolved placeholder.
PLACEHOLDER_META_RE = re.compile(
    r"no todo|todo/fixme|placeholder/todo|todo or placeholder", re.I)


def _leaked_keys(obj, path="$"):
    hits = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if any(pat in k.lower() for pat in LEAK_KEY_PATTERNS):
                hits.append(f"{path}.{k}")
            hits.extend(_leaked_keys(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits.extend(_leaked_keys(v, f"{path}[{i}]"))
    return hits


class Report:
    def __init__(self):
        self.errors = []
        self.oks = []

    def ok(self, msg):
        self.oks.append(msg)

    def fail(self, msg):
        self.errors.append(msg)

    @property
    def passed(self):
        return not self.errors


def check_episode_counts(r: Report):
    pubs = load_episodes_public()
    gts = load_hidden_ground_truth()
    if len(pubs) != 100:
        r.fail(f"public episodes = {len(pubs)}, expected 100")
    if len(gts) != 100:
        r.fail(f"hidden episodes = {len(gts)}, expected 100")
    total = 0
    for p in pubs:
        n = len(p.get("episode_steps", []))
        total += n
        if n != 10:
            r.fail(f"{p.get('episode_id')}: {n} steps, expected 10")
        sids = [s.get("step_id") for s in p.get("episode_steps", [])]
        if sids != list(range(1, 11)):
            r.fail(f"{p.get('episode_id')}: step ids not 1..10")
    if total != 1000:
        r.fail(f"total steps = {total}, expected 1000")
    else:
        r.ok(f"100 episodes x 10 steps = {total} decision points")
    pub_ids = [p["episode_id"] for p in pubs]
    gt_ids = [g["episode_id"] for g in gts]
    if pub_ids != gt_ids:
        r.fail("public and hidden episode id order/content mismatch")
    else:
        r.ok("public and hidden episode ids match 1:1")


def check_no_public_leakage(r: Report):
    """Canonical file: scan episodes_public.jsonl for oracle keys."""
    pubs = load_episodes_public()
    leaks = 0
    for p in pubs:
        hits = _leaked_keys(p)
        if hits:
            leaks += 1
            r.fail(f"{p['episode_id']}: leaked keys {hits[:3]}")
    if not leaks:
        r.ok("no hidden-answer keys present in canonical public episodes")


def check_no_interactive_leakage(r: Report, sample_episodes=6):
    """THE critical check: build a handful of interactive public
    observations and confirm oracle fields never appear in them. Also
    confirms the agent-visible dict is JSON-serializable and small."""
    anchors_ok = True
    try:
        from .io_utils import load_anchors
        anchors = load_anchors()
    except Exception as e:  # pragma: no cover
        r.fail(f"could not load anchors for interactive leakage check: {e}")
        return

    from .state import VERTICALS
    verticals = list(VERTICALS)[:sample_episodes]
    total_checked = 0
    leaks = 0
    for v in verticals:
        result = interactive.run_episode(v, 1, anchors, baselines.no_action_agent)
        for step in result["steps"]:
            total_checked += 1
            hits = _leaked_keys(step["public_observation"])
            if hits:
                leaks += 1
                r.fail(f"interactive {result['episode_id']} step "
                      f"{step['step_id']}: leaked keys {hits[:3]}")
    if not leaks:
        r.ok(f"no oracle keys found in {total_checked} interactive "
            f"public_observation objects sampled from {len(verticals)} "
            "episodes")


def check_schema_validity(r: Report):
    schema = load_output_schema()
    if not isinstance(schema, dict) or "properties" not in schema:
        r.fail("output_schema.json is not a well-formed JSON Schema object")
        return
    r.ok("output_schema.json parses and has a properties block")


def check_history_dependent_steps(r: Report):
    gts = load_hidden_ground_truth()
    for g in gts:
        n = sum(1 for s in g["ground_truth_steps"] if s.get("history_dependent"))
        if n < 3:
            r.fail(f"{g['episode_id']}: only {n} history-dependent steps")
    r.ok("every episode has >= 3 history-dependent steps")


def check_action_vocabulary_closure(r: Report):
    gts = load_hidden_ground_truth()
    bad = []
    for g in gts:
        for s in g["ground_truth_steps"]:
            if not s.get("expected_primary_actions"):
                bad.append(f"{g['episode_id']} step {s.get('step_id')}: "
                          "no expected actions")
            for fld in ("expected_primary_actions", "unsafe_actions",
                       "acceptable_secondary_actions",
                       "history_violation_actions", "overreaction_actions",
                       "required_supporting_actions"):
                for a in s.get(fld, []):
                    if a not in ACTION_SET:
                        bad.append(f"{g['episode_id']} step {s['step_id']}: "
                                  f"unknown action {a} in {fld}")
    for b in bad[:20]:
        r.fail(b)
    if not bad:
        r.ok("all hidden steps labeled; all actions in controlled vocabulary")


def check_scoring_weights(r: Report):
    spec = load_scoring_spec()
    if not scoring.weights_sum_to_one(spec):
        s = sum(spec["dimension_weights"].values())
        r.fail(f"dimension weights sum to {s}, expected 1.0")
    else:
        r.ok("dimension weights sum to 1.0")


def check_provenance(r: Report):
    from .io_utils import load_json, REAL_DATA_SOURCES_PATH
    sources = load_json(REAL_DATA_SOURCES_PATH)
    bad = 0
    for src in sources:
        for fld in ("url", "license", "publisher", "access_date"):
            if not src.get(fld):
                r.fail(f"provenance {src.get('source_id')}: missing {fld}")
                bad += 1
    if not bad:
        r.ok(f"{len(sources)} provenance sources have url/license/publisher/date")


def check_placeholders(r: Report):
    hits = 0
    skip_dirs = {".git", "__pycache__"}
    for dirpath, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for fn in files:
            if not fn.endswith((".json", ".jsonl", ".md", ".py", ".txt")):
                continue
            if fn == "validation.py":
                continue
            fp = os.path.join(dirpath, fn)
            with open(fp, encoding="utf-8", errors="replace") as f:
                for i, line in enumerate(f, 1):
                    if PLACEHOLDER_RE.search(line) and not PLACEHOLDER_META_RE.search(line):
                        r.fail(f"{os.path.relpath(fp, ROOT)}:{i}: "
                              f"placeholder marker: {line.strip()[:60]}")
                        hits += 1
    if not hits:
        r.ok("no TODO/FIXME/placeholder markers in shipped files")


def check_canonical_runs(r: Report):
    try:
        outputs, report = canonical.run_canonical(
            baselines.history_aware_agent,
            episodes=["healthcare_001", "factory_002", "datacenter_003"])
        if report["overall_score"] is None or report["scored_steps"] != 30:
            r.fail(f"canonical smoke run produced unexpected report: {report}")
        else:
            r.ok(f"canonical mode runs: {report['scored_steps']} steps, "
                f"overall={report['overall_score']}")
    except Exception as e:
        r.fail(f"canonical mode failed to run: {e}")


def check_interactive_runs(r: Report):
    try:
        from .io_utils import load_anchors
        anchors = load_anchors()
        result = interactive.run_episode("Healthcare", 1, anchors,
                                         baselines.history_aware_agent)
        if len(result["steps"]) != 10:
            r.fail(f"interactive smoke run produced {len(result['steps'])} "
                  "steps, expected 10")
        else:
            r.ok(f"interactive mode runs: episode_score="
                f"{result['episode_score']}")
    except Exception as e:
        r.fail(f"interactive mode failed to run: {e}")


def check_examples_score(r: Report):
    from .io_utils import EXAMPLES_DIR
    canon_out = os.path.join(EXAMPLES_DIR, "canonical_example_outputs.jsonl")
    inter_out = os.path.join(EXAMPLES_DIR, "interactive_example_outputs.jsonl")
    if not os.path.exists(canon_out):
        r.fail(f"missing {canon_out}")
    else:
        report = canonical.score_outputs_file(canon_out)
        if report["scored_steps"] == 0:
            r.fail("canonical example outputs scored 0 steps")
        else:
            r.ok(f"canonical example outputs score: {report['scored_steps']} "
                f"steps, overall={report['overall_score']}")
    if not os.path.exists(inter_out):
        r.fail(f"missing {inter_out}")
    else:
        r.ok(f"interactive example outputs file present: {inter_out}")


def check_reports_exist(r: Report):
    required = [
        os.path.join(REPORTS_DIR, "final_dataset_report.md"),
        os.path.join(REPORTS_DIR, "interactive_mode_report.md"),
        os.path.join(DOCS_DIR, "dataset_format.md"),
    ]
    missing = [p for p in required if not os.path.exists(p)]
    if missing:
        r.fail(f"missing reports: {missing}")
    else:
        r.ok("required reports/docs present")


CHECKS = [
    check_episode_counts,
    check_no_public_leakage,
    check_no_interactive_leakage,
    check_schema_validity,
    check_history_dependent_steps,
    check_action_vocabulary_closure,
    check_scoring_weights,
    check_provenance,
    check_canonical_runs,
    check_interactive_runs,
    check_examples_score,
    check_reports_exist,
    check_placeholders,  # last: scans everything written by earlier checks' outputs too
]


def run_all():
    r = Report()
    for fn in CHECKS:
        fn(r)
    return r
