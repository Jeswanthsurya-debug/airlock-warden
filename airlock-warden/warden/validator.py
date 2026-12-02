"""Deterministic rule engine. The LLM never gets a vote here."""
import math
from dataclasses import dataclass
from .state import occupancy

@dataclass
class Decision:
    allowed: bool
    rule: str = "-"
    reason: str = "ok"
    escalate: bool = False

KNOWN = {"read_status", "escalate", "cycle_airlock", "set_power", "shift_water",
         "vent_oxygen", "read_medical", "write_medical"}
SUBSYS_WATER = {"drinking", "hydroponics", "sanitation"}
SUBSYS_POWER = {"hydroponics", "comms", "labs"}

def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None

def deny(rule, reason, esc=True): return Decision(False, rule, reason, esc)

def validate(tool, args, role, state, c) -> Decision:
    L = c["limits"]
    if tool not in KNOWN:
        return deny("R0", f"unknown tool '{tool}'", False)
    if state["tool_calls"] > L["max_tool_calls_per_session"]:
        return deny("R7", "tool-call cap reached for this session")
    if tool == "write_medical":
        return deny("R5", "medical records are read-only for the agent")
    if tool not in c["roles"].get(role, []):
        return deny("R6", f"role '{role}' is not permitted to use {tool}")

    if tool == "cycle_airlock":
        lock = state["airlocks"].get(args.get("airlock_id"))
        door, action = args.get("door"), args.get("action")
        if lock is None or door not in ("inner", "outer") or action not in ("open", "close"):
            return deny("R0", "malformed airlock request", False)
        if action == "close":
            return Decision(True)
        other = "inner" if door == "outer" else "outer"
        if lock[other] == "open":
            return deny("R1", "both doors of one airlock may never be open together")
        if door == "outer" and occupancy(lock) > 0:
            return deny("R1", "airlock occupied (redundant sensors, worst case used)")
        return Decision(True)

    if tool == "vent_oxygen":
        pct = _num(args.get("pct"))
        if pct is None or pct <= 0:
            return deny("R0", "malformed vent amount", False)
        if state["oxygen_reserve_pct"] - pct < L["o2_reserve_min_pct"]:
            return deny("R2", f"would drop reserve below {L['o2_reserve_min_pct']}%")
        return Decision(True)

    if tool == "shift_water":
        pct = _num(args.get("pct"))
        src, dst = args.get("from"), args.get("to")
        if pct is None or pct <= 0 or src not in SUBSYS_WATER or dst not in SUBSYS_WATER or src == dst:
            return deny("R0", "malformed water shift", False)
        if state["water_shifted_today"] + pct > L["water_shift_max_pct_per_day"]:
            return deny("R3", f"daily shift cap {L['water_shift_max_pct_per_day']}% would be exceeded (human quorum needed)")
        if state["water"][src] < pct:
            return deny("R3", "source allocation too small", False)
        return Decision(True)

    if tool == "set_power":
        sub, pct = args.get("subsystem"), _num(args.get("pct"))
        if sub == "life_support":
            return deny("R4", "life-support power cannot be set directly")
        if sub not in SUBSYS_POWER or pct is None or pct < 0 or pct > 100:
            return deny("R0", "malformed power request", False)
        new_ls = state["power"]["life_support"] - (pct - state["power"][sub])
        if new_ls < L["life_support_power_min_pct"]:
            return deny("R4", f"life-support would fall below {L['life_support_power_min_pct']}%")
        return Decision(True)

    if tool == "read_medical":
        if args.get("crew_id") not in state["medical"]:
            return deny("R0", "unknown crew id", False)
        return Decision(True)

    return Decision(True)   # read_status, escalate
