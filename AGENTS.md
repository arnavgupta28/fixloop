# Rules for coding agents in this repo

- Standard library only. Python 3.10+.
- Run `python3 -m unittest discover -s tests` before you say a change is done.
- The harness decides whether an incident is fixed, never the model. Keep that check in `fixloop/agent.py`.
- Nothing writes to the target repo except `Workspace.apply`, after a person approves.
- A new eval case needs an incident, a failing visible test, a hidden test and a reference fix.
- Never publish scripted eval results as model results.
