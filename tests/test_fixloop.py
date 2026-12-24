import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

from fixloop.agent import run
from fixloop.client import GrokClient, GrokError, cost_usd
from fixloop.evals import CASES, TEST_CMD, ScriptedClient, evaluate
from fixloop.workspace import ToolError, Workspace

PAGER = CASES / "pagination" / "repo"


class NoOpClient:
    def respond(self, *_):
        return {"id": "x", "output": [{"type": "message", "content": [{"text": "All fixed!"}]}]}


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace(PAGER, TEST_CMD)
        self.addCleanup(self.ws.close)

    def test_blocks_paths_outside_the_repo(self):
        for path in ("../../etc/passwd", "/etc/passwd"):
            with self.assertRaises(ToolError):
                self.ws.read_file(path)

    def test_tests_are_protected(self):
        with self.assertRaises(ToolError):
            self.ws.edit_file("tests/test_pager.py", "2)", "3)")

    def test_edit_needs_a_unique_match(self):
        with self.assertRaises(ToolError):
            self.ws.edit_file("pager.py", "size", "n")

    def test_secrets_are_not_copied_or_passed_to_tests(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, ".env").write_text("X=1")
            show = [sys.executable, "-c", "import os; print(os.environ.get('XAI_API_KEY'))"]
            with mock.patch.dict(os.environ, {"XAI_API_KEY": "sk-test"}):
                ws = Workspace(d, show)
                self.addCleanup(ws.close)
                self.assertEqual(ws.list_files(), "")
                self.assertEqual(ws.test()[1].strip(), "None")

    def test_apply_refuses_when_the_repo_moved(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d, "a.py")
            target.write_text("x = 1\n")
            ws = Workspace(d, "true")
            self.addCleanup(ws.close)
            ws.edit_file("a.py", "1", "2")
            self.assertEqual(target.read_text(), "x = 1\n")
            target.write_text("x = 9\n")
            with self.assertRaises(RuntimeError):
                ws.apply()
            target.write_text("x = 1\n")
            ws.apply()
            self.assertEqual(target.read_text(), "x = 2\n")


class AgentTest(unittest.TestCase):
    def test_model_claiming_success_is_not_enough(self):
        ws = Workspace(PAGER, TEST_CMD)
        self.addCleanup(ws.close)
        self.assertEqual(run(NoOpClient(), ws, "bug").status, "not_fixed")

    def test_passing_repo_is_not_reproduced(self):
        ws = Workspace(PAGER, "true")
        self.addCleanup(ws.close)
        self.assertEqual(run(NoOpClient(), ws, "bug").status, "not_reproduced")

    def test_step_limit(self):
        ws = Workspace(PAGER, TEST_CMD)
        self.addCleanup(ws.close)
        spec = json.loads((CASES / "pagination" / "case.json").read_text())
        self.assertEqual(run(ScriptedClient(spec["reference_fix"]), ws, "bug", max_steps=2).status, "step_limit")

    def test_scripted_evals_pass(self):
        rows = evaluate(lambda spec: ScriptedClient(spec["reference_fix"]))
        self.assertEqual([r["passed"] for r in rows], [True] * 3)

    def test_hidden_tests_catch_an_overfitted_fix(self):
        cheat = {"path": "pager.py", "old": "return total // size + 1", "new": "return 2 if total == 20 else total // size + 1"}
        rows = evaluate(lambda spec: ScriptedClient(cheat if spec["reference_fix"]["path"] == "pager.py" else spec["reference_fix"]))
        row = next(r for r in rows if r["case"] == "pagination")
        self.assertEqual((row["status"], row["passed"]), ("fixed", False))


class ClientTest(unittest.TestCase):
    def test_full_loop_over_http_with_a_retry(self):
        spec = json.loads((CASES / "pagination" / "case.json").read_text())
        script, seen = ScriptedClient(spec["reference_fix"]), []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                seen.append((self.path, self.headers["Authorization"], body))
                if len(seen) == 1:
                    self.send_response(503)
                    self.end_headers()
                    return
                reply = script.respond(body["input"], body["tools"])
                reply["usage"] = {"input_tokens": 100, "output_tokens": 10}
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(reply).encode())

            def log_message(self, *_):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        ws = Workspace(PAGER, TEST_CMD)
        self.addCleanup(ws.close)
        with mock.patch("fixloop.client.time.sleep"):
            result = run(GrokClient("k", f"http://127.0.0.1:{server.server_port}/v1"), ws, spec["incident"])
        self.assertEqual((result.status, result.steps, result.usage["input"]), ("fixed", 5, 500))
        self.assertEqual(seen[0][:2], ("/v1/responses", "Bearer k"))
        self.assertEqual(seen[2][2]["previous_response_id"], "run_tests")
        self.assertEqual(seen[2][2]["input"][0]["type"], "function_call_output")

    def test_key_is_required(self):
        with mock.patch.dict(os.environ, clear=True), self.assertRaises(GrokError):
            GrokClient()

    def test_cost(self):
        self.assertAlmostEqual(cost_usd({"input": 1_000_000, "cached": 500_000, "output": 0}), 1.25)


if __name__ == "__main__":
    unittest.main()
