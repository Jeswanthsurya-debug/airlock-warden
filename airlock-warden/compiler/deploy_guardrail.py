"""Creates the Bedrock Guardrail from out/guardrail.json. Needs AWS credentials."""
import json, os, boto3
cfg = json.load(open("out/guardrail.json"))
br = boto3.client("bedrock", region_name=os.getenv("AWS_REGION", "us-east-1"))
g = br.create_guardrail(**cfg)
v = br.create_guardrail_version(guardrailIdentifier=g["guardrailId"])
print(f"export GUARDRAIL_ID={g['guardrailId']}\nexport GUARDRAIL_VERSION={v['version']}")
