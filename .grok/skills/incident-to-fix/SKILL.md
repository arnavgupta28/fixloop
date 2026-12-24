---
name: incident-to-fix
description: Turn a bug report or production incident into a small, tested fix that a person approves.
when-to-use: The user reports an incident, a regression or a failing test and wants it fixed.
argument-hint: "<what went wrong>"
---

# Incident to fix

1. **Reproduce.** Run the test suite. If nothing fails, write one failing test that shows the incident, show it to the
   user and get their agreement before going on.
2. **Find the cause.** Read the failing output, then the code it points to. State the root cause in one sentence, and
   say whether it is code, data, configuration or a wrong test.
3. **Fix it.** Make the smallest change that is right for every input. Never edit an agreed test, and never
   special-case its values.
4. **Verify.** Run the full suite again. Then try two inputs the tests don't cover.
5. **Stop for approval.** Show the diff, root cause, test result and remaining risk. Do not commit, push or deploy
   until the user approves.

If three attempts fail, stop and report what you ruled out.
