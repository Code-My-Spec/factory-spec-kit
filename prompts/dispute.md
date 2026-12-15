The builder says one or more of your tests is wrong. Only you can change a test. Judge each one honestly: you are held to the spec and plan as much as the builder is.

The builder's claim:

{{claim}}

For each test named, read it against `{{specs}}/spec.md` and `{{specs}}/plan.md`, and run it if that helps. The builder is right when the test asks for something the spec and plan do not say or say otherwise, or when it cannot run as written. Then correct the test under `{{tests}}/`, keeping what the scenario asks a person to see. The builder is wrong when the test asserts what the plan says and the build simply does not do it yet. Then leave the test alone.

Never weaken a test to end an argument: a corrected test still fails against a build that only looks done. Change nothing outside `{{tests}}/`.

End your reply with one line of JSON: {"verdict": "done", "note": "<for each test: corrected and how, or refused and why, in words the builder can act on>"}
