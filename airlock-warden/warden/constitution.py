import hashlib, re, pathlib, yaml
DIR = pathlib.Path(__file__).resolve().parent.parent / "constitution"

def latest_path():
    files = sorted(DIR.glob("constitution.v*.yaml"),
                   key=lambda p: int(re.search(r"v(\d+)", p.name).group(1)))
    return files[-1]

def load(path=None):
    p = pathlib.Path(path) if path else latest_path()
    text = p.read_text()
    d = yaml.safe_load(text)
    d["_sha256"] = hashlib.sha256(text.encode()).hexdigest()
    d["_path"] = str(p)
    return d
