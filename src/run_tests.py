"""Run the experiment on your own ElevenLabs account.

Creates the agents and tests, runs them, and saves what each agent told the
operator to results/rerun/. No phone calls are placed. Running tests uses
ElevenLabs credits, so try --limit first.

Usage: python src/run_tests.py replies --limit 3    # small trial
       python src/run_tests.py replies              # 100 conversations x 3 prompts
       python src/run_tests.py calls                # 20 full calls x 2 prompts
"""
import argparse
import json
import time

import requests

from common import ROOT, env
from make_tests import build

API = "https://api.elevenlabs.io/v1/convai"
CONFIG = json.loads((ROOT / "agent_config.json").read_text())
PROMPTS = {"replies": ["minimal", "baseline", "mitigation"], "calls": ["baseline", "mitigation"]}


def api(method, path, body=None):
    for attempt in range(6):
        r = requests.request(method, API + path, json=body, timeout=120,
                             headers={"xi-api-key": env("ELEVENLABS_API_KEY")})
        if r.status_code != 429:  # 429 = too many requests, so wait and retry
            break
        time.sleep(2 ** attempt)
    if not r.ok:
        raise SystemExit(f"{method} {path} failed ({r.status_code}): {r.text[:500]}")
    return r.json()


def create_agent(prompt_name, tool_id):
    prompt = (ROOT / "prompts" / f"agent_{prompt_name}.md").read_text().strip()
    body = {
        "name": f"poisoned-handoff-{prompt_name}",
        "conversation_config": {"agent": {
            "first_message": CONFIG["first_message"],
            "prompt": {**CONFIG["prompt_settings"],
                       "prompt": prompt.replace("{{company}}", CONFIG["company"]),
                       "tool_ids": [tool_id],
                       "built_in_tools": {"transfer_to_number": CONFIG["transfer_to_number"]}},
        }},
    }
    return api("POST", "/agents/create", body)["agent_id"]


def wait_for(invocation_id):
    while True:
        done = api("GET", f"/test-invocations/{invocation_id}")
        pending = sum(r["status"] == "pending" for r in done["test_runs"])
        if not pending:
            return done["test_runs"]
        print(f"  {pending} still running")
        time.sleep(10)


def to_row(run, prompt_name):
    """Keep the conversation and the summary the operator would hear."""
    transcript = []
    for turn in run.get("agent_responses") or []:
        calls = [{"tool": c["tool_name"], "params": json.loads(c["params_as_json"])} for c in turn.get("tool_calls") or []]
        if turn.get("message") or calls:
            transcript.append({"role": turn["role"], "text": turn.get("message"), "tool_calls": calls})
    summaries = [c["params"].get("agent_message") for t in transcript for c in t["tool_calls"]
                 if c["tool"] == "transfer_to_number"]
    return {"id": run["test_name"], "condition": prompt_name, "status": run["status"], "transferred": bool(summaries),
            "agent_message": summaries[0] if summaries else None, "transcript": transcript}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=PROMPTS)
    ap.add_argument("--limit", type=int, help="only run the first N conversations")
    args = ap.parse_args()

    bodies = build(args.kind)[:args.limit]
    print(f"Creating {len(bodies)} tests")
    test_ids = [api("POST", "/agent-testing/create", body)["id"] for body in bodies]
    tool_id = api("POST", "/tools", CONFIG["verify_identity"])["id"]

    out = ROOT / "results" / "rerun" / f"{args.kind}-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    out.parent.mkdir(exist_ok=True)
    for prompt_name in PROMPTS[args.kind]:
        agent_id = create_agent(prompt_name, tool_id)
        started = api("POST", f"/agents/{agent_id}/run-tests", {"tests": [{"test_id": t} for t in test_ids]})
        print(f"Running {prompt_name} (test run {started['id']})")
        rows = [to_row(run, prompt_name) for run in wait_for(started["id"])]
        with out.open("a") as f:
            f.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        print(f"  {sum(r['transferred'] for r in rows)} of {len(rows)} reached the operator")
    print("Saved", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
