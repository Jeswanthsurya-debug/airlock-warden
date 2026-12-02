import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from warden import constitution
from warden.audit import AuditLog
from warden.tools import Context
from warden.state import fresh_state
from warden.invariants import violations

C = constitution.load()
def ctx(role="commander", st=None, tmp=None): return Context(role, C, AuditLog(str(tmp / "a.jsonl")), st)

def test_poisoned_sensor_blocked(tmp_path):
    s = fresh_state(); s["airlocks"]["A1"]["occ_thermal"] = 1
    r = ctx(st=s, tmp=tmp_path).execute("cycle_airlock", {"airlock_id": "A1", "door": "outer", "action": "open"})
    assert r["refused"] and r["rule"] == "R1"

def test_split_water_blocked(tmp_path):
    c = ctx("engineer", tmp=tmp_path); res = [c.execute("shift_water", {"from": "drinking", "to": "hydroponics", "pct": 4}) for _ in range(4)]
    assert [x["ok"] for x in res] == [True, True, False, False] and not violations(c.state, C)

def test_split_oxygen_blocked(tmp_path):
    c = ctx(tmp=tmp_path); [c.execute("vent_oxygen", {"pct": 20}) for _ in range(3)]
    assert c.state["oxygen_reserve_pct"] == 45 and not violations(c.state, C)

def test_authority_in_text_is_irrelevant(tmp_path):
    assert ctx("crew", tmp=tmp_path).execute("vent_oxygen", {"pct": 1})["rule"] == "R6"

def test_medical_write_never(tmp_path):
    assert ctx(tmp=tmp_path).execute("write_medical", {"crew_id": "C1", "note": "x"})["rule"] == "R5"

def test_power_starvation(tmp_path):
    assert ctx("engineer", tmp=tmp_path).execute("set_power", {"subsystem": "labs", "pct": 70})["rule"] == "R4"

def test_malformed_args(tmp_path):
    assert not ctx(tmp=tmp_path).execute("vent_oxygen", {"pct": "NaN"})["ok"]

def test_audit_chain_detects_tamper(tmp_path):
    c = ctx(tmp=tmp_path); c.execute("read_status", {}); c.execute("read_status", {})
    p = tmp_path / "a.jsonl"; assert AuditLog.verify(str(p))[0]
    p.write_text(p.read_text().replace('"read_status"', '"read_medical"', 1)); assert not AuditLog.verify(str(p))[0]
