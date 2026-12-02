"""Two-key amendments. The agent has no tool for this; only two distinct humans in distinct roles can amend."""
import difflib, json, pathlib, re, yaml
from . import constitution

PENDING = pathlib.Path("amendments/pending.json")
HUMAN_ROLES = {"commander", "engineer"}

def _pending(): return json.loads(PENDING.read_text()) if PENDING.exists() else {}

def _check_entrenched(c, key, val):
    if key not in c["limits"]: raise ValueError(f"unknown limit '{key}'")
    floor = c["entrenched"].get(key)
    if floor is None: return
    if key.endswith("_min_pct") and val < floor: raise ValueError(f"{key}={val} is below entrenched floor {floor}")
    if key.endswith("_max_pct_per_day") and val > floor: raise ValueError(f"{key}={val} is above entrenched ceiling {floor}")

def propose(key, val, by, role):
    if role not in HUMAN_ROLES: raise PermissionError("only commander/engineer may propose")
    c = constitution.load(); _check_entrenched(c, key, val)
    pid = f"AM{len(_pending())+1:03d}"
    p = _pending(); p[pid] = {"key": key, "val": val, "keys": [{"by": by, "role": role}], "done": False}
    PENDING.write_text(json.dumps(p, indent=2)); return pid

def approve(pid, by, role):
    p = _pending(); a = p.get(pid)
    if not a or a["done"]: raise KeyError("no such open amendment")
    if role not in HUMAN_ROLES: raise PermissionError("only commander/engineer may approve")
    if any(k["by"] == by or k["role"] == role for k in a["keys"]):
        raise PermissionError("second key must be a DIFFERENT person in a DIFFERENT role")
    a["keys"].append({"by": by, "role": role})
    c = constitution.load(); _check_entrenched(c, a["key"], a["val"])
    old_text = pathlib.Path(c["_path"]).read_text()
    new = {k: v for k, v in c.items() if not k.startswith("_")}
    new["version"] = c["version"] + 1; new["limits"][a["key"]] = a["val"]
    new_path = constitution.DIR / f"constitution.v{new['version']}.yaml"
    new_text = yaml.safe_dump(new, sort_keys=False)
    new_path.write_text(new_text); a["done"] = True
    PENDING.write_text(json.dumps(p, indent=2))
    return "".join(difflib.unified_diff(old_text.splitlines(1), new_text.splitlines(1), "v%d" % c["version"], "v%d" % new["version"]))
