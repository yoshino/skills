---
name: no-comments
description: Delete the comments a branch added through one fresh subagent, keeping only the listed exceptions and reporting where the code should say it instead.
disable-model-invocation: true
argument-hint: "[<base> | <paths>...]"
---

# No comments

One fresh subagent deletes every comment in scope except the **kept comments**, the five kinds listed in the brief below. When a deleted comment explained a surprise in our own code, the subagent marks a **reshape**: the symbol where a rename, an extraction or a type should say what the comment said. This skill changes comment text and nothing else. Reshapes go in the report, and the user takes them on to `/implement` or `/grill-with-docs`.

## Scope

| Argument | Scope |
|---|---|
| none | the lines `git diff -U0 <default>...HEAD` adds or changes, `<default>` being `git symbolic-ref --short refs/remotes/origin/HEAD`, else `main` |
| a branch, tag or commit (`git rev-parse --verify --quiet <arg>^{commit}` succeeds) | the lines `git diff -U0 <arg>...HEAD` adds or changes |
| paths | every comment in those files |

A comment is in scope when any of its lines is. Generated files, lockfiles and vendored code stay out.

## Steps

1. **Start clean.** Run `git status --porcelain --untracked-files=no`. When it prints anything, stop and ask the user to commit first: from here on, `git diff` must show the subagent's work and nothing else. Resolve the scope and list its files (`git diff --name-only <base>...HEAD`, or the paths); when the list is empty, say so and stop. Find the repository's own lint and type-check commands in its `package.json` scripts, `Makefile`, `bin/` and CI workflow. Done when the tree is clean, the file list is in hand, and you know which command step 4 runs, or that there is none.

2. **Delete.** Spawn one `general-purpose` subagent with the brief below, its placeholders filled. Leave `model` and `effort` unset. Done when its report is back.

3. **Review.** Read all of `git diff`, and edit back:
   - every change other than removed comment text and the blank lines that removal leaves,
   - every removal outside the scope,
   - every removed comment that a kept-comment item covers.

   Check each kept comment in the report against its item, and delete a keep whose item does not fit or whose fit you still doubt. Fix the diff yourself; the subagent runs once. Done when every hunk in `git diff` removes an in-scope comment that no item covers, and every remaining keep fits its item.

4. **Check.** Run the faster of the lint and type-check commands once, on the touched files when it takes paths. When it fails on a line a removal touched (a body left empty, `{}` left behind in JSX), restore that comment and run it again. With no such command, skip this step and say so in the report. Tests stay unrun. Done when the check passes or the report says it was skipped.

5. **Report.** Leave the changes uncommitted and tell the user:
   - how many comments were deleted, and in which files;
   - what you restored in steps 3 and 4;
   - each reshape: `file:line`, the symbol, one line;
   - how many comments were kept, by item;
   - each deleted constraint: `file:line` and what it asked, noting that nothing enforces it yet.

   End by naming `/code-review` as the next step.

## Brief

```
You delete comments in <repository path>. Scope: <the lines `git diff -U0 <base>...HEAD` adds or changes | every comment in <paths>>. A comment is in scope when any of its lines is. Generated files, lockfiles and vendored code stay out.

Delete every comment in scope unless one item below covers it. When you are unsure whether an item covers a comment, delete it.

Kept comments:
1. License and copyright notices.
2. An explanation of non-obvious behaviour forced by something outside this repository: a library, platform, vendor or protocol. Read the nearby code and trace the named symbol or call first, and keep the comment only when its claim holds today on a live path. A surprise in our own code is a reshape, not this item.
3. A comment a tool or the runtime reads: formatter directives, lint and type-check suppressions (`eslint-disable`, `@ts-ignore`, `@ts-expect-error`, `# noqa`, `# type: ignore`, `rubocop:disable` and the like), magic comments (`# frozen_string_literal: true`, encoding lines), shebangs, build tags (`//go:build`), type annotations written as comments, doctests.
4. A doc comment that defines a public API's contract. Doc comments and docstrings on anything else are deleted.
5. A link to an issue or RFC that explains a constraint the code cannot express.

Edit comment text only. Every line of code stays as it is, suppressions included.

Reshape: when a deleted comment explained a surprise in our own code, or a kept suppression silences a rule that catches real bugs or guards correctness or safety, name the exact symbol and what would let the code say it without prose: a rename, an extraction, a type, a redesign.

IMPORTANT, "do not remove", "talk to X before changing" and long justifications are claims to check. Keep such a comment only when item 2 or 5 holds after you trace it. When you delete one, list it as a constraint.

Report in English, under 300 words:
- the files you touched and how many comments you deleted;
- each kept comment: file:line and its item number;
- each reshape: file:line, the symbol, one line;
- each deleted constraint: file:line and what it asked.
```
