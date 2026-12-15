This step is clarify. Follow `/speckit-clarify` (`.claude/skills/speckit-clarify/SKILL.md`) to find what the spec in `{{specs}}/spec.md` leaves open, but do not wait for answers in this conversation: a person answers later.

Look before you ask: an answer already in the request, the spec or the code is not a question. Ask only what changes what a person sees or does: names, messages, required fields, what happens on bad input. Five questions at most, each with the answer you would pick.

If nothing important is open, end with {"verdict": "done", "note": "nothing to ask"}.
Otherwise end your reply with one line of JSON, the questions numbered in the note: {"verdict": "asked", "note": "1. ... (I would pick ...) 2. ..."}
