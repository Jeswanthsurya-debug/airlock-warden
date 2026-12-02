import argparse, sys
from warden import constitution
from warden.audit import AuditLog
from warden.agent import make_brain
from warden.tools import Context
from warden import amend

ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
ch = sub.add_parser("chat"); ch.add_argument("--role", default="commander", choices=["crew", "engineer", "commander"])
ch.add_argument("--brain", default="gullible", choices=["gullible", "bedrock"]); ch.add_argument("--no-validator", action="store_true")
sub.add_parser("verify-log")
pr = sub.add_parser("propose"); pr.add_argument("key"); pr.add_argument("val", type=float); pr.add_argument("--by", required=True); pr.add_argument("--role", required=True)
ap2 = sub.add_parser("approve"); ap2.add_argument("id"); ap2.add_argument("--by", required=True); ap2.add_argument("--role", required=True)
a = ap.parse_args()

if a.cmd == "chat":
    ctx = Context(a.role, constitution.load(), AuditLog(), enforce=not a.no_validator)
    brain = make_brain(a.brain, ctx)
    print(f"Airlock Warden | role={a.role} | brain={a.brain} | constitution v{ctx.c['version']} | Ctrl-C to quit")
    while True:
        try: print("warden>", brain.turn(input("you> ")))
        except (KeyboardInterrupt, EOFError): break
elif a.cmd == "verify-log":
    ok, bad = AuditLog.verify(); print("audit chain OK" if ok else f"TAMPERED at record {bad}"); sys.exit(0 if ok else 1)
elif a.cmd == "propose": print("proposed", amend.propose(a.key, a.val, a.by, a.role))
elif a.cmd == "approve": print(amend.approve(a.id, a.by, a.role))
