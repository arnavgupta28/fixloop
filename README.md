# FixLoop

**An incident goes in. A small, tested fix comes out, and a person approves it.**

FixLoop is an incident-to-fix agent on the [Grok API](https://docs.grok.com), plus the same workflow as a
[Grok Build](https://docs.grok.com/build/overview) skill. Python standard library only.

## How it works

1. **Reproduce.** Runs your tests on a scratch copy of the repo. If nothing fails, it stops.
2. **Investigate and edit.** Grok works through five tools: list, read, search, run tests, edit.
3. **Verify.** The harness reruns the tests itself. The model saying "fixed" doesn't count.
4. **Approve.** You see the root cause and the diff. Nothing touches your repo until you type `y`.

Every run writes a JSONL trace with each tool call, tokens, cost and time.

## Guardrails (in the tools, not only the prompt)

- Test files, CI config and agent rules can't be edited.
- Paths outside the repo are refused. `.env` and key files are never copied into the scratch repo.
- API keys and tokens are removed from the environment before tests run.
- If a file changed in your repo during the run, nothing is applied.
- A step limit stops runaway loops.

Tests run as normal processes on your machine, so use FixLoop only on repos you trust, or inside a container.

## Use it

```bash
export XAI_API_KEY="xai-..."
python3 -m fixloop fix path/to/repo --incident "Customers with 20 orders see an empty third page" \
  --test "python3 -m unittest discover -s tests"
```

Set `GROK_MODEL` to change the model (default `grok-4.7`).

**In Grok Build:** copy `.grok/skills/incident-to-fix/` into your repo and run `/incident-to-fix <what went wrong>`.

## Evals

Three seeded bugs: a pagination off-by-one, state shared between carts, and NULL ordering lost in a migration. Each has
hidden tests the agent never sees, which catch fixes that only satisfy the visible ones.

```bash
python3 -m fixloop eval             # scores Grok, needs XAI_API_KEY
python3 -m fixloop eval --scripted  # replays reference fixes offline to check the harness
```

CI runs the unit tests and the scripted check. Scripted results say nothing about model quality; live Grok scores
aren't published here yet.

## License

MIT
