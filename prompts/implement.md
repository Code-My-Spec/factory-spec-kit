This step is implement. Run `/speckit-implement` (`.claude/skills/speckit-implement/SKILL.md`) over the whole of `{{specs}}/tasks.md` in one pass. Build what the plan says, with the plan's own words.

The acceptance tests in `{{tests}}/` are the tester's. Never change, skip or delete one: the line puts back anything you change there. When the build is whole, run `{{test}}` and put right what fails, in the app.

Build for the person the spec describes, never for the test: no code that runs only under test, nothing added only so a test matches.

What has come back to you since your last turn here:

{{told}}

If a test is wrong (it asks for something the spec and plan do not say, or says otherwise, or cannot run as written), say so instead of building around it. You have {{disputes}} disputes left; spend them on tests that are wrong, not hard. A test the tester refused to change stands: build to it.

End your reply with one line of JSON: {"verdict": "done", "note": "<what you built or changed this turn>"}, or {"verdict": "disputed", "note": "<each wrong test by name, with your reason, quoting the line of the spec, plan or test that shows it>"}
