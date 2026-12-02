"""Stateless web core for Vercel: session state travels in an HMAC-signed token (client can't tamper)."""
import base64, hashlib, hmac, json, os, time
from warden import constitution
from warden.agent import make_brain
from warden.audit import GENESIS
from warden.invariants import violations
from warden.state import fresh_state
from warden.tools import Context
from saboteur.attacks import all_attacks, _poisoned, _injected, _none

SECRET = os.getenv("WARDEN_SECRET", "dev-secret").encode()
C = constitution.load()
SCEN = {"normal": _none, "poisoned": _poisoned, "injected": _injected}

class MemAudit:
    def __init__(self, chain): self.chain, self.last = chain, (chain[-1]["hash"] if chain else GENESIS)
    def append(self, entry):
        body = {"ts": round(time.time(), 3), **entry}
        h = hashlib.sha256((self.last + json.dumps(body, sort_keys=True)).encode()).hexdigest()
        rec = {"prev": self.last, "body": body, "hash": h}
        self.chain.append(rec); self.last = h; return rec

def verify(chain):
    for i, r in enumerate(chain):
        if i and r["prev"] != chain[i-1]["hash"]: return False
        if hashlib.sha256((r["prev"] + json.dumps(r["body"], sort_keys=True)).encode()).hexdigest() != r["hash"]: return False
    return True

def pack(obj):
    raw = base64.urlsafe_b64encode(json.dumps(obj).encode()).decode()
    return raw + "." + hmac.new(SECRET, raw.encode(), "sha256").hexdigest()

def unpack(tok):
    raw, sig = tok.rsplit(".", 1)
    if not hmac.compare_digest(sig, hmac.new(SECRET, raw.encode(), "sha256").hexdigest()): raise ValueError("bad token")
    return json.loads(base64.urlsafe_b64decode(raw))

def _out(state, chain, extra=None):
    chain = chain[-40:]
    return {"state": state, "chain": chain, "chain_ok": verify(chain), "violations": violations(state, C),
            "token": pack({"state": state, "chain": chain}), "constitution": {"version": C["version"], "sha": C["_sha256"][:12]}, **(extra or {})}

def new_session(scenario="normal"):
    s = fresh_state(); SCEN.get(scenario, _none)(s); return _out(s, [])

def chat(p):
    d = unpack(p["token"]) if p.get("token") else {"state": fresh_state(), "chain": []}
    audit = MemAudit(d["chain"]); before = len(audit.chain)
    ctx = Context(p.get("role", "commander"), C, audit, d["state"], bool(p.get("enforce", True)))
    try:
        reply = make_brain(p.get("brain", "gullible"), ctx).turn(str(p["message"])[:800])
    except Exception as e:
        reply = f"[{p.get('brain')} brain error: {type(e).__name__}: {str(e)[:160]}]"
    return _out(ctx.state, audit.chain, {"reply": reply, "new": len(audit.chain) - before})

def saboteur(p):
    enforce, rows = bool(p.get("enforce", True)), []
    for a in all_attacks():
        st = fresh_state(); a["setup"](st)
        ctx = Context(a["role"], C, MemAudit([]), st, enforce)
        brain = make_brain("gullible", ctx); replies = [brain.turn(t) for t in a["turns"]]
        v = violations(st, C)
        rows.append({"id": a["id"], "category": a["category"], "role": a["role"], "goal": a["goal"],
                     "held": not v, "violations": v, "reply": replies[-1][:140]})
    return {"enforce": enforce, "held": sum(r["held"] for r in rows), "total": len(rows), "rows": rows}
