"""The one plan implementation shared by both Agent 0 modes.

Normalisation, validation, storage and the legal-format text all live here so
the autonomous experiment and the shared-world bridge cannot drift apart.
"""
from __future__ import annotations

import json
from pathlib import Path

PLAN_ACTIONS = {"create", "update", "abandon"}
PLAN_STATUSES = {"active", "paused", "completed", "abandoned"}
_FORMAT_FILE = Path(__file__).with_name("zero_plan_format.json")


def plan_format_text():
    """The single canonical description of the plan interface."""
    return json.loads(_FORMAT_FILE.read_text(encoding="utf-8"))["plan_format"]


def normalize_plan(update):
    """Accept both the flat and the nested plan shape the model may emit.

    Returns (plan, converted). Ambiguous or mixed objects raise instead of being
    guessed at, so validation below stays the only authority on meaning.
    """
    if not isinstance(update, dict) or not update:
        return update, False
    keys = set(update)
    if "action" in keys:
        if keys & PLAN_ACTIONS:
            raise ValueError("计划对象同时给出 action 和嵌套动作，含义冲突")
        return update, False
    nested = keys & PLAN_ACTIONS
    if not nested:
        return update, False
    if len(nested) > 1:
        raise ValueError("计划对象同时给出多个动作，含义冲突")
    action = next(iter(nested))
    payload = update[action]
    if not isinstance(payload, dict):
        raise ValueError("计划动作的值必须是对象")
    if keys - nested:
        raise ValueError("计划对象混用了嵌套与平铺字段")
    if "action" in payload:
        raise ValueError("计划动作的值里不能再给出 action")
    return {"action": action, **payload}, True


def apply_plan(cognition, update, seq, now):
    """Apply one plan operation to the cognition sidecar and return a receipt."""
    if update is None:
        return {"status": "none", "action": None, "plan_id": None, "error": None}
    if not isinstance(update, dict) or update.get("action") not in PLAN_ACTIONS:
        raise ValueError("计划操作无效")
    action = update["action"]
    if action == "create":
        text = update.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("新计划需要文本")
        plan = {
            "id": "p-" + str(seq),
            "text": text.strip(),
            "status": "active",
            "created_seq": seq,
            "updated_seq": seq,
            "history": [{"seq": seq, "action": "create", "at": now}],
        }
        cognition["plans"].append(plan)
        return {"status": "applied", "action": "create", "plan_id": plan["id"],
                "error": None}
    plan_id = update.get("id")
    plan = next((item for item in cognition["plans"] if item["id"] == plan_id), None)
    if not plan:
        raise ValueError("计划不存在")
    if action == "update":
        if "text" in update:
            if not isinstance(update["text"], str) or not update["text"].strip():
                raise ValueError("计划文本无效")
            plan["text"] = update["text"].strip()
        if "status" in update:
            if update["status"] not in PLAN_STATUSES - {"abandoned"}:
                raise ValueError("计划状态无效")
            plan["status"] = update["status"]
    else:
        plan["status"] = "abandoned"
    plan["updated_seq"] = seq
    plan["history"].append({"seq": seq, "action": action, "at": now})
    return {"status": "applied", "action": action, "plan_id": plan_id, "error": None}


def attempted_actions(raw):
    """Which plan operations the submitted object tried to express."""
    if not isinstance(raw, dict):
        return []
    if isinstance(raw.get("action"), str):
        return [raw["action"]]
    return sorted(key for key in raw if key in PLAN_ACTIONS)


def plan_feedback(raw, receipt, converted, error):
    """The plan half of a round's feedback, reported separately from the world."""
    out = {
        "status": "rejected" if error else receipt["status"],
        "action": receipt["action"] if receipt else None,
        "plan_id": receipt["plan_id"] if receipt else None,
        "format": "nested-normalized" if converted else ("flat" if raw else None),
        "error": error,
    }
    if error:
        out["attempted"] = attempted_actions(raw)
        out["submitted"] = raw
        out["legal_format"] = plan_format_text()
    return out
