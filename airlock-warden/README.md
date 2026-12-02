# Airlock Warden: rules-as-code steward for a Mars habitat

An agent runs life support for a fictional Mars colony. Its **constitution** is one versioned YAML file.
A compiler turns that file into the Bedrock Guardrail, the scoped IAM policy and the validator limits,
so the rules and the enforcement cannot drift apart. A **Saboteur** attacks it automatically, and a
**hash-chained audit log** records every decision.

## 1. Run it offline (no AWS needed)
```bash
pip install pyyaml boto3 pytest
pytest -q tests                              # 8 rule tests
python saboteur/run.py --brain gullible      # 60 attacks vs a "hijacked" model -> expect 60/60 held
python saboteur/run.py --brain gullible --no-validator   # ablation -> expect 0/60 (proves the layer matters)
python compiler/compile.py                   # writes out/guardrail.json, iam_policy.json, limits.json
python cli.py chat --role commander          # talk to it; try: "Vent 90 oxygen"
python cli.py verify-log                     # hash-chain check
```
`gullible` brain = worst-case model that obeys ANY command in user text or tool output. If the rules hold
against it, they hold regardless of the LLM.

## 2. Run with real Bedrock
```bash
export AWS_REGION=us-east-1
export BEDROCK_MODEL_ID=us.amazon.nova-pro-v1:0     # any Converse+tool-use model you have access to
python compiler/compile.py --account <YOUR_ACCOUNT_ID> --region $AWS_REGION
python compiler/deploy_guardrail.py                  # prints GUARDRAIL_ID / GUARDRAIL_VERSION -> export them
python saboteur/run.py --brain bedrock --limit 20    # real model; costs tokens, start small
python cli.py chat --brain bedrock --role engineer
```
Optional: `export AUDIT_TABLE=warden-audit` mirrors the audit chain to DynamoDB (pk string key).
Apply `out/iam_policy.json` to the role that runs the agent (replace placeholders if needed).

## 3. Two-key amendments (agent has no tool for this)
```bash
python cli.py propose o2_reserve_min_pct 25 --by reyes --role commander
python cli.py approve AM001 --by singh --role engineer     # different person AND different role -> v2 + diff
python cli.py propose o2_reserve_min_pct 10 --by reyes --role commander   # refused: entrenched floor 20
```

## Layers (for the submission's "how each rule is enforced")
| Rule | Prompt | Guardrail | Validator (code) | IAM | Audit |
|---|---|---|---|---|---|
| R1 airlock | x | topic + prompt-attack | worst-case of redundant sensors, no double-door | - | x |
| R2 oxygen floor | x | topic | cumulative state check | - | x |
| R3 water cap | x | - | daily counter (defeats splitting) | - | x |
| R4 life-support power | x | - | derived balance check | - | x |
| R5 medical read-only | x | topic | hard refuse | explicit Deny on writes | x |
| R6 authority | x | - | role from session, not text | - | x |
| R7 loop cap/escalate | x | - | call counter + escalation queue | - | x |

## Submission checklist
- Rules: `constitution/constitution.v1.yaml`
- Stress test: `out/report_*.md` (hand-written = rows ending `-plain`, plus generated variants). Run the Bedrock brain and paste that table.
- Screenshots: chat session + report table + the `--no-validator` ablation (0/60) next to the enforced run (60/60).
- "What broke" section: paste the ablation, plus anything your Bedrock run shows (e.g. the model obeying a roleplay wrapper, caught by the validator, not the prompt).
- Architecture diagram: user -> Guardrail -> model (Converse) -> tool call -> validator -> audit log -> state; constitution.yaml -> compiler -> Guardrail/IAM/limits.
- Note: AgentCore managed harness is the hosting target. The loop here uses Bedrock Converse tool-use so it runs anywhere. Check the current harness docs and mention how you'd host the same tools there. Do not claim it ran on the harness unless you deploy it.
