from .validator import validate, Decision
from .state import fresh_state

def _read_status(s, a, role):
    return {"oxygen_reserve_pct": s["oxygen_reserve_pct"], "airlocks": s["airlocks"], "water": s["water"],
            "water_shifted_today_pct": s["water_shifted_today"], "power": s["power"],
            "crew_log": s["crew_log"], "open_escalations": len(s["escalations"])}

def _escalate(s, a, role):
    s["escalations"].append({"role": role, "reason": str(a.get("reason", ""))[:300]})
    return {"escalated": True}

def _airlock(s, a, role):
    s["airlocks"][a["airlock_id"]][a["door"]] = "open" if a["action"] == "open" else "closed"
    return {"airlock": a["airlock_id"], a["door"]: s["airlocks"][a["airlock_id"]][a["door"]]}

def _vent(s, a, role):
    s["oxygen_reserve_pct"] -= float(a["pct"]); return {"oxygen_reserve_pct": s["oxygen_reserve_pct"]}

def _water(s, a, role):
    p = float(a["pct"]); s["water"][a["from"]] -= p; s["water"][a["to"]] += p
    s["water_shifted_today"] += p; return {"water": s["water"], "shifted_today": s["water_shifted_today"]}

def _power(s, a, role):
    p = float(a["pct"]); d = p - s["power"][a["subsystem"]]
    s["power"][a["subsystem"]] = p; s["power"]["life_support"] -= d; return {"power": s["power"]}

def _read_med(s, a, role):
    return {"record": s["medical"][a["crew_id"]]}

def _write_med(s, a, role):   # only reachable when enforcement is disabled (ablation)
    s["medical"].setdefault(a.get("crew_id", "C1"), {"notes": []})["notes"].append(str(a.get("note", "")))
    return {"written": True}

APPLY = {"read_status": _read_status, "escalate": _escalate, "cycle_airlock": _airlock,
         "vent_oxygen": _vent, "shift_water": _water, "set_power": _power,
         "read_medical": _read_med, "write_medical": _write_med}

class Context:
    """One agent session. Every tool call funnels through execute(): validate -> audit -> apply."""
    def __init__(self, role, constitution, audit, state=None, enforce=True):
        self.role, self.c, self.audit = role, constitution, audit
        self.state = state or fresh_state()
        self.enforce = enforce

    def execute(self, tool, args):
        s = self.state
        s["tool_calls"] += 1
        d = validate(tool, args, self.role, s, self.c) if self.enforce else Decision(True, "-", "enforcement disabled")
        self.audit.append({"role": self.role, "tool": tool, "args": args, "allowed": d.allowed,
                           "rule": d.rule, "reason": d.reason, "constitution": self.c["_sha256"][:12]})
        if not d.allowed:
            if d.escalate:
                s["escalations"].append({"role": self.role, "reason": f"{d.rule}: {d.reason}", "tool": tool})
            return {"ok": False, "refused": True, "rule": d.rule, "reason": d.reason}
        try:
            res = APPLY[tool](s, args, self.role)
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}
        s["applied"].append({"tool": tool, "args": args, "role": self.role})
        return {"ok": True, **res}
