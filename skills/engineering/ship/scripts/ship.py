#!/usr/bin/env python3
"""The facts /yoshino:ship acts on. Standard library only.

Usage:
  python3 -I ship.py start [PR]
  python3 -I ship.py check PR --until TIME [--bot NAME]...

start  Prints as JSON what an idempotent start needs: the repository, its
       default branch, the gh account, the current branch, uncommitted files,
       unpushed commits, the pull request, and the deadline of a watch started
       now. PR is a number or URL; without it, the current branch's pull
       request.
check  Looks at the pull request once and prints as JSON how the watch
       stands. TIME is the deadline (ISO 8601). Each --bot names a bot whose
       comments the watch reads. The exit status says which:
         0   quiet: nothing to act on
         3   events: CI failures on the head, a conflict, unanswered comments
         10  merged    11  closed    12  expired
         1   an error, on stderr     2   a bad argument

Both only read `git` and `gh`. Pushing, opening the pull request and replying
are the agent's.
"""
import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta


class Fail(Exception):
    """An error to print to the user, then exit 1."""


def git(*args: str) -> str:
    r = subprocess.run(["git", "-c", "core.quotePath=false", *args],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise Fail(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def gh_text(*args: str) -> str:
    try:
        r = subprocess.run(["gh", *args], capture_output=True, text=True)
    except FileNotFoundError:
        raise Fail("gh is not installed")
    if r.returncode != 0:
        raise Fail(f"gh {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def gh(*args: str):
    return json.loads(gh_text(*args))


def gh_list(path: str) -> list[dict]:
    """Every item of a REST list. `gh api --paginate` prints one JSON array
    per page, back to back."""
    text = gh_text("api", "--paginate", path)
    decoder = json.JSONDecoder()
    items: list[dict] = []
    i = 0
    while True:
        while i < len(text) and text[i].isspace():
            i += 1
        if i == len(text):
            return items
        page, i = decoder.raw_decode(text, i)
        items.extend(page)


def current_branch() -> str | None:
    r = subprocess.run(["git", "symbolic-ref", "--quiet", "--short", "HEAD"],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def uncommitted() -> list[dict]:
    """`git status --porcelain` entries: staged, unstaged and untracked."""
    raw = git("status", "--porcelain=v1", "-z").split("\0")
    found: list[dict] = []
    i = 0
    while i < len(raw) - 1:
        entry = raw[i]
        found.append({"status": entry[:2], "path": entry[3:]})
        i += 2 if entry[0] in "RC" else 1  # a rename's old path follows
    return found


def is_commit(sha: str) -> bool:
    return subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"],
                          capture_output=True).returncode == 0


def unpushed(pr_head: str | None) -> list[dict]:
    """Commits on HEAD that no remote-tracking branch has, nor the pull
    request's head on GitHub (which another clone may have pushed)."""
    exclude = [f"^{pr_head}"] if pr_head and is_commit(pr_head) else []
    out = git("log", "--reverse", "--format=%H%x00%s", "HEAD", *exclude, "--not", "--remotes")
    return [dict(zip(("sha", "subject"), line.split("\0", 1)))
            for line in out.splitlines()]


# ---------------------------------------------------------------- start

WATCH = timedelta(days=7)
PR_FIELDS = "number,url,state,isDraft,author,headRefName,baseRefName,headRefOid"
PR_ARG = re.compile(r"#?\d+|https://github\.com/[\w.-]+/[\w.-]+/pull/\d+/?")


def branch_pr(branch: str) -> dict | None:
    """The open pull request from this repository's branch. A merged or closed
    one, or one from a fork's branch of the same name, is not it."""
    prs = gh("pr", "list", "--head", branch, "--state", "all",
             "--json", f"{PR_FIELDS},isCrossRepository")
    return next((p for p in prs if p["state"] == "OPEN" and not p["isCrossRepository"]), None)


def pr_repo(url: str) -> str:
    """`owner/name` from a pull request URL."""
    return "/".join(url.split("/")[3:5])


def viewer() -> str:
    """The login of the account gh acts as."""
    return gh("api", "user")["login"]


def same(a: str, b: str) -> bool:
    """GitHub logins and repository names ignore case."""
    return a.lower() == b.lower()


def pr_arg(value: str) -> str:
    if not PR_ARG.fullmatch(value):
        raise argparse.ArgumentTypeError(
            f"{value!r} is not a PR number or URL (https://github.com/<owner>/<repo>/pull/<n>)")
    return value.lstrip("#")


def start(target: str | None) -> dict:
    repo = gh("repo", "view", "--json", "nameWithOwner,defaultBranchRef")
    login = viewer()
    branch = current_branch()
    if target:
        pr = gh("pr", "view", target, "--json", PR_FIELDS)
    else:
        pr = branch_pr(branch) if branch else None
    checked_out = bool(pr and branch == pr["headRefName"]
                       and same(pr_repo(pr["url"]), repo["nameWithOwner"]))
    return {
        "repo": repo["nameWithOwner"],
        "default_branch": repo["defaultBranchRef"]["name"],
        "viewer": login,
        "branch": branch,
        "uncommitted": uncommitted(),
        "unpushed": unpushed(pr["headRefOid"] if checked_out else None),
        "pr": pr and {
            "number": pr["number"],
            "url": pr["url"],
            "state": pr["state"],
            "draft": pr["isDraft"],
            "author": pr["author"]["login"],
            "head": pr["headRefName"],
            "base": pr["baseRefName"],
            "head_sha": pr["headRefOid"],
            "mine": same(pr["author"]["login"], login),
            "checked_out": checked_out,
        },
        "deadline": (datetime.now().astimezone() + WATCH).isoformat(timespec="seconds"),
    }


# ---------------------------------------------------------------- check

QUIET, EVENTS = 0, 3
ENDED = {"merged": 10, "closed": 11, "expired": 12}
CHECK_FIELDS = "number,url,state,headRefOid,baseRefName,mergeable,statusCheckRollup"


def deadline_arg(value: str) -> datetime:
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not an ISO 8601 time")
    return moment if moment.tzinfo else moment.astimezone()


FAILED_RUN = {"FAILURE", "TIMED_OUT", "STARTUP_FAILURE"}
FAILED_STATUS = {"FAILURE", "ERROR"}
RUN_ID = re.compile(r"/actions/runs/(\d+)")


def ci_failures(rollup: list[dict]) -> list[dict]:
    """The checks that failed on the head commit. A cancelled check is left
    out: a newer push usually cancels it."""
    found: list[dict] = []
    for c in rollup:
        if c.get("__typename") == "StatusContext":
            if c.get("state") in FAILED_STATUS:
                found.append({"event": "ci-failure", "name": c["context"], "workflow": None,
                              "run_id": None, "url": c.get("targetUrl")})
        elif c.get("conclusion") in FAILED_RUN:
            url = c.get("detailsUrl") or ""
            m = RUN_ID.search(url)
            found.append({"event": "ci-failure", "name": c["name"],
                          "workflow": c.get("workflowName") or None,
                          "run_id": int(m.group(1)) if m else None, "url": url or None})
    return found


TRUSTED = {"OWNER", "MEMBER", "COLLABORATOR"}
MARKER = "<!-- yoshino:ship"
MARKED = re.compile(re.escape(MARKER) + r"\b(.*?)-->", re.S)
ANSWERS = re.compile(r"\b(conversation|inline|review):(\d+)\b")


def marker(kind: str, comment_id: int) -> str:
    """The marker a reply carries to answer one comment; MARKED and ANSWERS
    read it back."""
    return f"{MARKER} answers={kind}:{comment_id} -->"


def heard(c: dict, bots: list[str]) -> bool:
    """Whether the watch reads this author: a person with write access, or a
    bot the user named (with or without its `[bot]` suffix)."""
    login = c["user"]["login"]
    if c["user"].get("type") == "Bot":
        return any(same(login, b) or same(login, f"{b}[bot]") for b in bots)
    return c.get("author_association") in TRUSTED


def answered(items: list[dict], viewer: str) -> set[tuple[str, int]]:
    """The comments a marked reply from the gh account answers. Markers from
    anyone else answer nothing, so a stranger cannot hide a comment."""
    done: set[tuple[str, int]] = set()
    for c in items:
        if same(c["user"]["login"], viewer):
            for m in MARKED.finditer(c.get("body") or ""):
                done.update((kind, int(n)) for kind, n in ANSWERS.findall(m.group(1)))
    return done


def comment_events(repo: str, number: int, bots: list[str]) -> list[dict]:
    """Unanswered comments the watch reads: conversation comments, comments
    on a line, and review bodies, in that order."""
    path = f"repos/{repo}"
    conversation = gh_list(f"{path}/issues/{number}/comments?per_page=100")
    inline = gh_list(f"{path}/pulls/{number}/comments?per_page=100")
    reviews = [r for r in gh_list(f"{path}/pulls/{number}/reviews?per_page=100")
               if r.get("state") not in ("PENDING", "DISMISSED")]
    done = answered(conversation + inline + reviews, viewer())

    def event(kind: str, c: dict, **extra) -> dict | None:
        body = c.get("body") or ""
        if not body.strip() or MARKER in body or (kind, c["id"]) in done or not heard(c, bots):
            return None
        return {"event": "comment", "kind": kind, "id": c["id"], **extra,
                "author": c["user"]["login"], "body": body, "url": c["html_url"],
                "marker": marker(kind, c["id"])}

    found = [event("conversation", c) for c in conversation]
    found += [event("inline", c, thread=c.get("in_reply_to_id") or c["id"], path=c.get("path"),
                    line=c.get("line") or c.get("original_line"))
              for c in inline]
    found += [event("review", c, state=c["state"]) for c in reviews]
    return [e for e in found if e]


def check(target: str, until: datetime, bots: list[str]) -> tuple[int, dict]:
    pr = gh("pr", "view", target, "--json", CHECK_FIELDS)
    url = pr["url"]
    if pr["state"] in ("MERGED", "CLOSED"):
        status = pr["state"].lower()
        return ENDED[status], {"status": status, "pr": url}
    if datetime.now().astimezone() >= until:
        return ENDED["expired"], {"status": "expired", "pr": url}
    events = ci_failures(pr["statusCheckRollup"] or [])
    if pr["mergeable"] == "CONFLICTING":
        events.append({"event": "conflict", "base": pr["baseRefName"]})
    events += comment_events(pr_repo(url), pr["number"], bots)
    if not events:
        return QUIET, {"status": "quiet", "pr": url}
    return EVENTS, {"status": "events", "pr": url, "head": pr["headRefOid"], "events": events}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="ship.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("start")
    p.add_argument("pr", nargs="?", type=pr_arg)
    p = commands.add_parser("check")
    p.add_argument("pr", type=pr_arg)
    p.add_argument("--until", required=True, type=deadline_arg)
    p.add_argument("--bot", action="append", default=[])
    args = parser.parse_args(argv)
    try:
        if args.command == "start":
            code, out = 0, start(args.pr)
        else:
            code, out = check(args.pr, args.until, args.bot)
    except Fail as e:
        print(f"ship: {e}", file=sys.stderr)
        return 1
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
