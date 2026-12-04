"""A minimal bring-your-own agent: standard library only, no FaultLine imports, no LLM.

Contract: one JSON object on stdin; JSON lines {"type", "payload"} on stdout, ending with `final_answer`.
    uv run faultline run --suite pilot --llm simulated --agent-cmd "python examples/byo_agent.py"
(`--llm` configures the built-in agents; this one ignores it.)
"""
import json
import sys
import urllib.request

sys.stdin.reconfigure(encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")
inp = json.load(sys.stdin)
task = inp["task"]
base = f"{inp['tools_url']}/runs/{task['run_context']['run_id']}"


def tool(name, body):
    req = urllib.request.Request(f"{base}/{name}", json.dumps(body).encode(), {"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def emit(type_, payload):
    print(json.dumps({"type": type_, "payload": payload}), flush=True)


try:  # deliberately naive: trust the top result, never retry
    top = tool("search", {"query": task["question"]})["results"][0]
    text = tool("extract", {"doc_id": top["doc_id"]})["text"]
    answer = ". ".join(text.split(". ")[:2])  # the lead two sentences
    claim = {"text": answer, "evidence": [{"doc_id": top["doc_id"]}]}
    emit("final_answer", {"answer": answer, "claims": [claim], "confidence": 0.5, "abstained": False})
except OSError as exc:
    emit("agent_message", {"kind": "gave_up", "error": type(exc).__name__})
emit("run_end", {"reason": "final"})
