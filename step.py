"""Does one step of a feature, as the factory's `perform` hook.

In, on stdin:  {"step": {"name", ...}, "traveler": {"key", "note", "evidence", ...}}
Out, on stdout: {"verdict", "note", "evidence"}. No verdict means a person answers first.

Each feature is built in its own git worktree of your app, work/<key>, on the
branch feature/<key>. What the line keeps about it (agent sessions, test runs,
the demo) is in work/<key>.state/. Python standard library only.
"""
import json, os, pathlib, re, shlex, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / os.environ.get("SPEC_KIT_CONFIG", "config.json")).read_text())
APP = (ROOT / CONFIG["app"]).resolve()
TESTS = CONFIG["tests"].strip("/")
ROUNDS, DISPUTES = CONFIG.get("rounds", 3), CONFIG.get("disputes", 2)

# Swap in any agent here. It is given the prompt on stdin and runs in the feature's worktree.
AGENT = ["claude", "-p", "--model", CONFIG.get("model", "sonnet"), "--output-format", "json",
         "--setting-sources", "project", "--strict-mcp-config", "--max-budget-usd", str(CONFIG.get("budget", 5)),
         "--permission-mode", "acceptEdits", "--allowedTools", "Bash,Read,Write,Edit,Glob,Grep,Skill"]

DONE = {"verdict": "done"}
# A step that ended done on an earlier visit to the station is not done again.
ONCE = {"copy", "kit", "specify", "interview", "plan", "review", "tests", "tasks"}


class Broken(Exception):
    """Something no step can put right. The feature goes to hold with this as the reason."""


def sh(cmd, cwd, check=True, timeout=1800):
    out = subprocess.run(cmd, cwd=cwd, shell=isinstance(cmd, str), capture_output=True, text=True, timeout=timeout)
    if check and out.returncode != 0:
        raise Broken(f"{cmd if isinstance(cmd, str) else ' '.join(map(str, cmd))} failed: {(out.stderr or out.stdout).strip()[-1500:]}")
    return out


def tail(text, lines=60, chars=4000):
    return "\n".join(text.strip().splitlines()[-lines:])[-chars:]


class Feature:
    def __init__(self, traveler):
        self.t, self.key = traveler, traveler["key"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", self.key):
            raise Broken(f"a feature's key is lowercase letters, digits and dashes, and {self.key!r} is not")
        self.dir = ROOT / "work" / self.key
        self.state = ROOT / "work" / f"{self.key}.state"
        self.state.mkdir(parents=True, exist_ok=True)
        self.request = traveler.get("note") or self.key.replace("-", " ")
        self.evidence = traveler.get("evidence", [])
        arrived = [i for i, e in enumerate(self.evidence) if e["name"] == "arrived"]
        self.visit = self.evidence[arrived[-1] + 1:] if arrived else self.evidence

    def latest(self, name, ev=None):
        return next((e for e in reversed(ev if ev is not None else self.evidence) if e["name"] == name), None)

    def count(self, name, verdict):
        return sum(e["name"] == name and e["verdict"] == verdict for e in self.visit)

    def git(self, *args, check=True):
        return sh(["git", *args], self.dir, check=check).stdout.strip()

    def head(self):
        return self.git("rev-parse", "HEAD")

    def commit(self, message):
        self.git("add", "-A")
        if self.git("status", "--porcelain"):
            self.git("commit", "-q", "-m", message)

    def changed(self, since):
        """Files changed since a commit, committed or not."""
        self.git("add", "-A")
        return [f for f in self.git("diff", "--name-only", since).splitlines() if f]

    def ours(self, path):
        return path == TESTS or path.startswith(TESTS + "/")

    def put_back(self, since, keep):
        """Undoes every change since a commit to files `keep` says are not the agent's to change."""
        wrong = [f for f in self.changed(since) if not keep(f)]
        for f in wrong:
            if sh(["git", "cat-file", "-e", f"{since}:{f}"], self.dir, check=False).returncode == 0:
                self.git("checkout", since, "--", f)
            else:
                self.git("rm", "-q", "-f", "--cached", f)
                (self.dir / f).unlink(missing_ok=True)
        return wrong

    def test(self, cmd=None):
        """Runs the app's tests in the worktree. Returns (passed, output)."""
        out = sh(cmd or CONFIG["test"], self.dir, check=False)
        text = out.stdout + out.stderr
        (self.state / "last-run.log").write_text(text)
        return out.returncode == 0, text

    def prompt(self, name, **parts):
        text = (ROOT / "prompts" / f"{name}.md").read_text()
        parts = {"key": self.key, "request": self.request, "specs": f"specs/{self.key}", "tests": TESTS,
                 "test": CONFIG["test"], "rounds": ROUNDS, **parts}
        return re.sub(r"\{\{(\w+)\}\}", lambda m: str(parts[m.group(1)]), text)

    def agent(self, prompt, role=None):
        """One agent turn in the worktree. A role carries its conversation from step to step."""
        sessions = self.state / "sessions.json"
        known = json.loads(sessions.read_text()) if sessions.exists() else {}
        cmd = AGENT + (["--resume", known[role]] if role in known else [])
        env = {**os.environ, "SPECIFY_FEATURE_DIRECTORY": f"specs/{self.key}"}
        out = subprocess.run(cmd, cwd=self.dir, input=prompt, capture_output=True, text=True, env=env, timeout=3600)
        try:
            said = json.loads(out.stdout)
            reply = said.get("result") or ""
            with open(self.state / "costs.log", "a") as log:
                log.write(f"{os.environ.get('FACTORY_STEP')} {role or '-'} ${said.get('total_cost_usd') or 0:.2f} {said.get('duration_ms', 0) // 1000}s\n")
            if role and said.get("session_id"):
                sessions.write_text(json.dumps({**known, role: said["session_id"]}))
            if said.get("is_error"):
                raise Broken(f"the agent failed: {reply or said.get('subtype')}"[-1500:])
        except ValueError:  # an agent that prints plain text
            reply = out.stdout
        if out.returncode != 0 and not reply:
            raise Broken(f"the agent ended with {out.returncode}: {tail(out.stderr or out.stdout, 20)}")
        return verdict_of(reply)


def verdict_of(reply):
    """The agent's last line of JSON with a verdict in it."""
    for line in reversed(reply.strip().splitlines()):
        m = re.search(r"\{.*\}", line)
        if m:
            try:
                said = json.loads(m.group(0))
            except ValueError:
                continue
            if isinstance(said, dict) and said.get("verdict"):
                return {"verdict": str(said["verdict"]), "note": str(said.get("note") or ""), "reply": reply[: reply.rfind(line)].strip()}
    return {"verdict": "unclear", "note": "The agent gave no verdict. Its reply ended:\n" + tail(reply, 15), "reply": reply}


# ---- steps

def copy(f):
    if not (f.dir / ".git").exists():
        sh(["git", "worktree", "add", "-q", "-b", f"feature/{f.key}", str(f.dir), CONFIG.get("base", "main")], APP)
    return {"verdict": "done", "evidence": [{"name": "worktree", "verdict": "done", "pointer": str(f.dir)}]}


def kit(f):
    if (f.dir / ".specify").exists():
        return {"verdict": "done", "note": "the app already has Spec Kit"}
    sh(shlex.split(CONFIG.get("specify", "specify")) + ["init", "--here", "--force", "--non-interactive", "--integration", "claude", "--script", "sh"], f.dir)
    f.commit("Add Spec Kit")
    return {"verdict": "done", "note": "Spec Kit was added to the app"}


def specify(f):
    said = f.agent(f.prompt("specify"), "builder")
    if not (f.dir / f"specs/{f.key}/spec.md").exists():
        return {"verdict": "failed", "note": f"no specs/{f.key}/spec.md was written. {said['note']}"}
    f.commit(f"Specify {f.key}")
    return said


def interview(f):
    last = f.latest("interview", f.visit)
    if last and last["verdict"] == "answered":
        said = f.agent(f.prompt("record", answers=last.get("note") or "(no answers given)"), "builder")
        f.commit(f"Record the answers for {f.key}")
        return said
    said = f.agent(f.prompt("interview"), "builder")
    if said["verdict"] != "asked":
        f.commit(f"Clarify {f.key}")
        return said
    # Waits for the person: they answer with verdict "answered", or "done" to skip.
    (f.state / "questions.md").write_text(said["note"] + "\n")
    return {"evidence": [{"name": "questions", "verdict": "asked", "note": said["note"], "pointer": str(f.state / "questions.md")}]}


def plan(f):
    review = f.latest("review", f.visit)
    if review and review["verdict"] == "failed":
        said = f.agent(f.prompt("replan", review=review.get("note", "")), "builder")
    else:
        said = f.agent(f.prompt("plan"), "builder")
    f.commit(f"Plan {f.key}")
    return said


def review(f):
    if f.count("review", "failed") >= ROUNDS:
        return {"verdict": "spent", "note": f"the plan still fails review after {ROUNDS} rounds"}
    said = f.agent(f.prompt("review"))
    return said if said["verdict"] in ("done", "failed") else {**said, "verdict": "failed"}


def tests(f):
    if f.count("tests", "again") >= ROUNDS:
        last = f.latest("tests", f.visit)
        return {"verdict": "unsound", "note": f"the tests are still not sound after {ROUNDS} tries. Last: {last.get('note', '')}"}
    last = f.latest("tests", f.visit)
    why = f"You were sent back: {last['note']}\n\n" if last and last["verdict"] == "again" else ""
    before = f.head()
    said = f.agent(why + f.prompt("tests"), "tester")
    undone = f.put_back(before, f.ours)
    f.commit(f"Acceptance tests for {f.key}")
    wrote = [p for p in f.changed(before) if f.ours(p)]
    note = said["note"] + (f"\nPut back, outside {TESTS}: {', '.join(undone)}" if undone else "")
    if not wrote and not (f.dir / TESTS).exists():
        return {"verdict": "again", "note": f"no tests were written in {TESTS}/"}
    passed, output = f.test()
    if passed:
        if said["verdict"] == "met":
            return {"verdict": "done", "note": "the app already does what the spec asks: " + note}
        return {"verdict": "again", "note": "the tests all pass before anything is built, so they check nothing new. Make them assert what the spec asks for and the app does not do yet."}
    broken = CONFIG.get("broken") and re.search(CONFIG["broken"], output)
    if broken:
        return {"verdict": "again", "note": f"the tests break of themselves ({broken.group(0)}), not because the feature is missing. Put that right. The run ended:\n{tail(output, 30)}"}
    return {"verdict": "done", "note": "the tests fail, as they should before the build. " + note}


def tasks(f):
    said = f.agent(f.prompt("tasks"), "builder")
    f.commit(f"Tasks for {f.key}")
    return said


def open_dispute(f):
    for e in reversed(f.visit):
        if e["name"] == "ruling":
            return None
        if e["name"] == "implement" and e["verdict"] == "disputed":
            return e
    return None


def dispute(f):
    claim = open_dispute(f)
    if not claim:
        return {"verdict": "done", "note": "nothing is disputed"}
    before = f.head()
    said = f.agent(f.prompt("dispute", claim=claim.get("note", "")), "tester")
    f.put_back(before, f.ours)
    f.commit(f"Rule on a disputed test for {f.key}")
    changed = [p for p in f.changed(before) if f.ours(p)]
    ruling = "upheld" if changed else "refused"
    note = (f"The tester upheld the dispute and changed {', '.join(changed)}: " if changed else "The tester refused the dispute, and the tests stand: ") + said["note"]
    return {"verdict": "done", "note": note, "evidence": [{"name": "ruling", "verdict": ruling, "note": note}]}


def told(f):
    """What the builder should hear since its last turn: failed runs and checks, rulings, the person's words."""
    ev = f.evidence
    last = max((i for i, e in enumerate(ev) if e["name"] == "implement"), default=-1)
    said = []
    for e in ev[last + 1:]:
        if e.get("note") and (e["name"] == "ruling" or e["name"] == "fix" or (e["name"] in ("run", "certify", "demo", "approve") and e["verdict"] != "done")):
            said.append(f"{e['name']} ({e['verdict']}): {e['note']}")
    return "\n\n".join(said) or "Nothing. This is your first turn at implement."


def implement(f):
    left = DISPUTES - f.count("implement", "disputed")
    before = f.head()
    said = f.agent(f.prompt("implement", told=told(f), disputes=left), "builder")
    undone = f.put_back(before, lambda p: not f.ours(p))
    f.commit(f"Implement {f.key}")
    note = said["note"] + (f"\nThe tests are the tester's; put back: {', '.join(undone)}" if undone else "")
    if said["verdict"] == "disputed" and left > 0:
        return {"verdict": "disputed", "note": note}
    return {"verdict": "done", "note": note}


def run(f):
    passed, output = f.test()
    if passed:
        return {"verdict": "done", "note": tail(output, 3)}
    if f.count("run", "failed") >= ROUNDS - 1:
        return {"verdict": "spent", "note": f"the tests still fail after {ROUNDS} rounds of fixes:\n{tail(output)}"}
    return {"verdict": "failed", "note": f"fix round {f.count('run', 'failed') + 1} of {ROUNDS}. The tests failed:\n{tail(output)}"}


def certify(f):
    """The whole check, with the latest base merged in first."""
    base = CONFIG.get("base", "main")
    f.git("merge", "-q", "--no-edit", base, check=False)
    if sh(["git", "diff", "--name-only", "--diff-filter=U"], f.dir).stdout.strip():
        f.git("merge", "--abort", check=False)
        return {"verdict": "failed", "note": f"{base} has moved on and does not merge cleanly. Merge {base} into this branch, resolve the conflicts and commit."}
    passed, output = f.test(CONFIG.get("check") or CONFIG["test"])
    if passed:
        return {"verdict": "done", "note": tail(output, 3)}
    return {"verdict": "failed", "note": f"the whole check failed with {base} merged in:\n{tail(output)}"}


def demo(f):
    out = f.state / "demo.md"
    said = f.agent(f.prompt("demo", base=CONFIG.get("base", "main")))
    out.write_text(said["reply"] + "\n")
    verdict = "failed" if said["verdict"] == "failed" else "done"
    return {"verdict": verdict, "note": said["note"], "evidence": [{"name": "shown", "verdict": "done", "pointer": str(out)}]}


def approve(f):
    note = f"Read {f.state / 'demo.md'}, try branch feature/{f.key} in {f.dir}, then approve or reject."
    return {"evidence": [{"name": "ready", "verdict": "done", "note": note, "pointer": str(f.dir)}]}


STEPS = {s.__name__: s for s in (copy, kit, specify, interview, plan, review, tests, tasks, dispute, implement, run, certify, demo, approve)}


def main():
    work = json.load(sys.stdin)
    name = work["step"]["name"]
    if name not in STEPS:  # fix, at hold: a person puts it right
        return {}
    f = Feature(work["traveler"])
    earlier = f.evidence[:len(f.evidence) - len(f.visit)]
    if name in ONCE and any(e["name"] == name and e["verdict"] == "done" for e in earlier):
        return {"verdict": "done", "note": "done on an earlier visit"}
    return STEPS[name](f)


if __name__ == "__main__":
    try:
        said = main()
    except Broken as why:
        said = {"verdict": "broken", "note": str(why)}
    except subprocess.TimeoutExpired as why:
        said = {"verdict": "broken", "note": f"timed out: {why}"}
    said.pop("reply", None)
    print(json.dumps(said))
