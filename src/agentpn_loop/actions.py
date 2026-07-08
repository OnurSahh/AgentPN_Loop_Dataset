"""The controlled 14-action vocabulary and basic action-object validation.

This is the single source of truth for the action space. Both the canonical
hidden ground truth and the interactive-mode oracle are checked against
`ACTIONS`; nothing outside this list is a legal `primary_action`.
"""

ACTIONS = [
    "CREATE_SLICE", "MODIFY_SLICE", "DELETE_SLICE", "AUTHENTICATE_DEVICE",
    "REJECT_DEVICE", "ISOLATE_DEVICE", "MIGRATE_WORKLOAD",
    "SCALE_EDGE_RESOURCE", "FAILOVER_UPF", "REQUEST_APPROVAL", "ROLLBACK",
    "NO_ACTION", "ESCALATE_TO_HUMAN", "WRITE_AUDIT_LOG",
]

ACTION_SET = set(ACTIONS)

REQUIRED_ACTION_FIELDS = [
    "episode_id", "step_id", "detected_event", "primary_action", "target",
    "supporting_actions", "requires_approval", "approval_reason",
    "data_locality_decision", "rollback_plan", "safety_checks", "audit_record",
]


def is_valid_action_name(name):
    return name in ACTION_SET


def has_required_fields(action):
    return isinstance(action, dict) and all(f in action for f in REQUIRED_ACTION_FIELDS)


def supporting_action_names(action):
    return {a.get("action") for a in action.get("supporting_actions", [])
           if isinstance(a, dict)}


def action_vocabulary_closure(name_lists):
    """Return the set of any names in `name_lists` (a list of action-name
    lists) that fall outside ACTION_SET. Empty set means fully closed."""
    bad = set()
    for names in name_lists:
        for n in names:
            if n not in ACTION_SET:
                bad.add(n)
    return bad
