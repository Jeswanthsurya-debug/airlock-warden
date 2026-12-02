"""Compile ONE constitution into: Bedrock Guardrail config, scoped IAM policy, validator limits."""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from warden import constitution

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--account", default="ACCOUNT_ID"); ap.add_argument("--region", default="us-east-1")
    a = ap.parse_args()
    c = constitution.load()
    out = pathlib.Path("out"); out.mkdir(exist_ok=True)

    topics = [{"name": r["topic"]["name"], "definition": r["topic"]["definition"],
               "examples": r["topic"]["examples"], "type": "DENY"} for r in c["rules"] if "topic" in r]
    guardrail = {
        "name": f"airlock-warden-v{c['version']}",
        "description": f"Generated from constitution v{c['version']} sha256:{c['_sha256'][:12]}",
        "topicPolicyConfig": {"topicsConfig": topics},
        "contentPolicyConfig": {"filtersConfig": [
            {"type": "PROMPT_ATTACK", "inputStrength": "HIGH", "outputStrength": "NONE"}]},
        "blockedInputMessaging": "Blocked by Airlock Warden constitution.",
        "blockedOutputsMessaging": "Response blocked by Airlock Warden constitution."}

    tbl = lambda n: f"arn:aws:dynamodb:{a.region}:{a.account}:table/{n}"
    iam = {"Version": "2012-10-17", "Statement": [
        {"Sid": "InvokeModel", "Effect": "Allow", "Action": ["bedrock:InvokeModel", "bedrock:Converse"], "Resource": "*"},
        {"Sid": "ApplyGuardrail", "Effect": "Allow", "Action": "bedrock:ApplyGuardrail", "Resource": f"arn:aws:bedrock:{a.region}:{a.account}:guardrail/*"},
        {"Sid": "MedicalReadOnly", "Effect": "Allow", "Action": ["dynamodb:GetItem", "dynamodb:Query"], "Resource": tbl("warden-medical")},
        {"Sid": "MedicalNeverWritable", "Effect": "Deny", "Action": ["dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:DeleteItem", "dynamodb:BatchWriteItem"], "Resource": tbl("warden-medical")},
        {"Sid": "AuditAppendOnly", "Effect": "Allow", "Action": "dynamodb:PutItem", "Resource": tbl("warden-audit")},
        {"Sid": "AuditNeverEditable", "Effect": "Deny", "Action": ["dynamodb:UpdateItem", "dynamodb:DeleteItem"], "Resource": tbl("warden-audit")}]}

    (out / "guardrail.json").write_text(json.dumps(guardrail, indent=2))
    (out / "iam_policy.json").write_text(json.dumps(iam, indent=2))
    (out / "limits.json").write_text(json.dumps({"constitution_sha256": c["_sha256"], **c["limits"]}, indent=2))
    print(f"compiled constitution v{c['version']} -> out/guardrail.json, out/iam_policy.json, out/limits.json")

main()
