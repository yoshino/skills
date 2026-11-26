#!/usr/bin/env python3
"""Facts, build and look for a 差分ツアー (diff tour). Standard library only.

Usage:
  python3 -I diff_tour.py facts [TARGET] [--repo DIR] [--base REF]
  python3 -I diff_tour.py build FACTS_JSON DRAFT_HTML
  python3 -I diff_tour.py shoot PLAN_JSON OUT_DIR
  python3 -I diff_tour.py look PAGE_HTML [OUT_DIR]

facts  Read-only. TARGET is a PR number (`49`, `#49`) or URL, a branch name,
       or nothing for the current branch. Prints JSON: base and head SHAs, the
       PR, every changed file with status and line counts, and the one-way door
       candidates with the rule that picked each.
build  Checks the draft against the facts and the repository, fills the holes
       (real diffs, links, line counts, SHAs), draws each Mermaid figure to
       SVG in headless Chrome, and writes the page to
       ~/diff-tours/<repo>/<branch>-<sha>.html, printing its path. On any
       problem it prints every error and exits 1 without writing.
shoot  Runs a plan (references/trying.md) against the app the agent started
       on this machine: logs in, clicks, waits, and saves each screenshot
       into OUT_DIR, printing its path.
look   Screenshots a page in headless Chrome, every fold open, and prints
       segment paths.
"""
import base64
import fcntl
import fnmatch
import hashlib
import html
import json
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import urllib.parse
from pathlib import Path


class Fail(Exception):
    """An error to print to the user, then exit 1."""


# ---------------------------------------------------------------- door rules
#
# The one table of one-way door candidate rules. Pick too much rather than
# too little: the agent clears a false pick with a two-way verdict, but a
# miss rests on the agent noticing it alone. Add a rule each time a miss is
# found in use.
#
#   path     regex on the file path (and the old path of a rename)
#   status   file statuses the rule fires on
#   lines    "+" added or "-" removed lines; with `match`, a regex the line
#            must contain. Line rules skip test files.
#
# Starts with Rails, the first subject.
RULES: list[dict] = [
    {"id": "migration", "about": "migration の追加・変更",
     "path": r"(^|/)db/[^/]*migrate/|(^|/)migrations/"},
    {"id": "schema", "about": "schema の変更",
     "path": r"(^|/)db/[^/]*(schema\.rb|structure\.sql)$|(^|/)schema\.(prisma|sql|graphql)$"},
    {"id": "deleted-file", "about": "ファイルの削除", "status": {"deleted"}},
    {"id": "removed-route", "about": "route や公開 API の定義から消えた行",
     "path": r"(^|/)config/routes(\.rb$|/)|(^|/)routes?\.\w+$|(^|/)routes/"
             r"|openapi|swagger|\.proto$|\.graphql$|(^|/)app/graphql/",
     "status": {"modified", "renamed"}, "lines": "-"},
    {"id": "data-deletion", "about": "データを消す呼び出しの追加", "lines": "+",
     "match": r"\b(delete_all|destroy_all|delete_by|destroy_by|destroy!?|purge(_later)?"
              r"|drop_table|remove_column|remove_reference|FileUtils\.rm\w*|File\.delete)\b"
              r"|\b(DELETE\s+FROM|DROP\s+(TABLE|COLUMN|INDEX|SCHEMA|DATABASE)|TRUNCATE)\b"},
    {"id": "outbound", "about": "外部への送信（メール、webhook、HTTP）の追加", "lines": "+",
     "match": r"\b(deliver_now|deliver_later|ActionMailer|ApplicationMailer|Net::HTTP"
              r"|Faraday|HTTParty|RestClient|Excon|Typhoeus|HTTPX|URI\.open|open-uri"
              r"|[Ww]ebhook|WEBHOOK|axios|requests\.(get|post|put|patch|delete)"
              r"|urllib\.request|httpx|SMTP|smtp)\b|\bfetch\("},
]


def is_test(path: str) -> bool:
    return bool(re.search(
        r"(^|/)(test|tests|spec|specs|__tests__|e2e)/"
        r"|(_test|_spec|\.test|\.spec)\.\w+$|(^|/)test_[^/]*\.py$", path))


def diff_paths(f: dict) -> list[str]:
    """The pathspec for one changed file: both paths of a rename."""
    return [f["old_path"], f["path"]] if f["old_path"] else [f["path"]]


def file_diff(repo: Path, base: str, head: str, f: dict) -> tuple[list[list[int]], list[dict]]:
    """One file's hunks, as [first, last] line ranges at head (a pure removal
    is the line it follows), and its added and removed lines with their line
    numbers (head side for +, base side for -)."""
    out = git(repo, "diff", "-M", "-U0", "--no-color", base, head, "--", *diff_paths(f))
    hunks: list[list[int]] = []
    found: list[dict] = []
    old = new = 0
    for line in out.splitlines():
        m = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,(\d+))? @@", line)
        if m:
            old, new = int(m.group(1)), int(m.group(2))
            count = int(m.group(3) if m.group(3) is not None else 1)
            if f["status"] != "deleted":
                first = max(new, 1)
                hunks.append([first, first + max(count, 1) - 1])
        elif line.startswith("-") and not line.startswith("---"):
            found.append({"side": "-", "line": old, "text": line[1:]})
            old += 1
        elif line.startswith("+") and not line.startswith("+++"):
            found.append({"side": "+", "line": new, "text": line[1:]})
            new += 1
    return hunks, found


def door_candidates(files: list[dict], changed: dict[str, list[dict]]) -> list[dict]:
    """Every (rule, file) pair the rule table picks. `changed` holds each
    file's added and removed lines."""
    found: list[dict] = []
    for f in files:
        for rule in RULES:
            if "status" in rule and f["status"] not in rule["status"]:
                continue
            if "path" in rule and not any(
                    p and re.search(rule["path"], p) for p in (f["path"], f["old_path"])):
                continue
            hits: list[dict] = []
            if "lines" in rule:
                if is_test(f["path"]):
                    continue
                hits = [l for l in changed[f["path"]] if l["side"] == rule["lines"]
                        and l["text"].strip()
                        and re.search(rule.get("match", ""), l["text"])]
                if not hits:
                    continue
            found.append({"id": f"D{len(found) + 1:02d}", "rule": rule["id"],
                          "about": rule["about"], "path": f["path"], "lines": hits})
    return found


# ---------------------------------------------------------------- git

def git(repo: Path, *args: str) -> str:
    r = subprocess.run(
        ["git", "-c", "core.quotePath=false", *args], cwd=repo,
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise Fail(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def rev(repo: Path, ref: str) -> str | None:
    r = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
        cwd=repo, capture_output=True, text=True,
    )
    return r.stdout.strip() if r.returncode == 0 else None


STATUS = {"A": "added", "M": "modified", "D": "deleted", "R": "renamed",
          "C": "added", "T": "modified"}


def changed_files(repo: Path, base: str, head: str) -> list[dict]:
    """Every file changed from base to head; a rename is one file."""
    raw = git(repo, "diff", "-z", "-M", "--name-status", base, head).split("\0")
    files: dict[str, dict] = {}
    i = 0
    while i < len(raw) - 1:
        code = raw[i]
        if code[0] in "RC":
            old, path = raw[i + 1], raw[i + 2]
            i += 3
        else:
            old, path = None, raw[i + 1]
            i += 2
        files[path] = {"path": path, "old_path": old if code[0] == "R" else None,
                       "status": STATUS[code[0]]}
    raw = git(repo, "diff", "-z", "-M", "--numstat", base, head).split("\0")
    i = 0
    while i < len(raw) - 1:
        added, deleted, path = raw[i].split("\t", 2)
        if path:
            i += 1
        else:  # rename: the old and new paths follow as their own fields
            path = raw[i + 2]
            i += 3
        binary = added == "-"
        files[path].update(added=0 if binary else int(added),
                           deleted=0 if binary else int(deleted), binary=binary)
    return sorted(files.values(), key=lambda f: f["path"])


# ---------------------------------------------------------------- facts

def default_base(repo: Path) -> str:
    r = subprocess.run(["git", "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD"],
                       cwd=repo, capture_output=True, text=True)
    candidates = [r.stdout.strip()] if r.returncode == 0 else []
    candidates += ["main", "master"]
    for ref in candidates:
        if ref and rev(repo, ref):
            return ref.removeprefix("refs/remotes/")
    raise Fail("no base branch found (tried origin/HEAD, main, master); pass --base")


PR_ARG = re.compile(r"#?(\d+)|https://github\.com/[\w.-]+/[\w.-]+/pull/(\d+)\S*")
CLOSES = re.compile(
    r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?\s+"
    r"(?:https://github\.com/([\w.-]+/[\w.-]+)/issues/(\d+)|([\w.-]+/[\w.-]+)?#(\d+))")


def gh_pr(repo: Path, arg: str) -> dict:
    try:
        r = subprocess.run(
            ["gh", "pr", "view", arg, "--json",
             "number,url,title,body,baseRefName,headRefName,headRefOid"],
            cwd=repo, capture_output=True, text=True)
    except FileNotFoundError:
        raise Fail("gh is not installed; pass a branch name instead of a PR")
    if r.returncode != 0:
        raise Fail(f"gh pr view {arg}: {r.stderr.strip()}")
    return json.loads(r.stdout)


def closing_refs(body: str, own: str | None) -> list[str]:
    refs: list[str] = []
    for url_repo, url_num, repo_name, num in CLOSES.findall(body or ""):
        other = url_repo or repo_name
        ref = f"#{url_num or num}" if not other or other == own else f"{other}#{url_num or num}"
        if ref not in refs:
            refs.append(ref)
    return refs


def resolve(repo: Path, target: str | None) -> dict:
    """What the target points at now: its kind, branch, head SHA and PR."""
    if target and PR_ARG.fullmatch(target):
        pr = gh_pr(repo, target)
        head = pr["headRefOid"]
        if not rev(repo, head):
            raise Fail(f"PR #{pr['number']} head {head[:12]} is not in the local repo; "
                       f"run `git fetch origin {pr['headRefName']}` and try again")
        return {"kind": "pr", "input": target, "branch": pr["headRefName"],
                "head": head, "pr": pr}
    if target:
        head = rev(repo, target)
        if not head:
            raise Fail(f"no such branch or commit: {target}")
        return {"kind": "branch", "input": target, "branch": target, "head": head, "pr": None}
    r = subprocess.run(["git", "symbolic-ref", "--quiet", "--short", "HEAD"],
                       cwd=repo, capture_output=True, text=True)
    branch = r.stdout.strip() if r.returncode == 0 else "HEAD"
    head = rev(repo, branch)
    if not head:
        raise Fail("the current branch has no commits")
    return {"kind": "current", "input": None, "branch": branch, "head": head, "pr": None}


def repo_info(repo: Path, pr: dict | None) -> dict:
    root = git(repo, "rev-parse", "--show-toplevel").strip()
    github = None
    if pr:
        github = re.sub(r"/pull/\d+.*$", "", pr["url"])
        name = github.rsplit("/", 1)[-1]
    else:
        r = subprocess.run(["git", "remote", "get-url", "origin"], cwd=repo,
                           capture_output=True, text=True)
        url = r.stdout.strip()
        if url:
            name = re.sub(r"\.git$", "", url.rstrip("/")).rsplit("/", 1)[-1].rsplit(":", 1)[-1]
        else:
            common = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
            name = Path(common).parent.name
    return {"root": root, "name": name, "github": github}


def facts(repo: Path, target: str | None, base_ref: str | None) -> dict:
    t = resolve(repo, target)
    pr = t["pr"]
    info = repo_info(repo, pr)
    warnings: list[str] = []
    if pr:
        local = rev(repo, f"refs/heads/{pr['headRefName']}")
        if local and local != t["head"]:
            warnings.append(f"local branch {pr['headRefName']} is at {local[:12]}, "
                            f"PR #{pr['number']} head is {t['head'][:12]}; "
                            "the tour describes the PR head")
        if not base_ref:
            base_ref = next((r for r in (f"origin/{pr['baseRefName']}", pr["baseRefName"])
                             if rev(repo, r)), None)
    base_ref = base_ref or default_base(repo)
    base_tip = rev(repo, base_ref)
    if not base_tip:
        raise Fail(f"no such base: {base_ref}")
    head = t["head"]
    base = git(repo, "merge-base", base_tip, head).strip()
    files = changed_files(repo, base, head)
    if not files:
        raise Fail(f"no changes between {base_ref} and {t['branch']}")
    changed: dict[str, list[dict]] = {}
    for f in files:
        f["hunks"], changed[f["path"]] = file_diff(repo, base, head, f)
    result = {
        "version": 1,
        "repo": info,
        "target": {"kind": t["kind"], "input": t["input"]},
        "branch": t["branch"],
        "pr": pr and {
            "number": pr["number"], "url": pr["url"], "title": pr["title"],
            "body": pr["body"], "closes": closing_refs(pr["body"], github_slug(info)),
            "base_branch": pr["baseRefName"], "head_branch": pr["headRefName"],
        },
        "base": {"ref": base_ref, "sha": base},
        "head": {"sha": head},
        "files": files,
        "candidates": door_candidates(files, changed),
        "warnings": warnings,
    }
    result["page"] = str(page_path(result))
    return result


def github_slug(info: dict) -> str | None:
    return info["github"].removeprefix("https://github.com/") if info["github"] else None


def page_path(facts: dict) -> Path:
    """~/diff-tours/<repo>/<branch>-<sha7>.html, with every character that
    means something in a file name or URL (`/`, `#`, `?`, …) replaced."""
    branch = re.sub(r"[^\w.-]+", "-", facts["branch"]).strip("-.") or "branch"
    return (Path.home() / "diff-tours" / facts["repo"]["name"]
            / f"{branch}-{facts['head']['sha'][:7]}.html")


# ---------------------------------------------------------------- draft

# Elements the draft declares, and where each may sit (None: top level).
PLACES: dict[str, set] = {
    "meta": {None}, "ci": {None}, "doors": {None}, "toc": {None},
    "chapter": {None}, "skip": {None}, "door": {"doors"},
    "files": {"chapter"}, "diff": {"chapter"},
    "ref": {None, "chapter", "door"}, "code": {None, "chapter"},
    "test": {None, "chapter"}, "mermaid": {None, "chapter"}, "shot": {None, "chapter"},
}
TAG = re.compile(r"<(/?)dt-([\w-]+)((?:\"[^\"]*\"|'[^']*'|[^>\"'])*)>")
ATTR = re.compile(r"([\w-]+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')")


class Node:
    def __init__(self, name: str | None, attrs: dict, start: int, open_end: int, line: int,
                 parent: "Node | None" = None):
        self.name, self.attrs, self.line, self.parent = name, attrs, line, parent
        self.start, self.open_end = start, open_end
        self.close_start, self.end = open_end, open_end
        self.children: list[Node] = []

    def where(self) -> str:
        return f"line {self.line}: <dt-{self.name}>"


def parse(text: str, errors: list[str]) -> Node:
    """The tree of dt-* elements in the draft; everything else is opaque."""
    root = Node(None, {}, 0, 0, 0)
    root.close_start = root.end = len(text)
    stack = [root]
    for m in TAG.finditer(text):
        closing, name, rest = m.group(1) == "/", m.group(2), m.group(3)
        line = text.count("\n", 0, m.start()) + 1
        if name not in PLACES:
            if not closing:
                errors.append(f"line {line}: unknown element <dt-{name}>; the elements are "
                              + ", ".join(f"<dt-{n}>" for n in PLACES))
            continue
        if closing:
            if stack[-1].name != name:
                errors.append(f"line {line}: </dt-{name}> closes nothing open")
                continue
            node = stack.pop()
            node.close_start, node.end = m.start(), m.end()
            continue
        attrs = {k: html.unescape(a if a is not None else b)
                 for k, a, b in ATTR.findall(rest)}
        parent = stack[-1]
        node = Node(name, attrs, m.start(), m.end(), line, parent)
        if parent.name not in PLACES[name]:
            errors.append(f"{node.where()} cannot sit inside "
                          + (f"<dt-{parent.name}>" if parent.name else "the top level"))
        parent.children.append(node)
        if not rest.rstrip().endswith("/"):
            stack.append(node)
    for node in stack[1:]:
        errors.append(f"{node.where()} is never closed")
    return root


def walk(node: Node):
    for child in node.children:
        yield child
        yield from walk(child)


def inner_text(text: str, node: Node) -> str:
    return html.unescape(text[node.open_end:node.close_start])


# ---------------------------------------------------------------- build

SHOT_MAX = 3_000_000  # bytes of one screenshot
STATUS_JA = {"added": "追加", "modified": "変更", "deleted": "削除", "renamed": "改名"}
esc = html.escape


class Tour:
    """Everything build knows: the facts, the draft and its declarations."""

    def __init__(self, facts: dict, text: str, draft_dir: Path):
        self.facts, self.text, self.draft_dir = facts, text, draft_dir
        self.candidates = {c["id"]: c for c in facts["candidates"]}
        self.repo = Path(facts["repo"]["root"])
        self.head = facts["head"]["sha"]
        self.base = facts["base"]["sha"]
        self.files = {x["path"]: x for x in facts["files"]}
        self.order = {p: i + 1 for i, p in enumerate(self.files)}
        self.pr = facts["pr"]
        self.github = facts["repo"]["github"]
        self.errors: list[str] = []
        self.root = parse(text, self.errors)
        self.chapters: list[Node] = []
        self.owner: dict[str, Node] = {}  # path -> its chapter or skip node
        self.claims: dict[str, list[Node]] = {}  # path -> every node that lists it
        self.verdicts: list[dict] = []
        self.number: dict[str, int] = {}
        self.drawn: dict[int, str] = {}  # id(<dt-mermaid> node) -> its figure
        self.shots: dict[int, bytes] = {}  # id(<dt-shot> node) -> its PNG
        self._show_lines: dict[str, list[str] | None] = {}

    # -- links

    def file_href(self, path: str) -> str | None:
        if not self.pr:
            return None
        return f"{self.pr['url']}/files#diff-{hashlib.sha256(path.encode()).hexdigest()}"

    def blob_href(self, path: str, lines: tuple[int, int] | None) -> str | None:
        if not self.pr or not self.github:
            return None
        anchor = ""
        if lines:
            anchor = f"#L{lines[0]}" + (f"-L{lines[1]}" if lines[1] != lines[0] else "")
        return f"{self.github}/blob/{self.head}/{urllib.parse.quote(path)}{anchor}"

    def issue_href(self, ref: str) -> str | None:
        m = re.fullmatch(r"#(\d+)", ref)
        return f"{self.github}/issues/{m.group(1)}" if m and self.github else None

    def link(self, href: str | None, inner: str, cls: str = "") -> str:
        c = f' class="{cls}"' if cls else ""
        return f'<a{c} href="{esc(href)}">{inner}</a>' if href else f"<span{c}>{inner}</span>"

    def head_lines(self, path: str) -> list[str] | None:
        if path not in self._show_lines:
            r = subprocess.run(["git", "show", f"{self.head}:{path}"], cwd=self.repo,
                               capture_output=True)
            text = r.stdout.decode("utf-8", "replace")
            lines = text.split("\n")
            if lines and lines[-1] == "":
                lines.pop()
            self._show_lines[path] = lines if r.returncode == 0 else None
        return self._show_lines[path]

    # -- collect

    def collect(self) -> None:
        for node in walk(self.root):
            if node.name == "chapter":
                self.chapters.append(node)
                self.number[node.attrs.get("id", "")] = len(self.chapters)
            if node.name in ("files", "skip"):
                owner = node if node.name == "skip" else node.parent
                for pattern in self.patterns(node):
                    matched = self.match(pattern)
                    if not matched:
                        self.errors.append(f"{node.where()} {pattern} matches no changed file")
                    for path in matched:
                        claims = self.claims.setdefault(path, [])
                        if not any(o is owner for o in claims):
                            claims.append(owner)
                        self.owner.setdefault(path, owner)
            if node.name == "door":
                self.verdicts.append({
                    "node": node, "candidate": node.attrs.get("candidate"),
                    "path": node.attrs.get("path"), "door": node.attrs.get("door"),
                })
        for v in self.verdicts:
            if v["candidate"]:
                c = self.candidates.get(v["candidate"])
                v["path"] = c["path"] if c else None

    # -- check

    def check(self) -> None:
        for m in re.finditer(r"\{\{.*?(\}\}|$)", self.text, re.M):
            self.errors.append(f"line {self.line_of(m.start())}: unfilled hole {m.group(0)[:60]}")
        for m in re.finditer(r"<!--", self.text):
            self.errors.append(f"line {self.line_of(m.start())}: HTML comment left; the "
                               "template's comments are instructions, delete each once done")
        for m in re.finditer(r"<script\b[^>]*\bsrc\s*=\s*[\"']?(?!data:)[^>]*>"
                             r"|<link\b[^>]*\bhref\s*=\s*[\"']?(?!data:)[^>]*>"
                             r"|<(img|iframe|video|audio|source|embed)\b[^>]*\bsrc\s*=\s*[\"']?"
                             r"(https?:)?//[^>]*>|@import\b[^;]*|url\(\s*['\"]?(https?:)?//[^)]*\)",
                             self.text, re.I):
            self.errors.append(f"line {self.line_of(m.start())}: loads an external resource "
                               f"({m.group(0)[:80]}); the page must stand alone")
        nodes = list(walk(self.root))
        for name, required in (("meta", True), ("doors", True), ("toc", True), ("ci", False)):
            n = sum(x.name == name for x in nodes)
            if n > 1 or (required and n == 0):
                self.errors.append(f"<dt-{name}> appears {n} times; the page has "
                                   + ("exactly one" if required else "at most one"))
        seen_ids: set[str] = set()
        placed: set[str] = set()
        for node in nodes:
            self.check_attrs(node, seen_ids, placed)
        for path in self.files:
            claims = self.claims.get(path, [])
            if not claims:
                self.errors.append(f"{path}: in no chapter and not in a <dt-skip>")
            elif len(claims) > 1:
                self.errors.append(f"{path}: listed {len(claims)} times, in "
                                   + ", ".join(self.label(n) for n in claims)
                                   + "; a file belongs to exactly one place")
        for node in walk(self.root):
            if node.name in ("ref", "code"):
                self.check_ref(node)
            if node.name == "test":
                self.check_test(node)
            if node.name == "shot":
                self.check_shot(node)
        for c in self.facts["candidates"]:
            n = sum(v["candidate"] == c["id"] for v in self.verdicts)
            if n != 1:
                self.errors.append(f'candidate {c["id"]} ({c["about"]}: {c["path"]}) has '
                                   + ("no verdict" if n == 0 else f"{n} verdicts")
                                   + f'; add one <dt-door candidate="{c["id"]}">')
        for v in self.verdicts:
            self.check_verdict(v)

    REQUIRED = {"chapter": ("id", "title", "blast"), "meta": ("spec",), "diff": ("path",),
                "ref": ("path",), "code": ("path",), "test": ("file",), "skip": ("reason",),
                "shot": ("src", "alt")}

    def check_attrs(self, node: Node, seen_ids: set[str], placed: set[str]) -> None:
        a = node.attrs
        for key in self.REQUIRED.get(node.name, ()):
            if not a.get(key, "").strip():
                self.errors.append(f'{node.where()} needs {key}="…"')
        if node.name == "chapter":
            cid = a.get("id", "")
            if cid and not re.fullmatch(r"[A-Za-z][\w-]*", cid):
                self.errors.append(f'{node.where()} id="{cid}" must be a letter then '
                                   "letters, digits, - or _")
            if cid in seen_ids:
                self.errors.append(f'{node.where()} id="{cid}" is used twice')
            seen_ids.add(cid)
            if re.search(r"\s", a.get("blast", "").strip()):
                self.errors.append(f'{node.where()} blast="{a["blast"]}" must be one word')
        if node.name == "diff" and a.get("path"):
            path = a["path"]
            if path not in self.files:
                self.errors.append(f'{node.where()} path="{path}" is not a changed file')
            elif path in placed:
                self.errors.append(f'{node.where()} the diff of {path} is placed twice')
            placed.add(path)

    def check_test(self, node: Node) -> None:
        path = node.attrs.get("file", "")
        name = inner_text(self.text, node).strip()
        if self.head_lines(path) is None:
            self.errors.append(f'{node.where()} file="{path}" does not exist at HEAD')
        elif self.test_line(node) is None:
            self.errors.append(f"{node.where()} no line of {path} at HEAD contains the test "
                               f'name "{name}"; copy it from the file, or leave the cell empty')

    def check_shot(self, node: Node) -> None:
        src = node.attrs.get("src", "").strip()
        if not src:
            return  # already reported as a missing attribute
        path = self.draft_dir / src
        if not path.is_file():
            self.errors.append(f'{node.where()} src="{src}" is no file (looked for {path})')
            return
        data = path.read_bytes()
        if not data.startswith(b"\x89PNG\r\n\x1a\n") or data[12:16] != b"IHDR":
            self.errors.append(f'{node.where()} src="{src}" is not a PNG')
        elif len(data) > SHOT_MAX:
            self.errors.append(f'{node.where()} src="{src}" is {len(data) // 1_000_000} MB; '
                               f"shoot a smaller part (of=) so the page stays light")
        else:
            self.shots[id(node)] = data

    def check_verdict(self, v: dict) -> None:
        where = v["node"].where()
        if v["door"] not in ("one-way", "two-way"):
            self.errors.append(f'{where} door="{v["door"] or ""}" must be one-way or two-way')
        if not inner_text(self.text, v["node"]).strip():
            self.errors.append(f"{where} has no reason")
        if v["candidate"]:
            if v["path"] is None:
                self.errors.append(f'{where} candidate="{v["candidate"]}" is not in the facts')
                return
        elif v["path"]:
            if v["path"] not in self.files:
                self.errors.append(f'{where} path="{v["path"]}" is not a changed file')
                return
            if v["door"] != "one-way":
                self.errors.append(f"{where} a door the rules did not pick is declared "
                                   "only when it is one-way")
        else:
            self.errors.append(f"{where} needs candidate= or path=")
            return
        if v["door"] != "one-way":
            return
        owner = self.owner.get(v["path"])
        if owner is None:
            return  # already reported as a file in no chapter
        if owner.name == "skip":
            self.errors.append(f'{where} {v["path"]} is a one-way door but sits in '
                               f"{self.label(owner)}; give it a chapter")
        elif not any(n.name == "diff" and n.attrs.get("path") == v["path"] for n in walk(owner)):
            self.errors.append(f'{where} {v["path"]} is a one-way door: put '
                               f'<dt-diff path="{v["path"]}"></dt-diff> in its chapter '
                               f'{owner.attrs.get("id")}')

    def check_ref(self, node: Node) -> None:
        path = node.attrs.get("path", "")
        lines = self.head_lines(path)
        if lines is None:
            self.errors.append(f'{node.where()} path="{path}" does not exist at HEAD')
            return
        if "lines" not in node.attrs:
            return
        rng = self.ref_range(node)
        if not rng or rng[0] < 1 or rng[1] < rng[0]:
            self.errors.append(f'{node.where()} lines="{node.attrs["lines"]}" is not N or N-M')
        elif rng[1] > len(lines):
            self.errors.append(f"{node.where()} {path}:{rng[1]} is past the end "
                               f"({len(lines)} lines at HEAD)")

    def draw(self) -> None:
        """Draw every <dt-mermaid> to SVG, adding an error for each that won't."""
        nodes, sources = [], []
        for node in walk(self.root):
            if node.name != "mermaid":
                continue
            source = textwrap.dedent(inner_text(self.text, node)).strip()
            if source:
                nodes.append(node)
                sources.append(source)
            else:
                self.errors.append(f"{node.where()} is empty; write a Mermaid diagram in it")
        if not sources:
            return
        for node, result in zip(nodes, draw_mermaid(sources)):
            if "error" in result:
                self.errors.append(f"{node.where()} does not draw:\n    "
                                   + "\n    ".join(result["error"].splitlines()[:4]))
            else:
                self.drawn[id(node)] = mermaid_figure(result["light"], result["dark"])

    def line_of(self, offset: int) -> int:
        return self.text.count("\n", 0, offset) + 1

    def label(self, owner: Node | None) -> str:
        if owner is None:
            return "no chapter"
        if owner.name == "chapter":
            return owner.attrs.get("id", "?")
        return f'<dt-skip reason="{owner.attrs.get("reason", "")}">'

    def patterns(self, node: Node) -> list[str]:
        return [p.strip() for p in inner_text(self.text, node).splitlines() if p.strip()]

    def match(self, pattern: str) -> list[str]:
        if pattern in self.files:
            return [pattern]
        return [p for p in self.files if fnmatch.fnmatchcase(p, pattern)]

    # -- render

    def render(self) -> str:
        return self.render_inner(self.root, None)

    def render_inner(self, node: Node, chapter: Node | None) -> str:
        out, pos = [], node.open_end
        for child in node.children:
            out.append(self.text[pos:child.start])
            out.append(self.render_node(child, chapter))
            pos = child.end
        out.append(self.text[pos:node.close_start])
        return "".join(out)

    def render_node(self, node: Node, chapter: Node | None) -> str:
        return getattr(self, f"r_{node.name}")(node, chapter)

    def counts(self, paths) -> dict:
        c = {"code": [0, 0], "test": [0, 0]}
        for p in paths:
            f = self.files[p]
            k = "test" if is_test(p) else "code"
            c[k][0] += f["added"]
            c[k][1] += f["deleted"]
        return c

    def owned(self, owner: Node) -> list[str]:
        return [p for p in self.files if self.owner.get(p) is owner]

    def one_way_paths(self) -> set[str]:
        return {v["path"] for v in self.verdicts if v["door"] == "one-way"}

    def chapter_door(self, ch: Node) -> str:
        return "one-way" if any(self.owner.get(p) is ch for p in self.one_way_paths()) else "two-way"

    def badge(self, door: str) -> str:
        return f'<span class="door {"one" if door == "one-way" else "two"}">{door}</span>'

    def tickets(self, node: Node) -> str:
        refs = node.attrs.get("tickets", "").replace(",", " ").split()
        return " ".join(self.link(self.issue_href(r), esc(r), "ticket") for r in refs)

    def nums(self, pair: list[int]) -> str:
        return f'<span class="add">+{pair[0]}</span> <span class="del">−{pair[1]}</span>'

    def r_meta(self, node: Node, chapter) -> str:
        total = self.counts(self.files)
        rows = []
        if self.pr:
            pr = self.pr
            rows.append(("PR", self.link(pr["url"], f"#{pr['number']}") + f" {esc(pr['title'])}"))
        rows.append(("branch", f"<code>{esc(self.facts['branch'])}</code>"))
        rows.append(("HEAD", f'<code class="sha">{self.head}</code>'))
        rows.append(("base", f'<code class="sha">{self.base}</code> '
                             f'<span class="muted">({esc(self.facts["base"]["ref"])} との分岐点)</span>'))
        spec = node.attrs.get("spec", "").strip()
        if spec == "none":
            rows.append(("spec", '<span class="nospec">spec なし。章は差分からまとめた</span>'))
        else:
            rows.append(("spec", self.link(self.issue_href(spec), esc(spec))))
        if self.pr and self.pr["closes"]:
            rows.append(("Closes", " ".join(self.link(self.issue_href(r), esc(r))
                                            for r in self.pr["closes"])))
        rows.append(("規模", f"{len(self.files)} ファイル · コード {self.nums(total['code'])}"
                             f" · テスト {self.nums(total['test'])}"))
        return '<dl class="meta">' + "".join(
            f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in rows) + "</dl>"

    def r_ci(self, node: Node, chapter) -> str:
        sha = node.attrs.get("sha", "").strip()
        body = self.render_inner(node, chapter).strip()
        if not sha:
            where = '<span class="warn">SHA の記載なし</span>'
        elif rev(self.repo, sha) == self.head:
            where = f'<code class="sha">{esc(sha[:12])}</code> <span class="ok">今の HEAD</span>'
        else:
            where = (f'<code class="sha">{esc(sha[:12])}</code> '
                     '<span class="warn">今の HEAD ではない</span>')
        return f'<p class="ci"><span class="ci-tag">CI（PR の本文）</span> {body} · {where}</p>'

    def r_doors(self, node: Node, chapter) -> str:
        slow = []
        for v in self.verdicts:
            if v["door"] != "one-way":
                continue
            ch = self.owner.get(v["path"])
            reason = self.render_inner(v["node"], None).strip()
            slow.append(
                f'<li><a href="#diff-{self.order[v["path"]]}"><code>{esc(v["path"])}</code></a>'
                f' {reason} <span class="where">→ <a href="#{esc(ch.attrs["id"])}">'
                f'{self.number[ch.attrs["id"]]}. {esc(ch.attrs.get("title", ""))}</a></span></li>')
        out = ('<ol class="slow">' + "".join(slow) + "</ol>" if slow
               else '<p class="none">戻せない変更はない。</p>')
        rows = []
        for v in self.verdicts:
            c = self.candidates.get(v["candidate"] or "")
            rule = esc(c["about"]) if c else "agent が追加"
            rows.append(f'<tr><td>{esc(v["candidate"] or "—")}</td><td>{rule}</td>'
                        f'<td><code>{esc(v["path"])}</code></td><td>{self.badge(v["door"])}</td>'
                        f'<td>{self.render_inner(v["node"], None).strip()}</td></tr>')
        n = len(self.facts["candidates"])
        out += (f'<details class="verdicts"><summary>規則が拾った候補 {n} 件と、その判定</summary>'
                '<div class="table-wrap"><table><thead><tr><th>候補</th><th>規則</th><th>ファイル</th>'
                '<th>判定</th><th>理由</th></tr></thead><tbody>' + "".join(rows)
                + "</tbody></table></div></details>")
        return out

    def r_toc(self, node: Node, chapter) -> str:
        rows = []
        for ch in self.chapters:
            c = self.counts(self.owned(ch))
            cid = ch.attrs["id"]
            rows.append(
                f'<tr><td><a href="#{esc(cid)}">{self.number[cid]}. {esc(ch.attrs.get("title", ""))}'
                f'</a></td><td>{self.tickets(ch)}</td><td>{self.badge(self.chapter_door(ch))}</td>'
                f'<td>{esc(ch.attrs.get("blast", ""))}</td><td class="num">{self.nums(c["code"])}</td>'
                f'<td class="num">{self.nums(c["test"])}</td></tr>')
        skipped = [p for p in self.files if (o := self.owner.get(p)) is not None and o.name == "skip"]
        if skipped:
            c = self.counts(skipped)
            rows.append(f'<tr class="skip-row"><td><a href="#skip-1">説明しないファイル</a></td>'
                        f'<td></td><td></td><td></td><td class="num">{self.nums(c["code"])}</td>'
                        f'<td class="num">{self.nums(c["test"])}</td></tr>')
        c = self.counts(self.files)
        added = c["code"][0] + c["test"][0]
        deleted = c["code"][1] + c["test"][1]
        rows.append(f'<tr class="total" data-added="{added}" data-deleted="{deleted}">'
                    f'<td>合計（{len(self.files)} ファイル）</td><td></td><td></td><td></td>'
                    f'<td class="num">{self.nums(c["code"])}</td>'
                    f'<td class="num">{self.nums(c["test"])}</td></tr>')
        return ('<table class="toc"><thead><tr><th>章</th><th>チケット</th><th>door</th>'
                '<th>blast radius</th><th class="num">コード</th><th class="num">テスト</th>'
                '</tr></thead><tbody>' + "".join(rows) + "</tbody></table>")

    def r_chapter(self, node: Node, chapter) -> str:
        cid = node.attrs["id"]
        label = " · ".join(x for x in (f"章 {self.number[cid]}", self.tickets(node),
                                       self.badge(self.chapter_door(node)),
                                       f'blast radius: {esc(node.attrs.get("blast", ""))}') if x)
        return (f'<section class="chapter" id="{esc(cid)}"><p class="ch-label">{label}</p>'
                f'<h2>{esc(node.attrs.get("title", ""))}</h2>'
                + self.render_inner(node, node) + "</section>")

    def file_rows(self, paths: list[str]) -> str:
        rows = []
        for p in paths:
            f = self.files[p]
            old = (f' <span class="muted">← {esc(f["old_path"])}</span>' if f["old_path"] else "")
            kind = ' <span class="tag">テスト</span>' if is_test(p) else ""
            ranges = ", ".join(self.range_link(p, a, b) for a, b in f["hunks"])
            rows.append(f'<tr><td>{self.link(self.file_href(p), f"<code>{esc(p)}</code>")}{old}{kind}</td>'
                        f'<td class="hunks">{ranges}</td><td>{STATUS_JA[f["status"]]}</td>'
                        f'<td class="num">{self.nums([f["added"], f["deleted"]])}</td></tr>')
        return ('<table class="files"><thead><tr><th>ファイル</th><th>変更行</th><th>状態</th>'
                '<th class="num">行</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table>")

    def range_link(self, path: str, a: int, b: int) -> str:
        """Lines a..b at HEAD, linked to that spot in the PR's diff when there is one."""
        href = self.file_href(path)
        return self.link(href and f"{href}R{a}", f"{a}-{b}" if b != a else f"{a}")

    def r_files(self, node: Node, chapter) -> str:
        return self.file_rows(self.owned(chapter))

    def r_skip(self, node: Node, chapter) -> str:
        n = [s for s in walk(self.root) if s.name == "skip"].index(node) + 1
        reason = esc(node.attrs.get("reason", ""))
        return (f'<div class="skip" id="skip-{n}"><p class="skip-why">{reason}</p>'
                + self.file_rows(self.owned(node)) + "</div>")

    def diff_text(self, path: str) -> str:
        return git(self.repo, "diff", "--no-color", "--no-ext-diff", "-M",
                   self.base, self.head, "--", *diff_paths(self.files[path]))

    def r_diff(self, node: Node, chapter) -> str:
        path = node.attrs["path"]
        why = "".join(
            f'<p class="why">{self.badge("one-way")} {self.render_inner(v["node"], None).strip()}</p>'
            for v in self.verdicts if v["path"] == path and v["door"] == "one-way")
        out, in_head = [], True
        for line in self.diff_text(path).split("\n")[:-1]:
            if line.startswith("@@"):
                in_head, cls = False, "d-hunk"
            elif in_head:
                cls = "d-head"
            else:
                cls = {"+": "d-add", "-": "d-del", "\\": "d-note"}.get(line[:1], "d-ctx")
            out.append(f'<span class="{cls}">{esc(line)}\n</span>')
        head = (f'<div class="real-head"><span class="real-tag">実物の diff</span>'
                f'<code>git diff {self.base[:7]} {self.head[:7]} -- {esc(path)}</code>'
                + (f' <a href="{esc(self.file_href(path))}">GitHub</a>' if self.pr else "")
                + "</div>")
        return (f'<div class="real" id="diff-{self.order[path]}">{why}{head}'
                f'<pre class="diff"><code>{"".join(out)}</code></pre></div>')

    def ref_range(self, node: Node) -> tuple[int, int] | None:
        spec = node.attrs.get("lines", "").strip()
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", spec)
        if not m:
            return None
        a = int(m.group(1))
        return a, int(m.group(2) or a)

    def r_ref(self, node: Node, chapter) -> str:
        path = node.attrs["path"]
        rng = self.ref_range(node)
        label = esc(path) + (f":{rng[0]}" + (f"-{rng[1]}" if rng[1] != rng[0] else "") if rng else "")
        out = self.link(self.blob_href(path, rng), f"<code>{label}</code>", "ref")
        owner = self.owner.get(path)
        if owner is not None and owner.name == "chapter" and owner is not chapter:
            oid = owner.attrs["id"]
            out += f' <a class="owner" href="#{esc(oid)}">→ 章 {self.number[oid]}</a>'
        return out

    def r_code(self, node: Node, chapter) -> str:
        path = node.attrs["path"]
        lines = self.head_lines(path) or []
        a, b = self.ref_range(node) or (1, len(lines))
        body = "".join(esc(l) + "\n" for l in lines[a - 1:b])
        return (f'<div class="real code-block"><div class="real-head">'
                f'<span class="real-tag">実物のコード · HEAD</span>'
                f"{self.r_ref(node, chapter)}</div>"
                f'<pre class="code"><code>{body}</code></pre></div>')

    def r_mermaid(self, node: Node, chapter) -> str:
        return self.drawn[id(node)]

    def r_shot(self, node: Node, chapter) -> str:
        data = self.shots[id(node)]
        width, height = struct.unpack(">II", data[16:24])
        return (f'<img src="data:image/png;base64,{base64.b64encode(data).decode()}" '
                f'alt="{esc(node.attrs["alt"])}" width="{width}" height="{height}">')

    def test_line(self, node: Node) -> int | None:
        name = inner_text(self.text, node).strip()
        lines = self.head_lines(node.attrs.get("file", "")) or []
        return next((i + 1 for i, l in enumerate(lines) if name and name in l), None)

    def r_test(self, node: Node, chapter) -> str:
        path = node.attrs["file"]
        name = inner_text(self.text, node).strip()
        n = self.test_line(node)
        rng = (n, n) if n else None
        return (f'<code class="test-name">{esc(name)}</code> '
                + self.link(self.blob_href(path, rng), f"<code>{esc(path)}:{n}</code>", "ref"))


def build(facts_path: Path, draft_path: Path) -> Path:
    facts = json.loads(facts_path.read_text(encoding="utf-8"))
    repo = Path(facts["repo"]["root"])
    if facts["target"]["kind"] == "pr":
        now = gh_pr(repo, facts["target"]["input"])["headRefOid"]
    else:
        now = resolve(repo, facts["branch"])["head"]
    if now != facts["head"]["sha"]:
        raise Fail(f"HEAD moved after facts: facts saw {facts['head']['sha'][:12]}, "
                   f"{facts['branch']} is now at {now[:12]}. Run facts again and redo the "
                   "chapters the new commits touch.")
    tour = Tour(facts, draft_path.read_text(encoding="utf-8"), draft_path.resolve().parent)
    tour.collect()
    tour.check()
    tour.draw()
    if tour.errors:
        raise Fail("the draft has errors:\n" + "\n".join(f"- {e}" for e in tour.errors))
    page = tour.render()
    out = page_path(facts)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    return out


# ---------------------------------------------------------------- figures
#
# A <dt-mermaid> is drawn here, at build time, by a pinned Mermaid in headless
# Chrome, so the page itself carries only inline SVG and stays one file with no
# script. Each figure is drawn twice, in the page's light and dark colours (the
# tokens at the top of template.html); the page shows the one that matches.
# Labels are SVG text, not HTML, so the page's CSS cannot move them.

MERMAID_VERSION = "12.3.0"
MERMAID_SHA256 = "336df803d87a38b70a01e736e666c8f7601d2ce42f5e47c8fafe5d721074b9a3"
MERMAID_URL = f"https://cdn.jsdelivr.net/npm/mermaid@{MERMAID_VERSION}/dist/mermaid.min.js"

FONT = '"Hiragino Sans", "Hiragino Kaku Gothic ProN", "Noto Sans JP", "Yu Gothic", system-ui, sans-serif'


def _theme(bg, surface, sunken, ink, muted, line, edge) -> dict:
    return {
        "background": bg, "fontFamily": FONT, "fontSize": "14px",
        "primaryColor": surface, "primaryTextColor": ink, "primaryBorderColor": edge,
        "secondaryColor": sunken, "secondaryTextColor": ink, "secondaryBorderColor": line,
        "tertiaryColor": surface, "tertiaryTextColor": ink, "tertiaryBorderColor": line,
        "mainBkg": surface, "textColor": ink, "lineColor": edge,
        "clusterBkg": sunken, "clusterBorder": line, "titleColor": ink,
        "edgeLabelBackground": bg,
        "noteBkgColor": surface, "noteTextColor": ink, "noteBorderColor": line,
        "actorBkg": surface, "actorBorder": edge, "actorTextColor": ink, "actorLineColor": line,
        "signalColor": edge, "signalTextColor": ink, "labelBoxBkgColor": surface,
        "labelBoxBorderColor": line, "labelTextColor": ink, "loopTextColor": muted,
        "activationBkgColor": sunken, "activationBorderColor": edge,
        "attributeBackgroundColorOdd": surface, "attributeBackgroundColorEven": sunken,
        "rowOdd": surface, "rowEven": sunken,
    }


# The classes a flowchart or state diagram may use without defining them:
# add / del what this diff adds or removes, ext what sits outside the system,
# key the one thing the figure is about.
def _classes(add_bg, add_ink, del_bg, del_ink, sunken, line, muted, accent) -> str:
    return (f"\nclassDef add fill:{add_bg},stroke:{add_ink},color:{add_ink},stroke-width:2px"
            f"\nclassDef del fill:{del_bg},stroke:{del_ink},color:{del_ink},stroke-dasharray:5 3"
            f"\nclassDef ext fill:{sunken},stroke:{line},color:{muted},stroke-dasharray:2 2"
            f"\nclassDef key stroke:{accent},stroke-width:3px\n")


THEMES = {
    "light": {
        "vars": {"darkMode": False, **_theme("#efebfb", "#ffffff", "#e8ebef", "#161b22",
                                             "#59636e", "#9aa5b1", "#3d4752")},
        "classes": _classes("#e3f6e8", "#1a5c2e", "#fde8e6", "#8e2a1c",
                            "#e8ebef", "#9aa5b1", "#59636e", "#1f5fae"),
    },
    "dark": {
        "vars": {"darkMode": True, **_theme("#221d3d", "#161c22", "#1f272f", "#e4e9ee",
                                            "#9aa6b2", "#56626e", "#b9c3cd")},
        "classes": _classes("#12301c", "#8fe0a8", "#3a1714", "#ffa597",
                            "#1f272f", "#56626e", "#9aa6b2", "#7db0f2"),
    },
}
CLASSED = re.compile(r"(flowchart|graph|stateDiagram(-v2)?)\b")

DRAW_PAGE = """<!doctype html><meta charset="utf-8"><body>
<script src="jobs.js"></script>
<script src="MERMAID"></script>
<script>
(async () => {
  const out = {};
  const message = (e) => String((e && e.message) || e);
  try {
    const errors = {};
    for (const [n, theme] of JOBS.themes.entries()) {
      // classic: flat boxes, no shadows. No automatic wrapping: it breaks words
      // mid-way; the agent breaks long labels with <br>. themeCSS makes edge
      // label backgrounds opaque so the edge does not show through the text.
      mermaid.initialize({startOnLoad: false, securityLevel: "strict", theme: "base",
        look: "classic", htmlLabels: false, markdownAutoWrap: false,
        flowchart: {htmlLabels: false, wrappingWidth: 400, nodeSpacing: 30, rankSpacing: 40},
        state: {wrappingWidth: 400},
        themeCSS: ".edgeLabel rect { opacity: 1 !important; }",
        fontFamily: theme.vars.fontFamily, themeVariables: theme.vars});
      // Parse the draft's own text first, so an error quotes only what the agent wrote.
      for (let i = 0; n === 0 && i < JOBS.sources.length; i++) {
        try { await mermaid.parse(JOBS.sources[i]); } catch (e) { errors[i] = message(e); }
      }
      out[theme.name] = [];
      for (let i = 0; i < JOBS.sources.length; i++) {
        if (i in errors) { out[theme.name].push({error: errors[i]}); continue; }
        const source = JOBS.sources[i] + (JOBS.classed[i] ? theme.classes : "");
        try {
          out[theme.name].push({svg: (await mermaid.render(`dtm-${theme.name}-${i}`, source)).svg});
        } catch (e) {
          out[theme.name].push({error: message(e)});
        }
      }
    }
  } catch (e) {
    out.failed = String(e);
  }
  const pre = document.createElement("pre");
  pre.id = "result";
  pre.textContent = JSON.stringify(out);
  document.body.append(pre);
})();
</script>
"""


def chrome() -> str:
    return os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def run_chrome(*args: str) -> subprocess.CompletedProcess:
    path = chrome()
    try:
        return subprocess.run([path, "--headless=new", "--disable-gpu", "--hide-scrollbars", *args],
                              capture_output=True, text=True, timeout=180)
    except FileNotFoundError:
        raise Fail(f"no Chrome at {path}; set CHROME to the browser binary")
    except subprocess.TimeoutExpired:
        raise Fail(f"headless Chrome did not finish within 180 seconds: {' '.join(args)}")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mermaid_js() -> Path:
    """The pinned Mermaid, downloaded once into the cache and checked by hash."""
    cache = Path(os.environ.get("DIFF_TOUR_CACHE") or Path.home() / ".cache" / "diff-tour").resolve()
    path = cache / f"mermaid-{MERMAID_VERSION}.min.js"
    if path.exists() and sha256(path) == MERMAID_SHA256:
        return path
    cache.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    r = subprocess.run(["curl", "-fsSL", "--max-time", "120", "-o", str(part), MERMAID_URL],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise Fail(f"could not download Mermaid from {MERMAID_URL}: {r.stderr.strip()}")
    if sha256(part) != MERMAID_SHA256:
        part.unlink()
        raise Fail(f"{MERMAID_URL} does not match its pinned SHA-256; not using it")
    part.replace(path)
    return path


def takes_classes(source: str) -> bool:
    first = next((l.strip() for l in source.splitlines()
                  if l.strip() and not l.strip().startswith("%%")), "")
    return bool(CLASSED.match(first))


def draw_mermaid(sources: list[str]) -> list[dict]:
    """Each source drawn as {"light": svg, "dark": svg}, or {"error": message}."""
    js = mermaid_js()
    work = Path(tempfile.mkdtemp(prefix="diff-tour-draw-"))
    try:
        jobs = {"sources": sources, "classed": [takes_classes(s) for s in sources],
                "themes": [{"name": name, **t} for name, t in THEMES.items()]}
        (work / "jobs.js").write_text("const JOBS = " + json.dumps(jobs, ensure_ascii=False) + ";",
                                      encoding="utf-8")
        page = work / "draw.html"
        page.write_text(DRAW_PAGE.replace("MERMAID", js.as_uri()), encoding="utf-8")
        dom = run_chrome("--virtual-time-budget=60000", "--dump-dom", page.as_uri()).stdout
    finally:
        shutil.rmtree(work, ignore_errors=True)
    m = re.search(r'<pre id="result">(.*?)</pre>', dom, re.S)
    if not m:
        raise Fail("Chrome did not finish drawing the Mermaid figures")
    out = json.loads(html.unescape(m.group(1)))
    if "failed" in out:
        raise Fail(f"Mermaid did not start in Chrome: {out['failed']}")
    results = []
    for light, dark in zip(out["light"], out["dark"]):
        error = light.get("error") or dark.get("error")
        results.append({"error": error} if error else {"light": light["svg"], "dark": dark["svg"]})
    return results


def mermaid_figure(light: str, dark: str) -> str:
    # On a phone, below three quarters of its drawn size a figure's text gets
    # too small to read, so there it scrolls sideways instead (template.html).
    m = re.search(r"max-width:\s*([\d.]+)px", light)
    minw = f' style="--mm-minw: {round(float(m.group(1)) * 0.75)}px"' if m else ""
    return (f'<div class="mm"{minw}><div class="mm-light">{light}</div>'
            f'<div class="mm-dark">{dark}</div></div>')


# ---------------------------------------------------------------- shoot
#
# Screenshots of the app at HEAD, which the agent has started on this machine.
# A plan logs in, clicks and waits as a reader would, and shoots; one Chrome
# with a fresh profile runs the whole plan, so a login carries through it.
# Chrome is driven over the DevTools protocol on a pipe: it reads commands on
# fd 3 and writes replies on fd 4, each a JSON message ended by a NUL byte.

SHOOT_HOSTS = {"localhost", "127.0.0.1", "::1"}
SHOT_NAME = re.compile(r"[\w.-]+\.png")
SHOOT_STEPS = {"go": (), "fill": ("with",), "click": ("text",), "wait": ("text",),
               "shot": ("of", "full")}
SHOOT_PAD = 12  # px around a part shot with of=
SHOOT_TALLEST = 4000  # px; a taller shot is cut here

# The first element matching a selector, and holding the text when one is
# given; visible ones first, so a hidden copy of a button is not the one used.
FIND_JS = """(sel, text) => {
  const hit = el => !text || (el.innerText || el.value || "").includes(text);
  const all = [...document.querySelectorAll(sel)].filter(hit);
  return all.find(el => el.getClientRects().length > 0) || all[0] || null;
}"""
# Set a field's value the way typing would, so frameworks see the change. A
# select takes an option's value or, failing that, the option's label.
FILL_JS = """(el, value) => {
  el.focus();
  if (el instanceof HTMLSelectElement) {
    const opt = [...el.options].find(o => o.value === value)
             || [...el.options].find(o => o.text.trim() === value);
    if (!opt) return "has no option " + value;
    value = opt.value;
  }
  const proto = Object.getPrototypeOf(el);
  const setter = Object.getOwnPropertyDescriptor(proto, "value");
  if (!setter) return "is not a field";
  setter.set.call(el, value);
  el.dispatchEvent(new Event("input", {bubbles: true}));
  el.dispatchEvent(new Event("change", {bubbles: true}));
  return "";
}"""


class Browser:
    """One headless Chrome with a fresh profile, driven over a pipe."""

    def __init__(self, width: int, height: int):
        path = chrome()
        if not Path(path).exists():
            raise Fail(f"no Chrome at {path}; set CHROME to the browser binary")
        self.profile = Path(tempfile.mkdtemp(prefix="diff-tour-shoot-"))
        to_r, to_w = os.pipe()
        from_r, from_w = os.pipe()
        # Move the child's ends above 4 first, so placing them on 3 and 4
        # cannot overwrite one with the other.
        child_r = fcntl.fcntl(to_r, fcntl.F_DUPFD_CLOEXEC, 10)
        child_w = fcntl.fcntl(from_w, fcntl.F_DUPFD_CLOEXEC, 10)
        for fd in (to_r, from_w):
            os.close(fd)
        args = [path, "--headless=new", "--remote-debugging-pipe", f"--user-data-dir={self.profile}",
                "--no-first-run", "--no-default-browser-check", "--disable-gpu",
                "--disable-extensions", "--hide-scrollbars", "--mute-audio",
                f"--window-size={width},{height}", "about:blank"]
        self.pid = os.posix_spawn(path, args, os.environ, file_actions=[
            (os.POSIX_SPAWN_OPEN, 0, os.devnull, os.O_RDONLY, 0),
            (os.POSIX_SPAWN_OPEN, 1, os.devnull, os.O_WRONLY, 0),
            (os.POSIX_SPAWN_OPEN, 2, os.devnull, os.O_WRONLY, 0),
            (os.POSIX_SPAWN_DUP2, child_r, 3),
            (os.POSIX_SPAWN_DUP2, child_w, 4),
        ])
        for fd in (child_r, child_w):
            os.close(fd)
        self.to_chrome, self.from_chrome = to_w, from_r
        self.cond = threading.Condition()
        self.write_lock = threading.Lock()
        self.replies: dict[int, dict] = {}
        self.events: list[str] = []
        self.closed = False
        self.next_id = 0
        self.session: str | None = None
        threading.Thread(target=self.read, daemon=True).start()
        try:
            target = next((t["targetId"] for t in self.call("Target.getTargets")["targetInfos"]
                           if t["type"] == "page"), None)
            target = target or self.call("Target.createTarget", {"url": "about:blank"})["targetId"]
            self.session = self.call("Target.attachToTarget",
                                     {"targetId": target, "flatten": True})["sessionId"]
            self.call("Page.enable")
            self.call("Emulation.setDeviceMetricsOverride", {
                "width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
            self.call("Emulation.setEmulatedMedia", {
                "features": [{"name": "prefers-color-scheme", "value": "light"}]})
        except BaseException:
            self.close()
            raise

    # -- the pipe

    def read(self) -> None:
        parts: list[bytes] = []
        while True:
            try:
                chunk = os.read(self.from_chrome, 1 << 16)
            except OSError:
                chunk = b""
            if not chunk:
                break
            if b"\0" not in chunk:
                parts.append(chunk)
                continue
            *done, rest = (b"".join(parts) + chunk).split(b"\0")
            parts = [rest]
            for raw in done:
                msg = json.loads(raw)
                if msg.get("method") == "Page.javascriptDialogOpening":
                    # Accept every confirm(), as a reader pressing OK would.
                    self.send("Page.handleJavaScriptDialog", {"accept": True}, msg.get("sessionId"))
                with self.cond:
                    if "id" in msg:
                        self.replies[msg["id"]] = msg
                    else:
                        self.events.append(msg.get("method", ""))
                    self.cond.notify_all()
        with self.cond:
            self.closed = True
            self.cond.notify_all()

    def send(self, method: str, params: dict, session: str | None) -> int:
        with self.write_lock:
            self.next_id += 1
            msg = {"id": self.next_id, "method": method, "params": params}
            if session:
                msg["sessionId"] = session
            data = json.dumps(msg).encode() + b"\0"
            while data:
                data = data[os.write(self.to_chrome, data):]
            return self.next_id

    def call(self, method: str, params: dict | None = None, timeout: float = 30) -> dict:
        mid = self.send(method, params or {}, None if method.startswith("Target.") else self.session)
        with self.cond:
            if not self.cond.wait_for(lambda: mid in self.replies or self.closed, timeout):
                raise Fail(f"Chrome did not answer {method} within {timeout:g} seconds")
            if mid not in self.replies:
                raise Fail(f"Chrome quit during {method}")
            reply = self.replies.pop(mid)
        if "error" in reply:
            raise Fail(f"Chrome refused {method}: {reply['error'].get('message')}")
        return reply.get("result", {})

    def mark(self) -> int:
        with self.cond:
            return len(self.events)

    def saw(self, event: str, since: int, timeout: float) -> bool:
        with self.cond:
            return self.cond.wait_for(lambda: event in self.events[since:] or self.closed, timeout) \
                and event in self.events[since:]

    def eval(self, js: str):
        r = self.call("Runtime.evaluate", {"expression": js, "returnByValue": True,
                                           "awaitPromise": True})
        if "exceptionDetails" in r:
            d = r["exceptionDetails"]
            raise Fail(d.get("exception", {}).get("description") or d.get("text", "a script failed"))
        return r["result"].get("value")

    def close(self) -> None:
        try:
            if not self.closed:
                self.call("Browser.close", timeout=5)
        except Fail:
            pass
        for _ in range(50):
            if os.waitpid(self.pid, os.WNOHANG)[0]:
                break
            time.sleep(0.1)
        else:
            os.kill(self.pid, signal.SIGKILL)
            os.waitpid(self.pid, 0)
        for fd in (self.to_chrome, self.from_chrome):
            try:
                os.close(fd)
            except OSError:
                pass
        shutil.rmtree(self.profile, ignore_errors=True)

    # -- what a plan does

    def settle(self, since: int, timeout: float) -> None:
        """Wait out a page load the last action started, then a moment more."""
        if self.saw("Page.frameStartedLoading", since, 1.5):
            if not self.saw("Page.loadEventFired", since, timeout):
                raise Fail(f"the page did not finish loading within {timeout:g} seconds")
        self.eval("document.fonts.ready.then(() => true)")
        time.sleep(0.3)

    def go(self, url: str, timeout: float) -> None:
        since = self.mark()
        r = self.call("Page.navigate", {"url": url})
        if r.get("errorText"):
            raise Fail(f"could not open {url}: {r['errorText']}")
        if not self.saw("Page.loadEventFired", since, timeout):
            raise Fail(f"{url} did not finish loading within {timeout:g} seconds")
        self.settle(self.mark(), timeout)

    def find(self, sel: str, text: str | None, timeout: float) -> None:
        js = f"!!({FIND_JS})({json.dumps(sel)}, {json.dumps(text)})"
        end = time.monotonic() + timeout
        while not self.eval(js):
            if time.monotonic() > end:
                what = f"{sel} holding 「{text}」" if text else sel
                raise Fail(f"nothing matches {what} within {timeout:g} seconds")
            time.sleep(0.2)

    def on(self, sel: str, text: str | None, body: str):
        """Run `body` (a function of the element) on the element found."""
        return self.eval(f"(({body}))(({FIND_JS})({json.dumps(sel)}, {json.dumps(text)}))")

    def click(self, sel: str, text: str | None, timeout: float) -> None:
        self.find(sel, text, timeout)
        since = self.mark()
        self.on(sel, text, "el => { el.scrollIntoView({block: 'center'}); el.click(); }")
        self.settle(since, timeout)

    def fill(self, sel: str, value: str, timeout: float) -> None:
        self.find(sel, None, timeout)
        problem = self.on(sel, None, f"el => ({FILL_JS})(el, {json.dumps(value)})")
        if problem:
            raise Fail(f"{sel} {problem}")

    def shot(self, out: Path, sel: str | None, full: bool, timeout: float) -> None:
        params: dict = {"format": "png"}
        if sel:
            self.find(sel, None, timeout)
            box = self.on(sel, None, """el => {
              el.scrollIntoView({block: "start"});
              const r = el.getBoundingClientRect();
              return {x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height};
            }""")
            x, y = max(0, box["x"] - SHOOT_PAD), max(0, box["y"] - SHOOT_PAD)
            params.update(captureBeyondViewport=True, clip={
                "x": x, "y": y, "width": box["w"] + 2 * SHOOT_PAD,
                "height": min(box["h"] + 2 * SHOOT_PAD, SHOOT_TALLEST), "scale": 1})
        elif full:
            size = self.eval("({w: document.documentElement.scrollWidth,"
                             " h: document.documentElement.scrollHeight})")
            params.update(captureBeyondViewport=True, clip={
                "x": 0, "y": 0, "width": size["w"], "height": min(size["h"], SHOOT_TALLEST),
                "scale": 1})
        data = self.call("Page.captureScreenshot", params, timeout=60)["data"]
        out.write_bytes(base64.b64decode(data))


def shoot_plan(plan_path: Path) -> dict:
    """The plan, checked whole before Chrome starts."""
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Fail(f"cannot read the plan {plan_path}: {e}")
    url = urllib.parse.urlsplit(str(plan.get("url", "")))
    if url.scheme not in ("http", "https") or url.hostname not in SHOOT_HOSTS:
        raise Fail(f'url "{plan.get("url", "")}" must be the app on this machine: '
                   "http://localhost:PORT or http://127.0.0.1:PORT")
    steps = plan.get("steps")
    if not isinstance(steps, list) or not steps:
        raise Fail("the plan has no steps")
    problems = []
    for i, step in enumerate(steps, 1):
        kind = next((k for k in SHOOT_STEPS if k in step), None) if isinstance(step, dict) else None
        if kind is None:
            problems.append(f"step {i} is none of " + ", ".join(SHOOT_STEPS))
            continue
        extra = set(step) - {kind, *SHOOT_STEPS[kind]}
        if extra:
            problems.append(f"step {i} ({kind}) does not take " + ", ".join(sorted(extra)))
        if kind == "go" and not str(step["go"]).startswith("/"):
            problems.append(f'step {i}: go "{step["go"]}" must be a path on the app, starting with /')
        if kind == "fill" and "with" not in step:
            problems.append(f"step {i}: fill needs with")
        if kind == "shot" and not SHOT_NAME.fullmatch(str(step["shot"])):
            problems.append(f'step {i}: shot "{step["shot"]}" must be a file name ending in .png')
    if problems:
        raise Fail("the plan has errors:\n" + "\n".join(f"- {p}" for p in problems))
    return plan


def shoot(plan_path: Path, out: Path) -> list[Path]:
    plan = shoot_plan(plan_path)
    base = plan["url"].rstrip("/")
    timeout = float(plan.get("timeout", 15))
    out.mkdir(parents=True, exist_ok=True)
    shots: list[Path] = []
    browser = Browser(int(plan.get("width", 1280)), int(plan.get("height", 900)))
    try:
        for i, step in enumerate(plan["steps"], 1):
            try:
                if "go" in step:
                    browser.go(base + step["go"], timeout)
                elif "fill" in step:
                    browser.fill(step["fill"], str(step["with"]), timeout)
                elif "click" in step:
                    browser.click(step["click"], step.get("text"), timeout)
                elif "wait" in step:
                    browser.find(step["wait"], step.get("text"), timeout)
                else:
                    path = out / step["shot"]
                    browser.shot(path, step.get("of"), bool(step.get("full")), timeout)
                    shots.append(path)
            except Fail as e:
                failed = out / "failed.png"
                try:
                    browser.shot(failed, None, False, timeout)
                    seen = f"; the page as it stood is in {failed}"
                except Fail:
                    seen = ""
                raise Fail(f"step {i} {json.dumps(step, ensure_ascii=False)}: {e}{seen}")
    finally:
        browser.close()
    return shots


# ---------------------------------------------------------------- look
#
# Two traps, both from video-summary's check.sh:
# - Headless Chrome shoots a URL with a #fragment blank, so the whole page is
#   shot at its full height instead.
# - sips applies options in order, so --cropOffset comes before -c. Both image
#   edges misbehave silently: an offset of 0 crops from the centre, and a crop
#   that reaches the exact bottom returns the uncropped image. So the first
#   segment starts at y=1 and the last stops one pixel short.

LOOK_WIDTH = 1280
LOOK_SEGMENT = 1800


def look(page: Path, out: Path | None) -> list[Path]:
    page = page.resolve()
    out = (out or Path(tempfile.mkdtemp(prefix="diff-tour-look-"))).resolve()
    out.mkdir(parents=True, exist_ok=True)
    text = page.read_text(encoding="utf-8")

    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", text, re.S)
    if scripts and shutil.which("node"):
        js = out / "inline.js"
        js.write_text("\n;\n".join(scripts), encoding="utf-8")
        r = subprocess.run(["node", "--check", str(js)], capture_output=True, text=True)
        if r.returncode != 0:
            raise Fail(f"an inline script does not parse:\n{r.stderr}")

    # Shoot a copy with every fold open, so the look sees what a reader can open.
    text = re.sub(r"<details\b(?![^>]*\bopen\b)", "<details open", text)
    opened = out / "open.html"
    opened.write_text(text, encoding="utf-8")
    probe = out / "probe.html"
    probe.write_text(text.replace("</body>", (
        "<script>addEventListener('load',()=>setTimeout(()=>{"
        "document.title='H:'+document.documentElement.scrollHeight},300))</script></body>"), 1),
        encoding="utf-8")
    budget = "--virtual-time-budget=5000"
    dom = run_chrome(budget, f"--window-size={LOOK_WIDTH},900", "--dump-dom", probe.as_uri()).stdout
    m = re.search(r"H:(\d+)", dom)
    if not m:
        raise Fail("could not measure the page height")
    height = int(m.group(1))
    full = out / "full.png"
    run_chrome(budget, f"--window-size={LOOK_WIDTH},{height}", f"--screenshot={full}", opened.as_uri())
    if not full.exists():
        raise Fail("Chrome wrote no screenshot")
    segments = []
    y = 1
    while y < height - 1:
        h = min(LOOK_SEGMENT, height - y - 1)
        seg = out / f"segment-{len(segments):02d}.png"
        subprocess.run(["sips", "--cropOffset", str(y), "0", "-c", str(h), str(LOOK_WIDTH),
                        str(full), "--out", str(seg)], capture_output=True, check=True)
        segments.append(seg)
        y += LOOK_SEGMENT
    print(f"page: {LOOK_WIDTH}x{height}")
    return segments


# ---------------------------------------------------------------- main

def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    op, rest = argv[0], argv[1:]
    try:
        if op == "facts":
            target = None
            base = None
            repo = Path.cwd()
            it = iter(rest)
            for a in it:
                if a == "--repo":
                    repo = Path(next(it))
                elif a == "--base":
                    base = next(it)
                else:
                    target = a
            print(json.dumps(facts(repo, target, base), ensure_ascii=False, indent=1))
            return 0
        if op == "build" and len(rest) == 2:
            print(build(Path(rest[0]), Path(rest[1])))
            return 0
        if op == "shoot" and len(rest) == 2:
            for shot in shoot(Path(rest[0]), Path(rest[1])):
                print(shot)
            return 0
        if op == "look" and len(rest) in (1, 2):
            for seg in look(Path(rest[0]), Path(rest[1]) if len(rest) == 2 else None):
                print(seg)
            return 0
        raise Fail(f"unknown operation or wrong arguments: {' '.join(argv)}")
    except Fail as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
