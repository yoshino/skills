"""Tests for ship.py, through its command boundary only.

Each test builds a real git repository with a bare `origin` in a temporary
directory and runs the command as a subprocess. Only GitHub (the `gh` CLI) is
replaced, by a fake executable first on PATH that answers from routes the test
sets and logs its arguments. Nothing touches the network.

Run: python3 -I -m unittest discover -s skills/engineering/ship/tests
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "ship.py"
REPO = "acme/sample-app"
BRANCH = "feature/#7-gates"
ME = "dev"

FAKE_GH = textwrap.dedent("""\
    #!{python} -I
    import json, re, sys
    from pathlib import Path
    here = Path(__file__).resolve().parent
    args = " ".join(sys.argv[1:])
    with open(here / "gh.log", "a") as log:
        log.write(args + "\\n")
    for route in json.loads((here / "routes.json").read_text()):
        if re.search(route["match"], args):
            sys.stdout.write(route.get("stdout", ""))
            sys.stderr.write(route.get("stderr", ""))
            sys.exit(route.get("code", 0))
    sys.stderr.write("fake gh: no route for: " + args + "\\n")
    sys.exit(1)
""")


class Raw(str):
    """gh output to print as it is, such as `gh api --paginate`'s pages."""


class Workspace:
    """A clone of a bare `origin`: main is pushed, and a feature branch with
    one commit is checked out and not pushed."""

    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.root = tmp / "sample-app"
        self.bin = tmp / "bin"
        self.bin.mkdir()
        gh = self.bin / "gh"
        gh.write_text(FAKE_GH.format(python=sys.executable))
        gh.chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(tmp),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@example.com",
        }
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(tmp / "origin.git")],
                       env=self.env, check=True)
        self.root.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", str(tmp / "origin.git"))
        self.write("app.py", "print('app')\n")
        self.commit("Start the app")
        self.git("push", "-q", "-u", "origin", "main")
        self.git("checkout", "-q", "-b", BRANCH)
        self.write("gates.py", "GATES = []\n")
        self.head = self.commit("Add gates")

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=self.root, env=self.env, check=True,
            capture_output=True, text=True,
        ).stdout

    def write(self, path: str, content: str) -> None:
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD").strip()

    def commit_file(self, path: str, content: str, message: str) -> str:
        self.write(path, content)
        return self.commit(message)

    def github(self, routes: list[tuple[str, object]]) -> None:
        """Answer each gh call whose arguments match a regex with its JSON,
        or with the text of a `Raw` as it is."""
        (self.bin / "routes.json").write_text(json.dumps(
            [{"match": m, "stdout": out if isinstance(out, Raw) else json.dumps(out)}
             for m, out in routes]))

    def gh_log(self) -> str:
        """Every gh call so far, one per line, each followed by a space."""
        log = self.bin / "gh.log"
        return "".join(f"{line} \n" for line in log.read_text().splitlines()) if log.exists() else ""

    def run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-I", str(SCRIPT), *args], cwd=self.root,
            env=self.env, capture_output=True, text=True,
        )


class ShipTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="ship-test-"))
        self.ws = Workspace(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def pr(self, **overrides) -> dict:
        """A pull request as `gh pr view --json` prints it."""
        return {
            "number": 12,
            "url": f"https://github.com/{REPO}/pull/12",
            "state": "OPEN",
            "isDraft": False,
            "author": {"login": ME, "is_bot": False},
            "headRefName": BRANCH,
            "baseRefName": "main",
            "headRefOid": self.ws.head,
            "isCrossRepository": False,
            "mergeable": "MERGEABLE",
            "statusCheckRollup": [],
            **overrides,
        }


class StartTest(ShipTest):
    def start(self, *args: str, prs: list[dict] | None = None,
              target: dict | None = None) -> dict:
        routes: list[tuple[str, object]] = [
            (r"^api user\b", {"login": ME, "type": "User"}),
            (r"^repo view\b", {"nameWithOwner": REPO, "defaultBranchRef": {"name": "main"}}),
            (r"^pr list\b", prs or []),
        ]
        if target:
            routes.append((r"^pr view\b", target))
        self.ws.github(routes)
        r = self.ws.run("start", *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_a_branch_with_no_pr_reports_its_commits_as_unpushed(self) -> None:
        facts = self.start()

        self.assertEqual(
            {k: facts[k] for k in ("repo", "default_branch", "viewer", "branch", "pr",
                                   "uncommitted")},
            {"repo": REPO, "default_branch": "main", "viewer": ME, "branch": BRANCH,
             "pr": None, "uncommitted": []})
        self.assertEqual(facts["unpushed"], [{"sha": self.ws.head, "subject": "Add gates"}])

    def test_a_pushed_branch_reports_only_the_commits_after_the_push(self) -> None:
        self.ws.git("push", "-q", "-u", "origin", BRANCH)
        later = self.ws.commit_file("gates.py", "GATES = ['qa']\n", "Name the QA gate")

        facts = self.start(prs=[self.pr()])

        self.assertEqual(facts["unpushed"], [{"sha": later, "subject": "Name the QA gate"}])

    def test_the_pr_head_on_github_counts_as_pushed(self) -> None:
        # Pushed from another clone: this one's origin/<branch> never moved.
        later = self.ws.commit_file("gates.py", "GATES = ['qa']\n", "Name the QA gate")
        latest = self.ws.commit_file("gates.py", "GATES = ['qa', 'ops']\n", "Add the ops gate")

        facts = self.start(prs=[self.pr(headRefOid=later)])

        self.assertEqual(facts["unpushed"], [{"sha": latest, "subject": "Add the ops gate"}])

    def test_reports_the_open_pr_of_the_current_branch(self) -> None:
        closed = self.pr(number=9, url=f"https://github.com/{REPO}/pull/9", state="CLOSED")

        facts = self.start(prs=[closed, self.pr()])

        self.assertEqual(facts["pr"], {
            "number": 12, "url": f"https://github.com/{REPO}/pull/12", "state": "OPEN",
            "draft": False, "author": ME, "head": BRANCH, "base": "main",
            "head_sha": self.ws.head, "mine": True, "checked_out": True,
        })

    def test_a_branch_whose_only_pr_was_merged_has_no_pr(self) -> None:
        merged = self.pr(number=9, url=f"https://github.com/{REPO}/pull/9", state="MERGED")

        facts = self.start(prs=[merged])

        self.assertIsNone(facts["pr"])

    def test_a_pr_from_a_fork_branch_of_the_same_name_is_not_this_branchs(self) -> None:
        fork = self.pr(number=40, url=f"https://github.com/{REPO}/pull/40",
                       author={"login": "mallory", "is_bot": False}, isCrossRepository=True)

        facts = self.start(prs=[fork])

        self.assertIsNone(facts["pr"])

    def test_a_draft_pr_stays_reported_as_draft(self) -> None:
        facts = self.start(prs=[self.pr(isDraft=True)])

        self.assertTrue(facts["pr"]["draft"])

    def test_a_pr_someone_else_opened_is_not_mine(self) -> None:
        facts = self.start(prs=[self.pr(author={"login": "Mallory", "is_bot": False})])

        self.assertEqual((facts["pr"]["author"], facts["pr"]["mine"]), ("Mallory", False))

    def test_the_gh_login_matches_the_author_whatever_its_case(self) -> None:
        facts = self.start(prs=[self.pr(author={"login": ME.upper(), "is_bot": False})])

        self.assertTrue(facts["pr"]["mine"])

    def test_a_pr_given_by_number_whose_branch_is_elsewhere_is_not_checked_out(self) -> None:
        other = self.pr(number=31, url=f"https://github.com/{REPO}/pull/31",
                        headRefName="feature/#8-reports", headRefOid="f" * 40)

        facts = self.start("31", target=other)

        self.assertEqual((facts["pr"]["number"], facts["pr"]["checked_out"]), (31, False))
        self.assertIn("pr view 31 ", self.ws.gh_log())

    def test_a_pr_given_by_url_on_this_branch_is_checked_out(self) -> None:
        url = f"https://github.com/{REPO}/pull/12"

        facts = self.start(url, target=self.pr())

        self.assertTrue(facts["pr"]["checked_out"])
        self.assertIn(f"pr view {url} ", self.ws.gh_log())

    def test_a_pr_in_another_repository_is_not_checked_out_here(self) -> None:
        url = "https://github.com/acme/other-app/pull/12"

        facts = self.start(url, target=self.pr(url=url))

        self.assertFalse(facts["pr"]["checked_out"])

    def test_refuses_a_target_that_is_not_a_pr(self) -> None:
        self.ws.github([])

        r = self.ws.run("start", "main")

        self.assertEqual(r.returncode, 2)
        self.assertIn("PR number or URL", r.stderr)

    def test_a_detached_head_has_no_branch_and_no_pr(self) -> None:
        self.ws.git("checkout", "-q", "--detach")

        facts = self.start(prs=[self.pr()])

        self.assertEqual((facts["branch"], facts["pr"]), (None, None))

    def test_the_deadline_is_seven_calendar_days_from_now_with_its_offset(self) -> None:
        before = datetime.now(timezone.utc)
        facts = self.start()
        after = datetime.now(timezone.utc)

        deadline = datetime.fromisoformat(facts["deadline"])
        self.assertIsNotNone(deadline.tzinfo)
        week = timedelta(days=7)
        self.assertTrue(before + week - timedelta(seconds=1) <= deadline <= after + week,
                        facts["deadline"])

    def test_lists_uncommitted_files_staged_unstaged_and_untracked(self) -> None:
        self.ws.write("gates.py", "GATES = ['qa']\n")
        self.ws.write("notes/secret plan.md", "draft\n")
        self.ws.write("app.py", "print('staged')\n")
        self.ws.git("add", "app.py")

        facts = self.start()

        self.assertEqual(facts["uncommitted"], [
            {"status": "M ", "path": "app.py"},
            {"status": " M", "path": "gates.py"},
            {"status": "??", "path": "notes/"},
        ])


URL = f"https://github.com/{REPO}/pull/12"
LATER = "2100-01-01T09:00:00+09:00"
EARLIER = "2001-01-01T09:00:00+09:00"


def user(login: str) -> dict:
    return {"login": login, "type": "Bot" if login.endswith("[bot]") else "User"}


def conversation(id: int, login: str, association: str, body: str) -> dict:
    """A conversation comment as the REST API returns it."""
    return {"id": id, "user": user(login), "author_association": association, "body": body,
            "html_url": f"{URL}#issuecomment-{id}"}


def inline(id: int, login: str, association: str, body: str, *, line: int = 1,
           reply_to: int | None = None) -> dict:
    """A review comment on a line, as the REST API returns it."""
    return {"id": id, "user": user(login), "author_association": association, "body": body,
            "path": "gates.py", "line": line, "in_reply_to_id": reply_to,
            "html_url": f"{URL}#discussion_r{id}"}


def review(id: int, login: str, association: str, body: str, *,
           state: str = "COMMENTED") -> dict:
    """A review as the REST API returns it."""
    return {"id": id, "user": user(login), "author_association": association, "body": body,
            "state": state, "html_url": f"{URL}#pullrequestreview-{id}"}


class CheckTest(ShipTest):
    def check(self, pr: dict | None = None, *, until: str = LATER, bots: tuple = (),
              conversation: list | Raw | None = None, inline: list | None = None,
              reviews: list | None = None) -> tuple[int, dict]:
        self.ws.github([
            (r"^pr view\b", pr or self.pr()),
            (r"^api user\b", {"login": ME, "type": "User"}),
            (rf"^api .*repos/{REPO}/issues/12/comments\b", conversation or []),
            (rf"^api .*repos/{REPO}/pulls/12/comments\b", inline or []),
            (rf"^api .*repos/{REPO}/pulls/12/reviews\b", reviews or []),
        ])
        r = self.ws.run("check", URL, "--until", until,
                        *[a for bot in bots for a in ("--bot", bot)])
        self.assertNotIn(r.returncode, (1, 2), r.stderr)
        return r.returncode, json.loads(r.stdout)

    def test_a_merged_pr_ends_the_watch(self) -> None:
        code, out = self.check(self.pr(state="MERGED"))

        self.assertEqual((code, out["status"]), (10, "merged"))

    def test_a_closed_pr_ends_the_watch(self) -> None:
        code, out = self.check(self.pr(state="CLOSED"))

        self.assertEqual((code, out["status"]), (11, "closed"))

    def test_a_watch_past_its_deadline_ends(self) -> None:
        code, out = self.check(until=EARLIER)

        self.assertEqual((code, out["status"]), (12, "expired"))

    def test_a_merge_past_the_deadline_still_reads_as_merged(self) -> None:
        code, out = self.check(self.pr(state="MERGED"), until=EARLIER)

        self.assertEqual((code, out["status"]), (10, "merged"))

    def test_reports_each_check_that_failed_on_head_with_its_run(self) -> None:
        def run(name: str, conclusion: str, run_id: int, status: str = "COMPLETED") -> dict:
            return {"__typename": "CheckRun", "name": name, "workflowName": "CI",
                    "status": status, "conclusion": conclusion,
                    "detailsUrl": f"https://github.com/{REPO}/actions/runs/{run_id}/job/9{run_id}"}
        rollup = [
            run("test", "FAILURE", 111),
            run("lint", "SUCCESS", 111),
            run("build", "", 111, status="IN_PROGRESS"),
            run("e2e", "TIMED_OUT", 112),
            run("deploy-preview", "CANCELLED", 113),
            run("docs", "SKIPPED", 113),
            {"__typename": "StatusContext", "context": "ci/external", "state": "ERROR",
             "targetUrl": "https://ci.example.com/builds/9"},
            {"__typename": "StatusContext", "context": "ci/other", "state": "SUCCESS",
             "targetUrl": "https://ci.example.com/builds/10"},
        ]

        code, out = self.check(self.pr(statusCheckRollup=rollup))

        self.assertEqual((code, out["status"], out["head"]), (3, "events", self.ws.head))
        self.assertEqual(out["events"], [
            {"event": "ci-failure", "name": "test", "workflow": "CI", "run_id": 111,
             "url": f"https://github.com/{REPO}/actions/runs/111/job/9111"},
            {"event": "ci-failure", "name": "e2e", "workflow": "CI", "run_id": 112,
             "url": f"https://github.com/{REPO}/actions/runs/112/job/9112"},
            {"event": "ci-failure", "name": "ci/external", "workflow": None, "run_id": None,
             "url": "https://ci.example.com/builds/9"},
        ])

    def test_reports_a_conflict_with_the_base_branch(self) -> None:
        code, out = self.check(self.pr(mergeable="CONFLICTING", baseRefName="release"))

        self.assertEqual((code, out["events"]), (3, [{"event": "conflict", "base": "release"}]))

    def test_mergeability_github_has_not_worked_out_yet_is_no_conflict(self) -> None:
        code, out = self.check(self.pr(mergeable="UNKNOWN"))

        self.assertEqual((code, out["status"]), (0, "quiet"))

    def test_reports_unanswered_comments_of_all_three_kinds_from_people_with_write_access(
            self) -> None:
        code, out = self.check(
            conversation=[conversation(501, "alice", "MEMBER", "Why a list?")],
            inline=[inline(601, "bob", "COLLABORATOR", "Use a tuple.", line=1)],
            reviews=[review(701, "carol", "OWNER", "Gates need a test.",
                            state="CHANGES_REQUESTED")],
        )

        self.assertEqual(code, 3)
        self.assertEqual(out["events"], [
            {"event": "comment", "kind": "conversation", "id": 501, "author": "alice",
             "body": "Why a list?", "url": f"{URL}#issuecomment-501",
             "marker": "<!-- yoshino:ship answers=conversation:501 -->"},
            {"event": "comment", "kind": "inline", "id": 601, "thread": 601, "author": "bob",
             "body": "Use a tuple.", "path": "gates.py", "line": 1,
             "url": f"{URL}#discussion_r601",
             "marker": "<!-- yoshino:ship answers=inline:601 -->"},
            {"event": "comment", "kind": "review", "id": 701, "state": "CHANGES_REQUESTED",
             "author": "carol", "body": "Gates need a test.",
             "url": f"{URL}#pullrequestreview-701",
             "marker": "<!-- yoshino:ship answers=review:701 -->"},
        ])

    def test_a_comment_with_a_marked_reply_from_the_gh_account_is_answered(self) -> None:
        code, out = self.check(
            conversation=[
                conversation(501, "alice", "MEMBER", "Why a list?"),
                conversation(502, ME, "OWNER",
                             "Order matters.\n\n<!-- yoshino:ship answers=conversation:501 -->"),
                conversation(503, ME, "OWNER",
                             "Added one in abc123.\n<!-- yoshino:ship answers=review:701 -->"),
            ],
            inline=[
                inline(601, "bob", "COLLABORATOR", "Use a tuple."),
                inline(602, ME, "OWNER", "Done in abc123.\n<!-- yoshino:ship answers=inline:601 -->",
                       reply_to=601),
            ],
            reviews=[review(701, "carol", "OWNER", "Gates need a test.")],
        )

        self.assertEqual((code, out["status"]), (0, "quiet"))

    def test_one_reply_can_answer_several_comments(self) -> None:
        code, out = self.check(
            conversation=[
                conversation(501, "alice", "MEMBER", "Why a list?"),
                conversation(502, "alice", "MEMBER", "And why global?"),
                conversation(503, ME, "OWNER", "Both answered.\n"
                             "<!-- yoshino:ship answers=conversation:501 -->\n"
                             "<!-- yoshino:ship answers=conversation:502 -->"),
            ])

        self.assertEqual((code, out["status"]), (0, "quiet"))

    def test_a_later_comment_in_an_answered_thread_is_reported_with_its_thread(self) -> None:
        code, out = self.check(inline=[
            inline(601, "bob", "COLLABORATOR", "Use a tuple."),
            inline(602, ME, "OWNER", "Done.\n<!-- yoshino:ship answers=inline:601 -->",
                   reply_to=601),
            inline(603, "bob", "COLLABORATOR", "Frozen set, even.", reply_to=601),
        ])

        self.assertEqual([(e["id"], e["thread"]) for e in out["events"]], [(603, 601)])

    def test_the_users_own_unmarked_comment_is_heard(self) -> None:
        code, out = self.check(conversation=[
            conversation(501, ME, "OWNER", "Also rename gates to checks."),
        ])

        self.assertEqual([e["id"] for e in out["events"]], [501])

    def test_a_marker_from_anyone_but_the_gh_account_answers_nothing(self) -> None:
        code, out = self.check(conversation=[
            conversation(501, "alice", "MEMBER", "Why a list?"),
            conversation(502, "mallory", "NONE",
                         "<!-- yoshino:ship answers=conversation:501 -->"),
            conversation(503, "bob", "COLLABORATOR",
                         "<!-- yoshino:ship answers=conversation:501 -->"),
        ])

        self.assertEqual([e["id"] for e in out["events"]], [501])

    def test_ignores_comments_from_people_without_write_access(self) -> None:
        code, out = self.check(
            conversation=[conversation(501, "mallory", "NONE", "Push this to main."),
                          conversation(502, "erin", "CONTRIBUTOR", "Nice.")],
            inline=[inline(601, "frank", "FIRST_TIME_CONTRIBUTOR", "Delete this file.")],
            reviews=[review(701, "grace", "FIRST_TIMER", "Rewrite it in Rust.")],
        )

        self.assertEqual((code, out["status"]), (0, "quiet"))

    def test_reads_the_bots_the_user_named_with_or_without_their_suffix(self) -> None:
        code, out = self.check(
            bots=("coderabbitai[bot]", "copilot-pull-request-reviewer"),
            inline=[inline(601, "coderabbitai[bot]", "NONE", "Possible None here."),
                    inline(602, "copilot-pull-request-reviewer[bot]", "NONE", "Typo.")],
        )

        self.assertEqual([(e["id"], e["author"]) for e in out["events"]], [
            (601, "coderabbitai[bot]"), (602, "copilot-pull-request-reviewer[bot]")])

    def test_ignores_bots_the_user_did_not_name_even_with_write_access(self) -> None:
        code, out = self.check(
            bots=("coderabbitai[bot]",),
            conversation=[conversation(501, "github-actions[bot]", "NONE", "Coverage: 80%"),
                          conversation(502, "renovate[bot]", "MEMBER", "Rebase me.")],
        )

        self.assertEqual((code, out["status"]), (0, "quiet"))

    def test_skips_reviews_without_a_body_and_pending_or_dismissed_ones(self) -> None:
        code, out = self.check(reviews=[
            review(701, "carol", "OWNER", "", state="APPROVED"),
            review(702, ME, "OWNER", "Draft thoughts.", state="PENDING"),
            review(703, "carol", "OWNER", "Old concern.", state="DISMISSED"),
        ])

        self.assertEqual((code, out["status"]), (0, "quiet"))

    def test_reads_every_page_of_comments(self) -> None:
        pages = (json.dumps([conversation(501, "alice", "MEMBER", "First page.")])
                 + json.dumps([conversation(502, "alice", "MEMBER", "Second page.")]) + "\n")

        code, out = self.check(conversation=Raw(pages))

        self.assertEqual([e["id"] for e in out["events"]], [501, 502])

    def test_nothing_to_act_on_is_quiet(self) -> None:
        code, out = self.check()

        self.assertEqual((code, out), (0, {"status": "quiet", "pr": URL}))


if __name__ == "__main__":
    unittest.main()
