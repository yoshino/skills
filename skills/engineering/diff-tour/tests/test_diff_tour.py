"""Tests for diff_tour.py, through its command boundary only.

Each test builds a small real git repository in a temporary directory and runs
the command as a subprocess. Only GitHub (the `gh` CLI) is replaced, by a fake
executable on PATH; every branch-based test runs without a network.

Run: python3 -I -m unittest discover -s skills/engineering/diff-tour/tests
"""
import base64
import hashlib
import html
import http.server
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import textwrap
import threading
import unittest
import urllib.parse
import zlib
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "diff_tour.py"
BRANCH = "feature/#35-gates"
# Mermaid figures are drawn by headless Chrome with a pinned Mermaid that build
# downloads once; the tests share the real cache so they download it once too.
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
CACHE = os.environ.get("DIFF_TOUR_CACHE") or str(Path.home() / ".cache" / "diff-tour")
needs_chrome = unittest.skipUnless(Path(CHROME).exists(), f"no Chrome at {CHROME}")


def lines(n: int, prefix: str = "line") -> str:
    return "".join(f"{prefix} {i}\n" for i in range(1, n + 1))


def png(width: int, height: int) -> bytes:
    """A white PNG of the given size."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data)))
    rows = b"".join(b"\0" + b"\xff\xff\xff" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def png_size(data: bytes) -> tuple[int, int]:
    return struct.unpack(">II", data[16:24])


class Repo:
    """A throwaway git repository with a base on main and a feature branch."""

    def __init__(self, root: Path, home: Path):
        self.root = root
        self.home = home
        self.env = {
            **os.environ,
            "HOME": str(home),
            "DIFF_TOUR_CACHE": CACHE,
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@example.com",
        }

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

    def run(self, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-I", str(SCRIPT), *args], cwd=self.root,
            env={**self.env, **(env or {})}, capture_output=True, text=True,
        )


def make_repo(tmp: Path) -> Repo:
    """Base on main, then a feature branch that adds a migration, changes a
    model and the schema, deletes a helper, renames a file, removes a route,
    adds a fixture and a spec, and changes a plain file."""
    root = tmp / "sample-app"
    root.mkdir()
    home = tmp / "home"
    home.mkdir()
    repo = Repo(root, home)
    repo.git("init", "-q", "-b", "main")
    repo.write("app/models/release.rb", lines(10, "release"))
    repo.write("app/models/plain.rb", lines(5, "plain"))
    repo.write("app/helpers/old_helper.rb", lines(4, "old"))
    repo.write("lib/name_old.rb", lines(20, "name"))
    repo.write("db/schema.rb", lines(6, "schema"))
    repo.write("config/routes.rb", textwrap.dedent("""\
        Rails.application.routes.draw do
          resources :releases
          get "legacy", to: "legacy#show"
        end
    """))
    repo.base = repo.commit("base")

    repo.git("checkout", "-q", "-b", BRANCH)
    repo.write("db/migrate/20260101000000_add_gates.rb", lines(7, "migrate"))
    repo.write("app/models/release.rb", lines(10, "release") + lines(3, "gate"))
    repo.write("db/schema.rb", lines(6, "schema") + "gates\n")
    (root / "app/helpers/old_helper.rb").unlink()
    (root / "lib/name_old.rb").rename(root / "lib/name_new.rb")
    repo.write("config/routes.rb", textwrap.dedent("""\
        Rails.application.routes.draw do
          resources :releases
        end
    """))
    repo.write("spec/fixtures/gates.yml", lines(2, "fixture"))
    repo.write("spec/models/release_spec.rb", textwrap.dedent("""\
        RSpec.describe Release do
          it "blocks a release past its gate" do
            expect(true).to be(true)
          end
        end
    """))
    repo.write("app/models/plain.rb", lines(5, "plain").replace("plain 3", "plain three"))
    repo.head = repo.commit("feature")
    return repo


class RepoTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="diff-tour-test-"))
        self.repo = make_repo(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def facts(self, *args: str, env: dict | None = None) -> dict:
        r = self.repo.run("facts", *args, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def fake_gh(self, pr: dict) -> dict:
        """Put a fake `gh` first on PATH that logs its arguments and prints
        `pr` as `gh pr view --json` would. Returns the env to run with."""
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir(exist_ok=True)
        (self.tmp / "pr.json").write_text(json.dumps(pr))
        gh = bin_dir / "gh"
        gh.write_text(f'#!/bin/sh\necho "$@" >> "{self.tmp}/gh.log"\n'
                      f'cat "{self.tmp}/pr.json"\n')
        gh.chmod(0o755)
        return {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}

    def pr(self, **overrides) -> dict:
        return {
            "number": 49,
            "url": "https://github.com/acme/sample-app/pull/49",
            "title": "Release gates",
            "body": "Gates.\n\nCloses #12\ncloses #13\nFixes acme/other#7\n",
            "baseRefName": "main",
            "headRefName": BRANCH,
            "headRefOid": self.repo.head,
            **overrides,
        }


class FactsTest(RepoTest):
    def test_lists_every_changed_file_with_status_and_line_counts(self) -> None:
        facts = self.facts(BRANCH)

        files = {f["path"]: f for f in facts["files"]}
        self.assertEqual(sorted(files), [
            "app/helpers/old_helper.rb",
            "app/models/plain.rb",
            "app/models/release.rb",
            "config/routes.rb",
            "db/migrate/20260101000000_add_gates.rb",
            "db/schema.rb",
            "lib/name_new.rb",
            "spec/fixtures/gates.yml",
            "spec/models/release_spec.rb",
        ])
        self.assertEqual(
            {p: (f["status"], f["added"], f["deleted"]) for p, f in files.items()},
            {
                "app/helpers/old_helper.rb": ("deleted", 0, 4),
                "app/models/plain.rb": ("modified", 1, 1),
                "app/models/release.rb": ("modified", 3, 0),
                "config/routes.rb": ("modified", 0, 1),
                "db/migrate/20260101000000_add_gates.rb": ("added", 7, 0),
                "db/schema.rb": ("modified", 1, 0),
                "lib/name_new.rb": ("renamed", 0, 0),
                "spec/fixtures/gates.yml": ("added", 2, 0),
                "spec/models/release_spec.rb": ("added", 5, 0),
            },
        )
        self.assertEqual(files["lib/name_new.rb"]["old_path"], "lib/name_old.rb")
        self.assertEqual(
            {p: f["hunks"] for p, f in files.items()
             if p in ("app/models/release.rb", "config/routes.rb", "lib/name_new.rb",
                      "app/helpers/old_helper.rb", "db/migrate/20260101000000_add_gates.rb")},
            {"app/models/release.rb": [[11, 13]],
             "config/routes.rb": [[2, 2]],  # the removed line sat after line 2
             "lib/name_new.rb": [],
             "app/helpers/old_helper.rb": [],
             "db/migrate/20260101000000_add_gates.rb": [[1, 7]]})
        self.assertEqual(facts["base"]["sha"], self.repo.base)
        self.assertEqual(facts["head"]["sha"], self.repo.head)

    def test_picks_migrations_schema_deleted_files_and_removed_routes(self) -> None:
        facts = self.facts(BRANCH)

        picked = {(c["rule"], c["path"]) for c in facts["candidates"]}
        self.assertEqual(picked, {
            ("migration", "db/migrate/20260101000000_add_gates.rb"),
            ("schema", "db/schema.rb"),
            ("deleted-file", "app/helpers/old_helper.rb"),
            ("removed-route", "config/routes.rb"),
        })
        route = next(c for c in facts["candidates"] if c["rule"] == "removed-route")
        self.assertEqual(route["lines"], [
            {"side": "-", "line": 3, "text": '  get "legacy", to: "legacy#show"'},
        ])
        ids = [c["id"] for c in facts["candidates"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_picks_added_external_sends_and_data_deletion_outside_tests(self) -> None:
        self.repo.write("app/jobs/notify_job.rb", textwrap.dedent("""\
            class NotifyJob
              def perform(release)
                ReleaseMailer.ready(release).deliver_later
                Gate.where(release: release).delete_all
              end
            end
        """))
        self.repo.write("spec/jobs/notify_job_spec.rb",
                        "expect { job }.to have_enqueued_mail.and deliver_later\n")
        self.repo.commit("notify")

        facts = self.facts(BRANCH)

        picked = {(c["rule"], c["path"]): c["lines"] for c in facts["candidates"]
                  if c["rule"] in ("outbound", "data-deletion")}
        self.assertEqual(picked, {
            ("outbound", "app/jobs/notify_job.rb"): [
                {"side": "+", "line": 3,
                 "text": "    ReleaseMailer.ready(release).deliver_later"}],
            ("data-deletion", "app/jobs/notify_job.rb"): [
                {"side": "+", "line": 4,
                 "text": "    Gate.where(release: release).delete_all"}],
        })

    def test_reads_a_pr_from_github_with_its_closing_references(self) -> None:
        self.repo.git("checkout", "-q", "main")
        env = self.fake_gh(self.pr())

        facts = self.facts("49", env=env)

        self.assertEqual(facts["pr"]["number"], 49)
        self.assertEqual(facts["pr"]["url"], "https://github.com/acme/sample-app/pull/49")
        self.assertEqual(facts["pr"]["closes"], ["#12", "#13", "acme/other#7"])
        self.assertIn("Closes #12", facts["pr"]["body"])
        self.assertEqual(facts["head"]["sha"], self.repo.head)
        self.assertEqual(facts["base"]["sha"], self.repo.base)
        self.assertEqual(len(facts["files"]), 9)
        self.assertIn("pr view 49", (self.tmp / "gh.log").read_text())

    def test_fails_when_the_pr_head_is_not_in_the_local_repo(self) -> None:
        env = self.fake_gh(self.pr(headRefOid="1" * 40))

        r = self.repo.run("facts", "#49", env=env)

        self.assertEqual(r.returncode, 1)
        self.assertIn("git fetch", r.stderr)

    def test_targets_the_current_branch_when_given_nothing(self) -> None:
        facts = self.facts()

        self.assertEqual(facts["head"]["sha"], self.repo.head)
        self.assertEqual(facts["branch"], BRANCH)
        self.assertIsNone(facts["pr"])
        self.assertEqual(facts["page"], str(
            self.repo.home / "diff-tours" / "sample-app"
            / f"feature-35-gates-{self.repo.head[:7]}.html"))


GATES_FILES = """\
    app/models/release.rb
    db/migrate/*
    db/schema.rb
    spec/models/release_spec.rb"""
CLEANUP_FILES = """\
    app/helpers/old_helper.rb
    app/models/plain.rb
    config/routes.rb
    lib/name_new.rb"""


def candidate_id(facts: dict, rule: str) -> str:
    return next(c["id"] for c in facts["candidates"] if c["rule"] == rule)


def draft(facts: dict, *, gates_body: str = "", gates_files: str = GATES_FILES,
          cleanup_files: str = CLEANUP_FILES, skip: str = "spec/fixtures/*",
          doors: str | None = None) -> str:
    """A valid draft for the fixture repo: the migration is the one-way door
    and its real diff sits in the gates chapter. Keyword arguments swap one
    part to break it."""
    if doors is None:
        doors = "\n".join(
            f'<dt-door candidate="{c["id"]}" door="'
            + ('one-way">adds the gates table' if c["rule"] == "migration"
               else 'two-way">easy to put back')
            + "</dt-door>"
            for c in facts["candidates"])
    return f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><title>リリースの判定</title></head>
<body>
<dt-meta spec="#40"></dt-meta>
<p class="lead">リリースを判定で止められるようにする。</p>
<dt-doors>
{doors}
</dt-doors>
<dt-toc></dt-toc>
<dt-chapter id="ch-gates" title="リリースの判定" tickets="#12" blast="releases">
  <p>判定を通らないリリースは止まる。</p>
  {gates_body}
  <dt-diff path="db/migrate/20260101000000_add_gates.rb"></dt-diff>
  <dt-files>
{gates_files}
  </dt-files>
</dt-chapter>
<dt-chapter id="ch-cleanup" title="使われないコードの片付け" tickets="#13" blast="admin">
  <p>古い helper と route を消す。</p>
  <dt-files>
{cleanup_files}
  </dt-files>
</dt-chapter>
<dt-skip reason="テストの fixture">{skip}</dt-skip>
</body></html>
"""


class BuildTest(RepoTest):
    def setUp(self) -> None:
        super().setUp()
        self.facts_json = self.facts(BRANCH)

    def build(self, text: str, env: dict | None = None) -> subprocess.CompletedProcess:
        facts_path = self.tmp / "facts.json"
        facts_path.write_text(json.dumps(self.facts_json), encoding="utf-8")
        draft_path = self.tmp / "draft.html"
        draft_path.write_text(text, encoding="utf-8")
        return self.repo.run("build", str(facts_path), str(draft_path), env=env)

    def build_ok(self, text: str) -> str:
        r = self.build(text)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return Path(r.stdout.strip().splitlines()[-1]).read_text(encoding="utf-8")

    def assert_fails(self, text: str, *needles: str) -> str:
        r = self.build(text)
        self.assertEqual(r.returncode, 1, r.stdout)
        for needle in needles:
            self.assertIn(needle, r.stderr)
        self.assertFalse((self.repo.home / "diff-tours").exists(),
                         "a failed build must not write a page")
        return r.stderr

    def test_writes_the_page_under_home_and_prints_its_path(self) -> None:
        r = self.build(draft(self.facts_json))

        self.assertEqual(r.returncode, 0, r.stderr)
        expected = (self.repo.home / "diff-tours" / "sample-app"
                    / f"feature-35-gates-{self.repo.head[:7]}.html")
        self.assertEqual(r.stdout.strip().splitlines()[-1], str(expected))
        self.assertNotIn("#", expected.name)
        page = expected.read_text(encoding="utf-8")
        self.assertIn(self.repo.head, page)
        self.assertNotIn("<dt-", page)

    def test_fails_naming_a_file_that_belongs_nowhere(self) -> None:
        self.assert_fails(
            draft(self.facts_json, cleanup_files=CLEANUP_FILES.replace("    lib/name_new.rb", "")),
            "lib/name_new.rb")

    def test_fails_naming_a_file_listed_in_two_chapters(self) -> None:
        self.assert_fails(
            draft(self.facts_json, gates_files=GATES_FILES + "\n    app/models/plain.rb"),
            "app/models/plain.rb", "ch-gates", "ch-cleanup")

    def test_shows_where_each_file_changed_as_file_and_line(self) -> None:
        page = self.build_ok(draft(self.facts_json))

        text = re.sub(r"<[^>]+>", " ", page)
        self.assertRegex(text, r"app/models/release\.rb\s+11-13\s")
        self.assertRegex(text, r"config/routes\.rb\s+2\s")

    def test_links_each_changed_range_into_the_pr_diff(self) -> None:
        env = self.fake_gh(self.pr())
        self.facts_json = self.facts("49", env=env)

        r = self.build(draft(self.facts_json), env=env)

        self.assertEqual(r.returncode, 0, r.stderr)
        page = Path(r.stdout.strip()).read_text(encoding="utf-8")
        anchor = hashlib.sha256(b"app/models/release.rb").hexdigest()
        self.assertIn(f"https://github.com/acme/sample-app/pull/49/files#diff-{anchor}R11",
                      page)

    def test_takes_a_file_one_chapter_matches_twice(self) -> None:
        self.build_ok(draft(
            self.facts_json,
            gates_files=GATES_FILES + "\n    db/migrate/20260101000000_add_gates.rb"))

    def test_fails_on_a_reference_to_a_file_missing_at_head(self) -> None:
        self.assert_fails(
            draft(self.facts_json, gates_body='<dt-ref path="app/models/gate.rb"></dt-ref>'),
            "app/models/gate.rb")

    def test_fails_on_a_reference_past_the_end_of_the_file(self) -> None:
        # release.rb has 13 lines at HEAD.
        self.build_ok(draft(self.facts_json,
                            gates_body='<dt-ref path="app/models/release.rb" lines="11-13"></dt-ref>'))
        shutil.rmtree(self.repo.home / "diff-tours")
        self.assert_fails(
            draft(self.facts_json,
                  gates_body='<dt-ref path="app/models/release.rb" lines="11-14"></dt-ref>'),
            "app/models/release.rb", "14")

    def test_fails_when_a_candidate_has_no_verdict(self) -> None:
        schema = candidate_id(self.facts_json, "schema")
        migration = candidate_id(self.facts_json, "migration")
        doors = "\n".join(
            f'<dt-door candidate="{c["id"]}" door="'
            + ("one-way" if c["id"] == migration else "two-way") + '">why</dt-door>'
            for c in self.facts_json["candidates"] if c["id"] != schema)

        self.assert_fails(draft(self.facts_json, doors=doors), schema, "db/schema.rb")

    def test_fails_when_head_moved_after_facts(self) -> None:
        self.repo.write("app/models/plain.rb", "later\n")
        moved = self.repo.commit("after facts")

        self.assert_fails(draft(self.facts_json), self.repo.head[:12], moved[:12], "facts")

    def test_fails_when_the_pr_head_moved_after_facts(self) -> None:
        env = self.fake_gh(self.pr())
        self.facts_json = self.facts("49", env=env)
        self.repo.write("app/models/plain.rb", "later\n")
        moved = self.repo.commit("pushed after facts")
        env = self.fake_gh(self.pr(headRefOid=moved))

        r = self.build(draft(self.facts_json), env=env)

        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(moved[:12], r.stderr)

    def test_says_head_moved_when_the_new_pr_head_is_not_fetched(self) -> None:
        env = self.fake_gh(self.pr())
        self.facts_json = self.facts("49", env=env)
        env = self.fake_gh(self.pr(headRefOid="2" * 40))

        r = self.build(draft(self.facts_json), env=env)

        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("HEAD moved", r.stderr)
        self.assertIn("2" * 12, r.stderr)

    def test_fills_the_real_diff_exactly_as_git_prints_it(self) -> None:
        path = "db/migrate/20260101000000_add_gates.rb"
        page = self.build_ok(draft(self.facts_json))

        pre = re.search(r'<pre class="diff"><code>(.*?)</code></pre>', page, re.S)
        self.assertIsNotNone(pre)
        shown = html.unescape(re.sub(r"<[^>]+>", "", pre.group(1)))
        self.assertEqual(shown, self.repo.git("diff", self.repo.base, self.repo.head, "--", path))

    def test_line_counts_add_up_to_the_facts(self) -> None:
        page = self.build_ok(draft(self.facts_json))

        total = re.search(r'class="total" data-added="(\d+)" data-deleted="(\d+)"', page)
        self.assertEqual((int(total.group(1)), int(total.group(2))), (19, 6))
        self.assertEqual(int(total.group(1)), sum(f["added"] for f in self.facts_json["files"]))
        self.assertEqual(int(total.group(2)), sum(f["deleted"] for f in self.facts_json["files"]))

    def test_fails_on_holes_left_from_the_template(self) -> None:
        self.assert_fails(draft(self.facts_json, gates_body="<p>{{今できるようになったこと}}</p>"),
                          "{{")
        self.assert_fails(draft(self.facts_json, gates_body="<!-- 図を1つ置く -->"),
                          "comment")

    def test_fails_when_a_one_way_door_has_no_real_diff_in_its_chapter(self) -> None:
        doors = "\n".join(
            f'<dt-door candidate="{c["id"]}" door="'
            + ("one-way" if c["rule"] in ("migration", "schema") else "two-way")
            + '">why</dt-door>'
            for c in self.facts_json["candidates"])

        self.assert_fails(draft(self.facts_json, doors=doors), "db/schema.rb", "<dt-diff")

    def test_takes_a_one_way_door_the_agent_found_beyond_the_rules(self) -> None:
        doors = draft(self.facts_json).split("<dt-doors>")[1].split("</dt-doors>")[0]
        extra = '<dt-door path="app/models/plain.rb" door="one-way">rewrites stored names</dt-door>'

        self.assert_fails(draft(self.facts_json, doors=doors + extra),
                          "app/models/plain.rb", "<dt-diff")
        page = self.build_ok(draft(
            self.facts_json, doors=doors + extra,
            gates_body="", cleanup_files=CLEANUP_FILES).replace(
                "<p>古い helper と route を消す。</p>",
                '<p>古い helper と route を消す。</p><dt-diff path="app/models/plain.rb"></dt-diff>'))
        slow = re.search(r'<ol class="slow">(.*?)</ol>', page, re.S).group(1)
        self.assertIn("app/models/plain.rb", slow)
        self.assertIn("rewrites stored names", slow)

    def test_takes_only_test_names_that_exist_at_head(self) -> None:
        table = ('<table><tr><td>止まる</td><td><dt-test file="spec/models/release_spec.rb">'
                 '{name}</dt-test></td></tr><tr><td>解除できる</td><td></td></tr></table>')

        page = self.build_ok(draft(
            self.facts_json, gates_body=table.format(name="blocks a release past its gate")))
        self.assertIn("spec/models/release_spec.rb:2", page)
        shutil.rmtree(self.repo.home / "diff-tours")

        self.assert_fails(
            draft(self.facts_json, gates_body=table.format(name="lets admins override")),
            "lets admins override", "spec/models/release_spec.rb")

    def test_fills_a_whole_block_with_the_lines_at_head(self) -> None:
        page = self.build_ok(draft(
            self.facts_json, gates_body='<dt-code path="app/models/release.rb" lines="10-12"></dt-code>'))

        block = re.search(r'<pre class="code"><code>(.*?)</code></pre>', page, re.S)
        self.assertEqual(html.unescape(re.sub(r"<[^>]+>", "", block.group(1))),
                         "release 10\ngate 1\ngate 2\n")
        shutil.rmtree(self.repo.home / "diff-tours")

        self.assert_fails(draft(
            self.facts_json, gates_body='<dt-code path="app/models/release.rb" lines="12-20"></dt-code>'),
            "app/models/release.rb:20")

    @needs_chrome
    def test_draws_a_mermaid_figure_into_the_page_as_svg_for_light_and_dark(self) -> None:
        figure = ('<figure class="sketch"><dt-mermaid>\n'
                  "flowchart LR\n"
                  "  R[リリース] --&gt; G{判定}\n"
                  "  G --> S[止める]:::add\n"
                  "</dt-mermaid></figure>")

        page = self.build_ok(draft(self.facts_json, gates_body=figure))

        self.assertNotIn("<script", page)
        drawn = re.search(r'<figure class="sketch">(.*?)</figure>', page, re.S).group(1)
        self.assertEqual(len(re.findall(r"<svg\b", drawn)), 2)
        for label in ("リリース", "判定", "止める"):
            self.assertEqual(drawn.count(f">{label}<"), 2, label)
        # A node marked :::add takes the page's added-line colours, light then dark.
        self.assertIn("#e3f6e8", drawn)
        self.assertIn("#12301c", drawn)

    @needs_chrome
    def test_fails_naming_a_mermaid_figure_that_does_not_draw(self) -> None:
        broken = "<dt-mermaid>flowchart LR\n  A --></dt-mermaid>\n<dt-mermaid> </dt-mermaid>"
        text = draft(self.facts_json, gates_body=broken)
        line = text[:text.index("<dt-mermaid>")].count("\n") + 1

        stderr = self.assert_fails(text, f"line {line}: <dt-mermaid> does not draw",
                                   "Parse error", f"line {line + 2}: <dt-mermaid> is empty")
        self.assertNotIn("classDef", stderr, "the error quotes only what the draft wrote")

    def test_embeds_a_screenshot_in_the_page(self) -> None:
        (self.tmp / "shots").mkdir()
        image = png(4, 3)
        (self.tmp / "shots" / "home.png").write_bytes(image)

        page = self.build_ok(draft(self.facts_json, gates_body=(
            '<figure class="shot"><dt-shot src="shots/home.png" alt="ホーム"></dt-shot></figure>')))

        img = re.search(r'<figure class="shot">(<img [^>]*>)</figure>', page).group(1)
        self.assertIn(f'src="data:image/png;base64,{base64.b64encode(image).decode()}"', img)
        self.assertIn('alt="ホーム"', img)
        self.assertIn('width="4" height="3"', img)

    def test_fails_naming_a_screenshot_that_is_missing_or_not_a_png(self) -> None:
        (self.tmp / "shots").mkdir()
        (self.tmp / "shots" / "notes.png").write_text("not an image")
        text = draft(self.facts_json, gates_body=(
            '<dt-shot src="shots/none.png" alt="a"></dt-shot>\n'
            '<dt-shot src="shots/notes.png" alt="b"></dt-shot>\n'
            '<dt-shot src="shots/notes.png"></dt-shot>'))
        line = text[:text.index("<dt-shot")].count("\n") + 1

        self.assert_fails(text, f'line {line}: <dt-shot> src="shots/none.png"',
                          f'line {line + 1}: <dt-shot> src="shots/notes.png" is not a PNG',
                          f'line {line + 2}: <dt-shot> needs alt="…"')

    def test_lists_every_malformed_declaration_in_one_run(self) -> None:
        text = (draft(self.facts_json,
                      gates_files=GATES_FILES + "\n    app/nothing/*",
                      gates_body='<dt-diff path="config/application.rb"></dt-diff><dt-figure></dt-figure>')
                .replace('blast="admin"', 'blast="admin pages"')
                .replace("<dt-toc></dt-toc>", "")
                .replace("</head>", '<script src="https://cdn.example.com/x.js"></script></head>'))

        self.assert_fails(text, "app/nothing/*", "config/application.rb", "admin pages",
                          "<dt-toc>", "<dt-figure>", "cdn.example.com")


LOGIN = """<!doctype html><meta charset="utf-8"><title>ログイン</title>
<form method="post" action="/session"><input id="email" name="email"><button>ログインする</button></form>"""
HOME = """<!doctype html><meta charset="utf-8"><title>ホーム</title><h1>ようこそ {user}</h1>
<section id="waiver" style="width: 300px; height: 120px"><p id="state">有効</p>
<button onclick="if (confirm('撤回しますか')) document.getElementById('state').textContent = '撤回済み'">
撤回する</button></section>"""


class App(http.server.BaseHTTPRequestHandler):
    """A two-page app to shoot: a login form that sets a cookie, then a page
    whose button asks before it changes anything."""

    def log_message(self, *args) -> None:
        pass

    def send(self, status: int, body: str = "", **headers: str) -> None:
        self.send_response(status)
        for k, v in {"Content-Type": "text/html; charset=utf-8", **headers}.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self) -> None:
        cookie = self.headers.get("Cookie", "")
        user = urllib.parse.unquote(cookie.removeprefix("user=")) if cookie else ""
        if self.path == "/login":
            self.send(200, LOGIN)
        elif self.path == "/home" and user:
            self.send(200, HOME.format(user=html.escape(user)))
        else:
            self.send(303, Location="/login")

    def do_POST(self) -> None:
        form = urllib.parse.parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        self.send(303, Location="/home",
                  Set_Cookie=f"user={urllib.parse.quote(form['email'][0])}; Path=/")


class ShootTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="diff-tour-shoot-test-"))
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), App)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.shots = self.tmp / "shots"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def shoot(self, plan: dict) -> subprocess.CompletedProcess:
        path = self.tmp / "plan.json"
        path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
        return subprocess.run([sys.executable, "-I", str(SCRIPT), "shoot", str(path), str(self.shots)],
                              capture_output=True, text=True, timeout=120)

    @needs_chrome
    def test_logs_in_presses_through_a_confirm_and_shoots_the_page_and_one_part(self) -> None:
        r = self.shoot({"url": self.url, "steps": [
            {"go": "/login"},
            {"fill": "#email", "with": "admin@example.com"},
            {"click": "button", "text": "ログインする"},
            {"wait": "h1", "text": "ようこそ admin@example.com"},
            {"click": "button", "text": "撤回する"},
            {"wait": "#state", "text": "撤回済み"},
            {"shot": "home.png"},
            {"shot": "waiver.png", "of": "#waiver"},
        ]})

        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.split(), [str(self.shots / "home.png"), str(self.shots / "waiver.png")])
        self.assertEqual(png_size((self.shots / "home.png").read_bytes()), (1280, 900))
        width, height = png_size((self.shots / "waiver.png").read_bytes())
        self.assertTrue(300 <= width < 400 and 120 <= height < 200, (width, height))

    @needs_chrome
    def test_fails_naming_the_step_that_found_nothing_and_shoots_where_it_stopped(self) -> None:
        r = self.shoot({"url": self.url, "timeout": 2, "steps": [
            {"go": "/login"},
            {"click": "button", "text": "存在しない"},
        ]})

        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("step 2", r.stderr)
        self.assertIn("存在しない", r.stderr)
        self.assertEqual(png_size((self.shots / "failed.png").read_bytes()), (1280, 900))

    def test_shoots_only_an_app_running_on_this_machine(self) -> None:
        r = self.shoot({"url": "https://example.com", "steps": [{"go": "/"}]})

        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("localhost", r.stderr)
        self.assertFalse(self.shots.exists())


if __name__ == "__main__":
    unittest.main()
