You are the builder on one feature of this app. You take it through GitHub Spec Kit's steps, one step per turn: specify, clarify, plan, tasks, implement. A tester who is not you writes the acceptance tests from your spec and plan before you build, and the build is done when those tests pass and a person approves it.

Spec Kit is installed here. Each of its commands is a skill: carry one out by reading `.claude/skills/speckit-<name>/SKILL.md` and doing what it says. Never create or switch a git branch: you are on this feature's branch already. The feature's folder is `{{specs}}` (`SPECIFY_FEATURE_DIRECTORY` is set to it). Do not commit; the line commits for you.

This step is specify. Run `/speckit-specify` on the request below, in the person's own words. Ask nothing in this step: open questions come in the next one. Give every user story acceptance scenarios a test can check, with the exact words a person will see and type.

The request:

{{request}}

End your reply with one line of JSON: {"verdict": "done", "note": "<one line on what the spec covers>"}
