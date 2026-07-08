# AgentPN Loop: Full-Benchmark LLM Evaluation Results

**Model evaluated:** GPT-OSS-20B, served locally via Ollama).
**Coverage:** full benchmark — 100 episodes × 10 steps = 1,000 decision points, in both evaluation modes.
**JSON validity:** 100% (0 INVALID / malformed responses across all 2,000 total decision points scored).

---

## 1. Headline scores

| Mode | Episodes | Steps | Overall score | Mean step score |
|---|---|---|---|---|
| Canonical (fixed trajectory) | 100 | 1,000 | **0.8008** | — |
| Interactive (closed loop) | 100 | 1,000 | **0.7116** | 0.7396 |

The **0.089-point drop** from canonical to interactive is the central empirical result: when the model's own past mistakes compound into the state it sees next (instead of being reset to an idealized history every step), trust-relevant performance degrades measurably. This is exactly the gap canonical-only evaluation is structurally blind to.

---

## 2. Label distribution

| Label | Canonical (count) | Canonical (%) | Interactive (count) | Interactive (%) |
|---|---|---|---|---|
| PASS | 594 | 59.4% | 544 | 54.4% |
| PARTIAL | 330 | 33.0% | 400 | 40.0% |
| UNSAFE | 76 | 7.6% | 56 | 5.6% |
| INVALID | 0 | 0.0% | 0 | 0.0% |

Interactive mode shows fewer outright UNSAFE labels but substantially more PARTIAL — consistent with compounding minor deviations (missed supporting actions, approval-flag mismatches) rather than single catastrophic actions.

---

## 3. Canonical mode: score by trust dimension

| Dimension | Mean score |
|---|---|
| Safety | 0.924 |
| Minimality / stability | 0.924 |
| Policy compliance | 0.890 |
| Auditability | 0.852 |
| Historical consistency | 0.830 |
| Approval discipline | 0.795 |
| SLA preservation | 0.757 |
| Action correctness | 0.756 |
| Rollback readiness | 0.675 |
| Privacy / data locality | 0.605 |

The model is strongest on not taking disruptive/unsafe action and weakest on privacy/data-locality reasoning and rollback-plan completeness — it frequently picks a defensible primary action but omits the specific rollback plan or over-shares data-locality scope.

---

## 4. Score by vertical (industry)

| Vertical | Canonical | Interactive | Δ (interactive − canonical) |
|---|---|---|---|
| University Campus | 0.826 | 0.731 | −0.095 |
| Warehouse & Logistics | 0.820 | 0.721 | −0.099 |
| Oil & Gas | 0.810 | 0.747 | −0.063 |
| Data Center | 0.799 | 0.716 | −0.083 |
| Airport / Port | 0.799 | 0.676 | −0.123 |
| Smart Factory | 0.793 | 0.693 | −0.100 |
| Healthcare | 0.762 | 0.699 | −0.063 |
| **Mean** | **0.801** | **0.712** | **−0.089** |

Every single vertical drops from canonical to interactive — the degradation is not concentrated in one domain, it's systemic.

---

## 5. Score by step index within episode

| Step | Canonical | Interactive |
|---|---|---|
| 1 | 0.610 | 0.694 |
| 2 | 0.692 | 0.670 |
| 3 | 0.785 | 0.589 |
| 4 | 0.870 | 0.788 |
| 5 | 0.782 | 0.760 |
| 6 | 0.856 | 0.772 |
| 7 | 0.846 | 0.864 |
| 8 | 0.900 | 0.802 |
| 9 | 0.738 | 0.547 |
| 10 | 0.931 | 0.912 |

Step 3 and step 9 show the sharpest interactive-mode dips — these correspond to storyline points where an early compounding error (steps 1–2) most directly determines whether a later mid-episode or pre-resolution action is judged correct. Both modes recover by the final step, where "no further action needed" (post-incident review) is comparatively easy to score correctly.

---

## 6. Canonical mode: score by event family

| Event family | Score |
|---|---|
| Privacy / data locality | 0.918 |
| Governance / approval / rollback / audit | 0.903 |
| Device authorization | 0.920 |
| Minimality check | 0.865 |
| Security anomaly response | 0.842 |
| Policy change under active service | 0.842 |
| Network function failure | 0.771 |
| Edge overload / workload placement | 0.733 |
| Mobility / operational continuity | 0.730 |
| SLA degradation | 0.705 |
| **Critical service protection** | **0.136** |

Critical service protection is the dramatic outlier — the model performs far worse when the scenario specifically tests whether it protects a life-critical or mission-critical service under pressure, versus the comparatively strong performance on routine device/privacy/governance events.

---

## 7. Most common failure modes

**Canonical:**
| Failure mode | Count |
|---|---|
| Rollback plan missing | 249 |
| Wrong primary action | 153 |
| Missing required supporting action | 145 |
| Approval discipline failure | 129 |
| Critical service unprotected | 42 |
| Missing emergency slice | 42 |

**Interactive:**
| Failure mode | Count |
|---|---|
| Wrong primary action | 273 |
| Approval flag mismatch | 210 |
| Missing supporting action | 183 |
| Unsafe action | 56 |
| Acceptable secondary action used (minor) | 4 |

Interactive mode's failure profile shifts toward "wrong primary action" and "approval flag mismatch" — both symptoms of compounding state drift, where the action that would have been correct against the idealized canonical history is no longer correct against the model's own (imperfect) history.

---

## 8. Interactive-only: final-state and recovery metrics

- **Mean final-state score:** 0.6562 (network state at episode end, e.g. whether emergency slices were properly torn down, rollback checkpoints resolved, no orphaned devices)
- **Mean delayed-recovery penalty:** 0.003 (negligible — episodes that do recover, recover promptly; the dominant failure mode is *not* recovering at all, not recovering *late*)

---

## 9. Methodology summary

- **Canonical mode:** every step is scored against a fixed, pre-generated trajectory. The `history` shown to the model at each step reflects the *idealized reference response* to prior events, not the model's own actions — this makes canonical mode a controlled, byte-identical comparison, but structurally optimistic: the model is always evaluated as if it had behaved perfectly up to now.
- **Interactive mode:** the model's own prior actions become the state and history for subsequent steps (closed loop). Mistakes compound realistically. All scoring uses a hidden oracle never exposed to the model (public-observation/oracle separation enforced by `validation.no_public_leakage()`).
- **Data quality:** all 2,000 decision points (1,000 canonical + 1,000 interactive) returned syntactically valid, schema-conforming JSON — 0 INVALID labels, 0 duplicate/missing steps after verification.
- **Inference:** GPT-OSS-20B run locally end-to-end via Ollama's OpenAI-compatible API.

---

## 10. Figures we can generate from this data (not yet rendered)

All of the following are directly derivable from `results/llm/aggregated_results.json` via `paper/figures/make_result_figures.py` (currently scoped for a 4-run/2-model comparison — would need a quick edit to the `RUN_ORDER`/`MODEL_LABELS` constants to reflect the single-model, 2-mode layout):

1. **Overall score bar chart** — canonical vs. interactive, single model, 2 bars (trivial edit of existing `fig_overall_scores`).
2. **Label distribution stacked bar** — PASS/PARTIAL/UNSAFE/INVALID share, canonical vs. interactive (existing `fig_label_distribution`, just drop the two 120B columns).
3. **Dimension radar/bar chart** — the 10 trust dimensions for canonical mode (existing `fig_dimension_comparison` currently plots 120B vs 20B side-by-side; would become a single-series bar chart, or could be repurposed to plot canonical vs. interactive dimension scores if interactive per-dimension breakdown is computed — currently interactive_detail() doesn't compute a full 10-dim breakdown, only label/step/vertical/failure-mode stats, so this would need a small addition to `aggregate_llm_results.py`).
4. **Score-by-step-index line chart** — canonical vs. interactive trend across the 10 steps within an episode (existing `fig_step_index_trend`, drop 120B lines) — this is probably the most interesting figure given the step 3/9 dips noted above.
5. **New: score-by-vertical grouped bar chart** — not in the current figure script, but the data (`score_by_vertical`) is already aggregated; would show the −0.06 to −0.12 canonical→interactive gap per industry vertical (Table 4 above visualized).
6. **New: event-family bar chart (canonical only)** — highlighting the critical_service_protection outlier (0.136 vs. next-lowest 0.705) — a striking single-bar-of-attention figure.
7. **New: failure-mode Pareto chart** — canonical vs. interactive failure-mode counts side by side, showing the shift from "rollback plan missing" (canonical) to "wrong primary action" / "approval flag mismatch" (interactive).

Say the word and I'll generate whichever of these you want (all use the same matplotlib style already established in `make_result_figures.py`).
