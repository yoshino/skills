---
name: diff-tour
description: Turn a PR or branch diff into a 差分ツアー, a page that explains the code as it now stands, chapter by spec behaviour, so its author can decide to merge.
disable-model-invocation: true
---

# Diff tour

A 差分ツアー explains one diff, from the merge base to the current HEAD, to the developer who wrote its spec but not its code. It is split into **chapters** (章), one per group of spec behaviour in the spec's order, and puts the **one-way doors** up front, each with its real diff. The reader finishes able to say what each chapter added, to have read every one-way door, and to decide on the merge.

The page explains the code that exists now. Leave out how review or retro changed it, every judgement of quality, and every piece of advice: finding problems was `/code-review`'s job and it is done. Write the page in Japanese, using the target repository's glossary terms as they are.

Everything countable, extractable or checkable comes from the script, never from you: line counts, SHAs, links, real diffs and code, test lines. You decide the chapters, assign the files, judge the doors, and draw and write.

The target repository is read-only. Read code with `git show <head>:<path>` and diffs with `git diff <base> <head> -- <path>`; leave the checkout, the index, the refs, and the app's databases and services alone, and run no tests. The one exception is step 5: after the user says yes, it runs a copy of HEAD elsewhere to take screenshots, and removes it.

`<skill>` below is this skill's base directory. `<work>` is a fresh directory in your scratchpad when there is one, else from `mktemp -d`.

## Steps

1. **Facts.** The argument is a PR number or URL, a branch name, or nothing. With nothing, ask `gh pr view --json number` for the current branch and use the PR when there is one. In the target repository run:

   ```sh
   python3 -I <skill>/scripts/diff_tour.py facts [<pr-or-branch>] > <work>/facts.json
   ```

   When it says the PR head is not local, tell the user the `git fetch` it names and stop. Done when `facts.json` exists and you have read its `warnings`, the file list and every candidate.

2. **Spec.** Find the spec and the tickets through the PR's `closes`: `gh issue view <n> --json title,body` for each. The tickets name the spec under `## Parent`; the spec is the one with user stories and implementation decisions. With no PR, or no spec among them, ask the user where the spec is. When they say there is none, the chapters come from the diff (step 3), and `spec="none"` goes in step 7. Read the target repository's glossary (`GLOSSARY.md` or `CONTEXT.md`) and the ADRs it points to. Done when you have read the glossary and its ADRs, and either the whole spec and every ticket's title, or the user's answer that there is no spec.

3. **Chapters.** Cut the final diff by spec behaviour, never by ticket or commit: one chapter per group of behaviour, in the spec's order, about 4–8 for an integration branch and fewer for a small diff. Give every changed file in the facts exactly one home:
   - the chapter whose behaviour it serves; a test file goes with the behaviour it checks;
   - 「spec に対応しない変更」, a last chapter for changes no spec behaviour asked for (left out when there is no spec);
   - a `<dt-skip>` group: fixtures, lockfiles and generated files.

   A file several chapters touch belongs to the one it mainly serves; the others point at it. Done when you have a written list placing every path in `facts.json` once.

4. **Doors.** Judge each candidate in the facts, one by one, as a **one-way door** (destructive, or a decision that is hard to reverse: a schema migration, deleted data, anything sent outside, a removed route others call) or a **two-way door** (cheap to roll back). Read the candidate's lines in the diff before judging. Then look past the rules for one-way doors they missed, and add each. Done when every candidate has a verdict with a one-sentence reason, and you have looked through every chapter's files for missed one-way doors.

5. **Try it.** Copy `<skill>/template.html` to `<work>/draft.html`; its comments say how to fill each part. Decide what in the diff a person can touch: a screen, a command, an endpoint. Fill the draft's 「動かして確かめる」 with how to start it and, for each thing, the steps and what the reader should see; for each screen, take a screenshot of HEAD running. `<skill>/references/trying.md` says how, and the run starts only after the user's yes. With nothing to touch, delete the section. Done when every `.try` has its steps, every screen has a screenshot you have looked at (unless the user said no, or the app would not start and you told them), and the run is cleaned up.

6. **Chapters, written.** `<skill>/references/figures.md` says which figure to draw and how to place real code. For each chapter, read its files at HEAD, then fill the template's chapter: the one sentence, the figure, the behaviour-to-test table, the test command, the files and the one-way doors' real diffs. The table and the files sit in folds the reader opens.
   - The figure is a picture of the chapter's shape: a Mermaid diagram, a before / after pair, or hand-built SVG, never a block of text. A method-by-method walk costs the reader as much as the diff itself.
   - Take test names by their names (`it "…"`, `test "…"`, `def test_…`), reading the test files only as far as finding them needs.
   - The test command is the one the repository itself uses.

   Done when every chapter has all six parts and no `{{` remains in it.

7. **Top.** Write the short name, the one sentence on what the diff does, `<dt-meta spec="…">`, the CI result as the PR body states it (`<dt-ci>`), the figure of the whole shape, every door verdict in `<dt-doors>`, and the `<dt-skip>` groups. Done when no `{{` and no HTML comment remains in the draft.

8. **Build.**

   ```sh
   python3 -I <skill>/scripts/diff_tour.py build <work>/facts.json <work>/draft.html
   ```

   It draws every `<dt-mermaid>` to SVG and lists every error at once, a figure that does not parse among them. Fix the draft and run it again. When it says HEAD moved, run step 1 again and redo the chapters the new commits touch. The first build downloads the pinned Mermaid once into `~/.cache/diff-tour`; when that fails, tell the user its error and stop. Done when it exits 0 and prints the page's path.

9. **Look.**

   ```sh
   python3 -I <skill>/scripts/diff_tour.py look <page> <work>/look
   ```

   It shoots the page with every fold open. Look at every segment it prints once, then fix everything you saw in one pass: overflowing figures, figure text too small to read, text crowding a figure, a sketch that reads like a real diff. Build again; a second look only confirms the exit status. Done when you have looked at every segment and the last build exits 0.

10. **Hand over.** `open <page>` and give the user its path, the number of chapters, the one-way doors by name, and the screens shot (or why none were). Done when the page is open.
