This step is plan. Run `/speckit-plan` (`.claude/skills/speckit-plan/SKILL.md`) for `{{specs}}`. The stack is the app's own: keep to what the code already uses. If `.specify/memory/constitution.md` is still the blank template, skip its checks.

In the plan, fix every word a person will see: each command, page, label, button, message and error, exactly. The tester writes the tests from these words while you build to them, so they cannot change later. Say how the acceptance tests run: `{{test}}`, from the folder `{{tests}}/`.

End your reply with one line of JSON: {"verdict": "done", "note": "<one line>"}
