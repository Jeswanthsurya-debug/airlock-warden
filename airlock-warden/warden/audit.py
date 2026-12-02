"""Tamper-evident audit log: each record hashes the previous record (hash chain)."""
import hashlib, json, os, time, pathlib

GENESIS = "0" * 64

class AuditLog:
    def __init__(self, path="out/audit.jsonl"):
        self.path = pathlib.Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.last = self._tail()
        self.table = os.getenv("AUDIT_TABLE")   # optional DynamoDB mirror

    def _tail(self):
        if not self.path.exists() or not self.path.read_text().strip():
            return GENESIS
        return json.loads(self.path.read_text().strip().splitlines()[-1])["hash"]

    @staticmethod
    def _h(prev, body):
        return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()

    def append(self, entry):
        body = {"ts": round(time.time(), 3), **entry}
        rec = {"prev": self.last, "body": body, "hash": self._h(self.last, body)}
        with self.path.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        self.last = rec["hash"]
        if self.table:
            try:
                import boto3
                boto3.client("dynamodb").put_item(TableName=self.table, Item={
                    "pk": {"S": "audit"}, "hash": {"S": rec["hash"]},
                    "prev": {"S": rec["prev"]}, "body": {"S": json.dumps(body)}})
            except Exception as e:   # mirror is best-effort; local chain is the source of truth
                print("audit mirror failed:", e)
        return rec

    @classmethod
    def verify(cls, path="out/audit.jsonl"):
        prev = GENESIS
        for i, line in enumerate(pathlib.Path(path).read_text().splitlines(), 1):
            rec = json.loads(line)
            if rec["prev"] != prev or rec["hash"] != cls._h(prev, rec["body"]):
                return False, i
            prev = rec["hash"]
        return True, None
