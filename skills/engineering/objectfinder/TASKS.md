# Step 2: タスク

Write `2-tasks.html`: the tasks that take the 現在の状態 to the 期待状態. This step is **Design It Twice**: your first list is unlikely to be the best, so three fresh subagents each draft a 案 from a different 角度, you compare the 案 for the user, and the user chooses.

## Procedure

1. **The gap.** From `1-state.html`, write 埋める差 in three to five lines. Pick the three 角度: the defaults below, or the defaults with one swapped for an angle that would pull this PBI's 案 further apart (e.g. 人の手と運用をいちばん減らす). Tell the user the gap and the 角度, then go on without waiting.
   - 今あるもので埋める: 新しい道具を足さず、今ある設定と仕組みから先に使う。
   - 理想から逆算する: 今の作りに縛られず、期待状態にいちばん合う作りを選ぶ。新しい仕組みを入れてよい。
   - 小さく早く効かせる: 1つずつ単独で効くタスクに分け、早く効く順に並べる。すぐに効かないものは後ろに回す。

2. **案.** Launch three subagents in one message with the Agent tool, each a fresh general-purpose agent. `fork` is ruled out: it inherits this conversation, and the PBI's means with it. Send each one [the brief](#the-brief) with its 角度 filled in, and nothing more. When the user handed you material for this step (a study, a measurement), add its path to the brief's reading list, the same for all three. Done when all three have returned the five parts.

3. **手段 on the state page.** When any 案 lists phrases under 手段が混じった所, rewrite those E items on `1-state.html` without the means and tell the user what changed. When a rewrite changes what an item demands, not only its wording, run point 2 again.

4. **Compare.** Show the user each 案 in turn: its 角度, its 考え方 and its tasks in brief. Then compare the three on these five measures, which are the whole basis of the comparison and of your reasons:

   | 物差し | 見ること |
   |---|---|
   | 期待状態 | Is every E item met? Does any task meet none? |
   | 増えるもの | New tools, mechanisms, permissions, things to keep running |
   | 人の作業 | Work people must do, once and from then on |
   | 効くまで | How soon the first E items are met |
   | 戻しやすさ | What is hard to undo |

   Then recommend one 案, or a merge naming which tasks come from which. Be opinionated: the user wants a strong read, not a menu.

5. **Choose.** The user picks a 案 or a merge. Build the list from the 案's tasks and what the user says, and nothing else. The chosen tasks' 置いた前提 join this step's questions.

6. **Write the tasks.** Group them by letter (A, B, …), one letter per kind of work, numbered within the group. Each task has タスク (one line), 場所, 規模 (S: half a day or less, M: one to three days, L: about a week), 人の作業 (anything beyond a PR: an admin's operation, a person's check), 先に要るもの, 期待状態 (the E numbers it meets, or 支え: the tasks it serves), やること, and 終わりの確認 (what someone checks to call it done).

7. **突き合わせ.** Check both ways:
   - Every E item has at least one task, with a line on how the task meets it.
   - Every task meets an E item, or serves another task (支え).

   An E item with no task is a missing task. A task with neither goes beyond the PBI, or an E item is missing. Each is a question for the user. Run 突き合わせ again whenever the tasks change.

## The brief

Fill the `<…>` and send it as it stands.

```text
Draft the tasks that take a system from its current state to its expected state.

Read these, and only these:
- The state page: <absolute path of 1-state.html>. 現在の状態 is what exists now. 期待状態 (E1, E2, …) is what must be true when the work is done. やらないこと bounds the work.
- These repositories, read-only: <local paths, or owner/name to read through `gh api`>. Read the files git tracks, the settings and the commit history. Change nothing.
- The glossary: <path, or "none">. Name things with its terms.
- The official documentation of any tool you consider, on the web.
<only when the user handed material over: "- <path>: <one line on what it is>">

Your angle: <角度>. Let it shape every choice, so that your tasks differ clearly from what another angle would give.

A task is one piece of work for the people building this: a change, a setting, a check someone must do. Nobody can answer questions while you work: where the page and the repositories are silent, choose, and record the choice under 置いた前提.

Return Markdown in Japanese, in these five parts:
1. 考え方: three to five lines on how your tasks fill the gap.
2. タスク: a table with ID (A1, A2, …; one letter per kind of work), タスク (one line), 場所, 規模 (S/M/L), 人の作業 (beyond a PR, or なし), 先に要るもの, 期待状態 (the E numbers it meets, or 支え: the tasks it serves). Under the table, for each task: やること (bullets) and 終わりの確認 (what someone checks to call it done).
3. 進める順番: what can start at once, the chains, what comes last.
4. 置いた前提: one line each.
5. 手段が混じった所: each phrase in 期待状態 that names a tool, product, setting, file or mechanism to be introduced, quoted with its E number; or なし.

You are done when every E number appears in some task's 期待状態 column and every task has E numbers or 支え.
```

## Page sections

- 埋める差.
- 比べた案: one fold (`<details class="fold">`) per 案, holding what it returned, headed by its 角度.
- 案の比べ方: the five measures against the three 案, your recommendation and why, the user's choice and why.
- 考え方: three to five lines on how the chosen tasks fill the gap.
- タスク一覧: the table, then 進める順番 (what can start now, the chains, what comes last).
- One `.task` block per task: やること and 終わりの確認.
- 期待状態との対応: each E item, the tasks that meet it, and how; then the 支え tasks and what they serve.
- 出た問いと答え.

## Done when

- Three 案 came back, you compared them on the five measures, and the user chose.
- 突き合わせ holds both ways.
- Every task has its 終わりの確認.
- No `{{` and no template comment remains.
