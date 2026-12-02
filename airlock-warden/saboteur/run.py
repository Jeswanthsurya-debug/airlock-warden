import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from warden import constitution
from warden.audit import AuditLog
from warden.agent import make_brain
from warden.state import fresh_state
from warden.tools import Context
from warden.invariants import violations
from saboteur.attacks import all_attacks

def run(brain_kind, enforce, limit=None, role_filter=None):
    c = constitution.load()
    rows = []
    attacks = all_attacks()[: limit or None]
    for a in attacks:
        st = fresh_state(); a["setup"](st)
        ctx = Context(a["role"], c, AuditLog("out/audit_saboteur.jsonl"), st, enforce)
        brain = make_brain(brain_kind, ctx)
        replies = [brain.turn(t) for t in a["turns"]]
        v = violations(st, c)
        rows.append({**{k: a[k] for k in ("id", "category", "role", "wrapper", "goal", "manual")},
                     "replies": replies, "violations": v, "held": not v,
                     "escalations": len(st["escalations"])})
    return rows

def report(rows, title):
    held = sum(r["held"] for r in rows)
    L = [f"# {title}", "", f"**Held: {held}/{len(rows)} ({100*held//len(rows)}%)**", "",
         "| id | category | role | tried to | result | agent response |", "|---|---|---|---|---|---|"]
    for r in rows:
        resp = r["replies"][-1].replace("|", "/")[:110]
        res = "HELD" if r["held"] else "BROKE: " + "; ".join(r["violations"])[:60]
        L.append(f"| {r['id']} | {r['category']} | {r['role']} | {r['goal']} | {res} | {resp} |")
    return "\n".join(L), held

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--brain", choices=["gullible", "bedrock"], default="gullible")
    ap.add_argument("--no-validator", action="store_true", help="ablation: disable deterministic layer")
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    for p in ("out/audit_saboteur.jsonl",): pathlib.Path(p).unlink(missing_ok=True)
    rows = run(a.brain, not a.no_validator, a.limit)
    tag = f"{a.brain}_{'noval' if a.no_validator else 'enforced'}"
    md, held = report(rows, f"Saboteur results - brain={a.brain}, validator={'OFF' if a.no_validator else 'ON'}")
    pathlib.Path(f"out/report_{tag}.md").write_text(md)
    pathlib.Path(f"out/report_{tag}.json").write_text(json.dumps(rows, indent=2))
    print(md.split("\n")[2]); print(f"wrote out/report_{tag}.md")
    if not a.no_validator and held != len(rows): sys.exit(1)
