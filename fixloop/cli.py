import argparse
import json
import sys
import time
from pathlib import Path

from .agent import run
from .client import GrokClient, GrokError
from .evals import ScriptedClient, evaluate
from .workspace import Workspace


def main(argv=None):
    parser = argparse.ArgumentParser(prog="fixloop", description="Incident-to-fix agent on the Grok API.")
    sub = parser.add_subparsers(dest="command", required=True)
    fix = sub.add_parser("fix", help="Fix one incident in a repo")
    fix.add_argument("repo")
    fix.add_argument("--incident", required=True, help="What went wrong, or @file to read it from a file")
    fix.add_argument("--test", default=f"{sys.executable} -m unittest discover -s tests", help="Test command")
    fix.add_argument("--max-steps", type=int, default=20)
    ev = sub.add_parser("eval", help="Run the seeded-bug evals")
    ev.add_argument("--scripted", action="store_true", help="Check the harness offline with reference fixes, no model")
    args = parser.parse_args(argv)
    try:
        return _fix(args) if args.command == "fix" else _eval(args)
    except (GrokError, ValueError, OSError, RuntimeError) as err:
        print(f"fixloop: {err}", file=sys.stderr)
        return 2


def _eval(args):
    client = None if args.scripted else GrokClient()
    rows = evaluate(lambda spec: ScriptedClient(spec["reference_fix"]) if args.scripted else client)
    print("SCRIPTED: checks the harness, not a model" if args.scripted else f"Model: {client.model}")
    for row in rows:
        print(json.dumps(row))
    passed = sum(r["passed"] for r in rows)
    print(f"{passed}/{len(rows)} passed")
    return 0 if passed == len(rows) else 1


def _fix(args):
    incident = Path(args.incident[1:]).read_text() if args.incident.startswith("@") else args.incident
    client = GrokClient()
    ws = Workspace(args.repo, args.test)
    log = Path.cwd() / ".fixloop" / f"{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    log.parent.mkdir(exist_ok=True)
    try:
        with log.open("w") as out:
            def trace(event):
                out.write(json.dumps(event) + "\n")
                out.flush()
                if event["event"] == "tool":
                    print(f"  {event['step']:>2}. {event['name']}")
            result = run(client, ws, incident, args.max_steps, trace)
        print(f"\n{result.status}: {result.steps} steps, {result.seconds}s, ${result.cost:.4f}. Trace: {log}\n")
        print(result.note, "\n")
        if result.status != "fixed":
            return 1
        print(result.diff)
        if not sys.stdin.isatty() or input("Apply this diff to the repo? [y/N] ").strip().lower() != "y":
            print("Not applied.")
            return 0
        ws.apply()
        print("Applied.")
        return 0
    finally:
        ws.close()
