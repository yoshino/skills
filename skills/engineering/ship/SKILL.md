---
name: ship
description: Push the branch, open its PR if there is none, and watch it through CI failures, conflicts and review comments until it is merged, closed, or a week has passed.
disable-model-invocation: true
argument-hint: "[<PR number> | <PR URL>] [+<bot>...] | stop"
---

# Ship

Ship takes a reviewed branch to GitHub and starts a **watch** (見張り) on its pull request: a session cron job that wakes in business hours, looks at the PR once through a script, and acts on each **event** (出来事): a CI failure on the head, a conflict with the base, an unanswered review comment. The watch ends when the PR is merged or closed, when its deadline passes (7 calendar days from the last `/yoshino:ship`), or on `/yoshino:ship stop`. Typing `/yoshino:ship` again at any time does only what the current state still lacks.

Two decisions stay with the user, and you hand each back: **merging** (auto-merge included) and **closing** the PR. When the PR looks ready, say so and leave the button to them; never run `gh pr merge` (with or without `--auto`) or `gh pr close`. Ship reviews no code; `/code-review` did that before.

**Pushing.** Every push is a plain `git push` of the PR's head branch, and history moves forward with merge commits: no rebase, no force push, no push to the base. When a push is rejected because the branch on GitHub has commits this checkout lacks (a suggestion committed on GitHub, the "Update branch" button), run `git pull --no-rebase origin <head>`, run the tests, and push again; a conflict there is handled as in **Conflict**.

`<skill>` is this skill's base directory. `<repo>` is the checkout's root (`git rev-parse --show-toplevel`).

## Business hours

The watch wakes on this cron schedule, in local time. To change the hours, change this line and nothing else:

`2-59/5 9-17 * * 1-5` (every 5 minutes, weekdays 9:00 to 18:00, off the :00 and :30 marks)

The watch wakes on public holidays too. Events that happen outside the hours are picked up by the first wake of the next business hours, because each check reads the PR as it stands.

## Arguments

| Argument | Meaning |
|---|---|
| none | the current branch's PR, opened when there is none |
| `<n>`, `#<n>` or a PR URL | that PR; its head branch must be checked out here |
| `+<bot>` (repeatable) | also read this bot's comments, e.g. `+coderabbitai[bot]`; passed to `check` as `--bot <bot>` |
| `stop` | end this session's watch (see **Stop**) |

## Start

1. **Facts.** In `<repo>` run:

   ```sh
   python3 -I <skill>/scripts/ship.py start [<PR>]
   ```

   Done when you hold its JSON. Every decision below reads from it.

2. **Refuse or go on.** Take the first row that fits, top to bottom:

   | Fact | Do |
   |---|---|
   | `pr` exists and `pr.mine` is false | Refuse: ship watches only PRs the gh account (`viewer`) opened. Stop. |
   | `pr` exists and `pr.checked_out` is false | Refuse: name `pr.head` and ask the user to switch to it in a checkout of `pr`'s repository, then type the command again. Stop. |
   | `pr.state` is `MERGED` or `CLOSED` | Say so: there is nothing to watch. Stop. |
   | `branch` is null or equals `default_branch` | Ask the user to move the work onto a feature branch. Stop. |
   | `uncommitted` is not empty | List every entry (status and path) and ask the user to commit or set them aside. Stop. |

   Done when you stopped, or no row fits.

3. **Push and open.**
   - `unpushed` not empty: `git push`, adding `-u origin <branch>` when the branch has no upstream.
   - `pr` is null: open a ready PR with `gh pr create --base <default_branch> --head <branch> --title <title> --body-file <file>`. Write the body with the `pr` skill's template (mattpocock/skills). When you know the spec issue (the one this session implemented from, or the issue a ticket in the commits names under `## Parent`), end the body with `Closes #<spec>`; when you do not, leave the line out.
   - `pr` exists: keep it as it is. A draft stays a draft.

   Done when the PR exists and `git status -sb` shows nothing ahead of the upstream.

4. **Watch.** Call `CronList` and look for a job whose prompt starts with `[yoshino:ship watch `.

   | Found | Do |
   |---|---|
   | a job for this PR | `CronDelete` it, then create the new one below: one job stays, and its deadline starts again from now. |
   | a job for another PR | `CronDelete` it and tell the user that the watch on that PR stopped, then create the new one. |
   | none | Create the job. |

   Create it with `CronCreate` (`recurring: true`, the cron line from **Business hours**) and this prompt, filled in:

   ```
   [yoshino:ship watch <PR URL>] In <repo>, run `python3 -I <skill>/scripts/ship.py check <PR URL> --until <deadline> [--bot <bot>]...`. Exit 0: reply "no change" and end the turn. Any other exit: act on its JSON as "On each wake" in <skill>/SKILL.md says. Merging and closing the PR stay with the user.
   ```

   `<deadline>` is `deadline` from step 1. Done when `CronList` shows exactly one `[yoshino:ship watch ` job, for this PR.

5. **First check.** Run the job's `check` command now and act on it as **On each wake** says. Running `start` and `check` while the user is here settles their permission prompts before the user walks away. Done when every event it reported is handled or put to the user.

6. **Tell the user**, briefly:
   - the PR URL, the deadline, and the business hours;
   - the watch lives in this session only: it wakes only while the conversation is idle, and stops when the session closes, so keep the session open over nights and weekends, and type `/yoshino:ship` again to resume after closing it;
   - a permission prompt during a fix halts the whole watch until answered, so auto mode or allow rules for the repository's test and build commands keep it going;
   - `/yoshino:ship stop` ends it.

## On each wake

The `check` exit status says what to do:

| Exit | Do |
|---|---|
| 0 | Reply "no change" and end the turn. |
| 10, 11, 12 | The watch is over (merged, closed, expired). `CronDelete` the job, report what ended it in one line (for an expiry, add that `/yoshino:ship` starts a new week), and send a `PushNotification`. |
| 3 | Handle the events below. |
| 1 | Report the error in one line and end the turn; the next wake tries again. On the third wake in a row with the same error, notify the user once; the job stays. |

Handle the events in this order: the conflict, then CI failures, then comments. Commit each fix on its own, run the tests that cover what you touched, push once, then post the replies, so every link to a commit resolves. An event you have already put to the user and that still waits on their answer gets one line ("still waiting on you about …") and nothing more.

### Conflict

`git fetch origin <base>`, then `git merge origin/<base>`. Resolve, run the repository's tests, commit the merge and push.

When resolving means choosing which behaviour survives (both sides changed the same behaviour in different ways), `git merge --abort`, show the user both sides, ask which to keep, and notify.

### CI failure

Each `ci-failure` names a check that failed on `head`.

- With a `run_id`, read the failure with `gh run view <run_id> --log-failed`. Without one, the check runs outside GitHub Actions: give the user its `url`, ask them to look, and notify.
- When this branch's change caused it, fix it and commit.
- When it has nothing to do with the change (a network timeout, a runner fault, a test the branch never touches failing on its own), rerun it once with `gh run rerun <run_id> --failed`. A check that fails again after its rerun is treated as caused by the branch.
- Count, in this conversation, each check whose fix you pushed and that failed again on the new head. On the third such failure in a row for one check, `CronDelete` the job, tell the user which check and what you tried, and notify.

### Comment

Each `comment` event is an unanswered comment from someone with write access, or from a bot the user named. Read its `body`, and for an `inline` one, the code at `path` and `line`. Then:

| The comment | Do |
|---|---|
| is right | Fix it, commit, and reply with what changed and a link to the commit (`https://github.com/<owner>/<repo>/commit/<sha>`). |
| is wrong, in your judgement | Change no code; reply with the reason. |
| asks a question | Answer it. |
| asks for a large change, or touches what the spec decided | Reply that you are checking with the PR's author, then ask the user and notify. Act on their answer at the next turn. |

Every comment you post on the PR carries the `marker` (目印) of each comment it answers, on its own line at the end of the body. The marker is how the next check knows the comment is answered; a comment of yours without one reads as the user's own and gets answered again. Post:

- to an `inline` comment, a reply in its thread: `gh api repos/<owner>/<repo>/pulls/<n>/comments/<thread>/replies -F body=@<file>`;
- to a `conversation` comment or a `review`, a conversation comment: `gh pr comment <PR URL> --body-file <file>`.

Resolving a thread is the reviewer's call; leave threads as they are.

## Notifications

Send a `PushNotification` (one line, under 200 characters, leading with what to act on) only when the watch ends, or when it needs the user: a large or spec comment, a conflict that needs a choice, a check still failing after three fixes, a failed check outside GitHub Actions, the same `check` error on three wakes in a row. Routine fixes and replies go without one.

## Stop

`/yoshino:ship stop`: call `CronList`, `CronDelete` every job whose prompt starts with `[yoshino:ship watch `, and name the PR whose watch ended. With no such job, say that nothing is being watched in this session.
