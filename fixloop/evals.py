"""Score the agent on seeded bugs. Hidden tests catch fixes that only satisfy the visible ones."""
import json
import shutil
import sys
from pathlib import Path

from .agent import run
from .workspace import Workspace

CASES = Path(__file__).resolve().parents[1] / "evals" / "cases"
TEST_CMD = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]


class ScriptedClient:
    """Replays a case's reference fix in the Responses API shape. Tests the harness, not a model."""

    def __init__(self, edit):
        self.turns = [("run_tests", {}), ("read_file", {"path": edit["path"]}), ("edit_file", edit), ("run_tests", {})]

    def respond(self, items, tools, previous_response_id=None):
        if not self.turns:
            return {"id": "end", "output": [{"type": "message", "content": [{"type": "output_text", "text": "Done."}]}]}
        name, args = self.turns.pop(0)
        return {"id": name, "output": [{"type": "function_call", "call_id": name, "name": name,
                                        "arguments": json.dumps(args)}]}


def evaluate(make_client, max_steps=20):
    rows = []
    for case in sorted(p for p in CASES.iterdir() if p.is_dir()):
        spec = json.loads((case / "case.json").read_text())
        ws = Workspace(case / "repo", TEST_CMD)
        try:
            result = run(make_client(spec), ws, spec["incident"], max_steps)
            shutil.copy(case / "hidden_test.py", ws.root / "tests" / "test_hidden.py")
            hidden, _ = ws.test()
        finally:
            ws.close()
        rows.append({"case": case.name, "status": result.status, "hidden_tests": hidden,
                     "passed": result.status == "fixed" and hidden, "steps": result.steps,
                     "seconds": result.seconds, "cost_usd": round(result.cost, 5)})
    return rows
