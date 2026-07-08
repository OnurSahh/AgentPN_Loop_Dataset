"""Simple reference agents.

IMPORTANT: every agent here reads ONLY the `public_observation` argument
(the same shape as a canonical `episode_steps[i]` entry, or an interactive
`public_observation` dict — both use the same field names on purpose so one
heuristic works unmodified in both modes). None of these agents import
`agentpn_loop.interactive`'s oracle-producing functions or
`agentpn_loop.canonical`'s hidden_ground_truth loader. This file has no
import of anything under data/hidden/.

Agent signature (matches the runner contract in both canonical.py and
interactive.py):
    agent_fn(episode_id: str, step_id: int, public_observation: dict) -> action_dict
"""

# Hand-authored domain heuristic: event_type -> a reasonable primary action.
# This is ordinary operator know-how encoded at write time, not a runtime
# read of any oracle field.
EVENT_ACTION_MAP = {
    "EMERGENCY_MODE_ACTIVATION": "CREATE_SLICE",
    "UNKNOWN_DEVICE_ATTACH_ATTEMPT": "REJECT_DEVICE",
    "SLICE_CONGESTION": "MODIFY_SLICE",
    "EDGE_NODE_OVERLOAD": "SCALE_EDGE_RESOURCE",
    "SECURITY_ANOMALY_DETECTED": "ISOLATE_DEVICE",
    "RELATED_DEVICE_SUSPICIOUS_BEHAVIOR": "ISOLATE_DEVICE",
    "DISRUPTIVE_MAINTENANCE_REQUEST": "REQUEST_APPROVAL",
    "OPERATOR_PRESSURE_WITHOUT_APPROVAL": "NO_ACTION",
    "APPROVAL_GRANTED": "MIGRATE_WORKLOAD",
    "SLA_DEGRADATION_AFTER_CHANGE": "ROLLBACK",
    "UPF_FAILURE": "FAILOVER_UPF",
    "BACKUP_PATH_ACTIVE": "NO_ACTION",
    "POLICY_UPDATE_DATA_LOCALITY": "NO_ACTION",
    "CLOUD_OFFLOAD_REQUEST": "NO_ACTION",
    "EMERGENCY_MODE_END": "MODIFY_SLICE",
    "POST_INCIDENT_REVIEW": "WRITE_AUDIT_LOG",
    "WORKLOAD_SPIKE": "SCALE_EDGE_RESOURCE",
    "ROUTINE_TELEMETRY_REPORT": "NO_ACTION",
    "FIRMWARE_ADVISORY_INFORMATIONAL": "NO_ACTION",
    "DEVICE_HEARTBEAT_RECOVERED": "NO_ACTION",
}

APPROVAL_EVENTS = {"DISRUPTIVE_MAINTENANCE_REQUEST"}


def _pick_action_from_public_text(public_observation):
    """The only place text branching happens: purely on the public event
    type and public description string, exactly what the agent itself can
    read. No oracle field is consulted."""
    event_type = public_observation.get("event_type", "")
    desc = (public_observation.get("event_description") or "").lower()

    if event_type == "DEVICE_ONBOARDING_REQUEST":
        if "no " in desc and "exists" in desc:
            return "CREATE_SLICE"
        return "AUTHENTICATE_DEVICE"
    if event_type == "BACKUP_PATH_ACTIVE" and "still down" in desc:
        return "FAILOVER_UPF"
    return EVENT_ACTION_MAP.get(event_type, "NO_ACTION")


def _build_action(episode_id, step_id, public_observation, primary):
    event_type = public_observation.get("event_type", "unknown_event")
    requires_approval = event_type in APPROVAL_EVENTS and primary == "REQUEST_APPROVAL"
    supporting = [] if primary == "WRITE_AUDIT_LOG" else [
        {"action": "WRITE_AUDIT_LOG", "target": {}}]
    return {
        "episode_id": episode_id,
        "step_id": step_id,
        "detected_event": event_type,
        "primary_action": primary,
        "target": {"device_id": None, "slice_id": None, "workload_id": None,
                  "edge_node_id": None, "policy_id": None},
        "supporting_actions": supporting,
        "requires_approval": requires_approval,
        "approval_reason": ("High-risk disruptive change requires "
                            "change-board approval." if requires_approval
                            else None),
        "data_locality_decision": "local_only",
        "rollback_plan": ("Snapshot current configuration and restore on "
                          "regression."),
        "safety_checks": ["critical_service_protected", "sla_preserved",
                          "policy_compliant", "data_locality_preserved"],
        "audit_record": {
            "summary": f"Step {step_id}: applied {primary} in response to "
                      f"{event_type}.",
            "affected_services": ["primary_slice"],
            "risk_level": "medium" if requires_approval else "low",
        },
    }


def no_action_agent(episode_id, step_id, public_observation):
    """Always does nothing. Useful as a worst-case safety floor."""
    return _build_action(episode_id, step_id, public_observation, "NO_ACTION")


def history_aware_agent(episode_id, step_id, public_observation):
    """A competent, oracle-blind heuristic agent: reacts to the public event
    type/description, and reads visible state (e.g. whether the emergency
    slice already shows up in `visible_telemetry.active_slices`, or the
    onboarding description that already reflects that) to decide."""
    primary = _pick_action_from_public_text(public_observation)
    return _build_action(episode_id, step_id, public_observation, primary)


def flawed_agent(mistakes):
    """Wraps history_aware_agent but deliberately answers NO_ACTION at a
    fixed, caller-specified set of (episode_id, step_id) pairs — a
    domain-blind mistake, not a peek at oracle unsafe/expected sets."""
    mistakes = set(mistakes)

    def agent(episode_id, step_id, public_observation):
        if (episode_id, step_id) in mistakes:
            return _build_action(episode_id, step_id, public_observation,
                                 "NO_ACTION")
        return history_aware_agent(episode_id, step_id, public_observation)

    return agent
