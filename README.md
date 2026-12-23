# Spec Kit on the factory

A configuration that runs [GitHub Spec Kit](https://github.com/github/spec-kit)'s steps on the open-source [factory](https://github.com/Code-My-Spec/factory) engine, against your own app.

Spec Kit is GitHub's, MIT licensed. This repository is only a factory configuration that drives it: a routing (`factory.json`), a step runner (`step.py`) and short prompts. Nothing from Spec Kit is copied in here; the `kit` step runs `specify init` in your app. CodeMySpec is not built on Spec Kit.

New to the idea? Read [what a software factory is](https://codemyspec.com/blog/software-factory). For CodeMySpec's own line on the same engine, see the [CodeMySpec harness](https://github.com/Code-My-Spec/codemyspec-harness).

## What it does

You order a feature in plain words. The factory builds it in a git worktree of your app, on the branch `feature/<key>`:

| Step | Who | What |
|---|---|---|
| copy | script | Makes the worktree and branch. |
| kit | script | Runs `specify init` if the app has no `.specify/` yet, and commits it. |
| specify | builder | `/speckit-specify` on your request. Writes `specs/<key>/spec.md`. |
| interview | builder, then you | `/speckit-clarify`, but the questions wait for you. Nothing open, and it moves on. |
| plan | builder | `/speckit-plan`, with every word a user will see fixed in the plan. |
| review | reviewer | A second agent checks the plan against your words. Failed goes back to plan. |
| tests | tester | A different agent writes acceptance tests from the spec and plan, before anything is built. They must fail. |
| tasks | builder | `/speckit-tasks`. |
| dispute | tester | Only when the builder disputes a test: the tester corrects it or refuses. |
| implement | builder | `/speckit-implement`. The builder cannot change the tests; anything it changes there is put back. It may dispute a test instead. |
| run | script | Your test command. Failed goes back to implement. |
| certify | script | Merges your base branch in, then your whole check. Failed goes back to implement. |
| demo | agent | Tries the feature the way a person would and writes a demo for you. |
| approve | you | Approve, or reject with a note and it goes back to implement. |

The builder keeps one conversation from specify to implement; the tester keeps its own. Loops are bounded (`rounds`, `disputes` in `config.json`). Anything no route covers, such as the tests still failing after the last round, goes to hold for you.

## Prerequisites

- [Rust](https://rustup.rs), to build the factory.
- [Claude Code](https://claude.com/claude-code), signed in. To use another agent, change the `AGENT` line in `step.py`.
- Spec Kit's `specify` CLI: `uv tool install specify-cli --from git+https://github.com/github/spec-kit.git@v1.5.1` (see Spec Kit's README for the current release).
- Python 3 (standard library only) and git.
- Your app in a git repository, with a command that runs its tests.

## Run it

Build the engine, next to this folder:

```sh
git clone https://github.com/Code-My-Spec/factory
(cd factory && cargo build --release --workspace)
git clone https://github.com/Code-My-Spec/factory-spec-kit
cd factory-spec-kit
```

Point it at your app in `config.json`:

```json
{
  "app": "../my-app",
  "base": "main",
  "test": "python -m pytest -q",
  "tests": "tests/acceptance"
}
```

- `app`: your app's git repository, relative to this folder.
- `base`: the branch features start from and are merged with at certify.
- `test`: the command that runs your tests, from the app's root. It must exit 0 when they pass. Change it to `npm test`, `mix test`, `go test ./...` or whatever your app uses.
- `tests`: the folder the tester writes in. Only the tester may change it.
- `check`: optional; the whole check at certify (lint, types, the full suite). Empty means `test`.
- `broken`: optional; a pattern in the test output that means a test broke of itself rather than failing for the missing feature. The default is for pytest.
- `model`, `budget`: the Claude model and the most one agent turn may spend, in US dollars.

Start the factory and its workers (`HARNESS=` if your engine is somewhere other than `../factory`):

```sh
./up
```

One feature is built at a time, and it keeps its place while it waits for you. The others wait in `orders`. To build more at once, raise `count` in `factory.json`.

Order a feature, in another terminal. The key names the branch and the spec folder; the note is your request:

```sh
curl -X POST localhost:7880/travelers \
  -d '{"kind": "feature", "key": "delete-note", "station": "orders",
       "note": "Let me delete a note by its number. The other notes keep their order."}'
```

See where it is:

```sh
curl -s localhost:7880/travelers/delete-note | python3 -m json.tool
```

## Answer, approve, reject

If the interview has questions, they are in the `questions` evidence and in `work/delete-note.state/questions.md`. Answer them:

```sh
curl -X POST localhost:7880/travelers/delete-note/evidence \
  -d '{"evidence": [{"name": "interview", "verdict": "answered", "note": "1. Yes. 2. Say: No note 5."}]}'
```

Send `"verdict": "done"` instead to go on without answering; the spec stays as it is.

When the tests pass, it stops at approve. Read the demo at `work/delete-note.state/demo.md` and try the branch in `work/delete-note`. Then approve:

```sh
curl -X POST localhost:7880/travelers/delete-note/evidence \
  -d '{"evidence": [{"name": "approve", "verdict": "done"}]}'
```

Or reject it, saying what is wrong, and it goes back to the builder:

```sh
curl -X POST localhost:7880/travelers/delete-note/evidence \
  -d '{"evidence": [{"name": "approve", "verdict": "rejected", "note": "Deleting the last note should say the list is empty."}]}'
```

Approved, the branch is yours to merge: `git -C ../my-app merge feature/delete-note`, then `git -C ../my-app worktree remove "$PWD/work/delete-note"`.

At hold, read the last evidence, put it right, and send it back with `{"name": "fix", "verdict": "done", "note": "what to do differently"}`. It starts the station again, skipping the steps already done.

## Files

- `factory.json`: the stocks, the line, the workflow and the routing for a `feature`.
- `step.py`: runs each step. Prints a verdict; no verdict means it waits for you.
- `prompts/`: one short prompt per agent step.
- `config.json`: your app and its test command.
- `work/`: the worktrees and what the line keeps about each feature (agent sessions, the last test run, costs, the demo). Not committed.

## License

[Apache-2.0](LICENSE), to match the factory. [Spec Kit](https://github.com/github/spec-kit) is MIT licensed by GitHub.
