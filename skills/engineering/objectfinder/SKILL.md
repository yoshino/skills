---
name: objectfinder
description: Walk one PBI from its current and expected state to tasks, OOUI objects and the flow of those objects, choosing the tasks among options drafted without the PBI's means.
disable-model-invocation: true
argument-hint: <PBI の URL・番号・パス・本文>
---

# Objectfinder

Objectfinder takes one PBI through four steps and records each as a Japanese HTML page.

| Step | The page's question | Hands on | Procedure |
|---|---|---|---|
| 1 状態 | 今はどうなっていて、PBI が終わったら何が本当になっているべきか | 期待状態 E1, E2, … | [STATE.md](STATE.md) |
| 2 タスク | 現在の状態を期待状態にするには、何を作り、何を変えるか | タスク A1, B1, … | [TASKS.md](TASKS.md) |
| 3 オブジェクト | タスクが作る仕組みで、人は何を見て、何を操作するか | オブジェクト、プロパティ、アクション | [OBJECTS.md](OBJECTS.md) |
| 4 流れ | 中心のオブジェクトは、できてから閉じるまでに、どう状態を変えるか | オブジェクトの流れ、人が触る場所 | [FLOW.md](FLOW.md) |

**手段** (means: the tool, product, setting, file or mechanism that does the work) enters at step 2 and not before. The 期待状態 says what must be true; the PBI's own means appear on no page. The tasks are drafted by fresh subagents that read the state page and the repositories alone, so the PBI's means cannot narrow them. You read the PBI and know its means: keep them out of every page you write and every brief you send.

Words this skill uses beside the target repository's glossary (`GLOSSARY.md` or `CONTEXT.md`), whose terms every page uses as they are:

- **タスク**: one piece of work for the builders: a change, a setting, a check someone must do.
- **案**: one subagent's task list, drafted from one **角度** (angle).
- **やりたいこと**: what a person wants to do with the finished system, in one sentence. OOUI calls it a task; step 3 starts from these.

## Setup

- `<skill>` is this skill's base directory. `<work>` is a fresh directory in your scratchpad (else from `mktemp -d`), for screenshots.
- The argument is the PBI: a URL (read it through the connector that serves it), a number, a path, or pasted text. With none, ask for it.
- `<out>` is `tmp/<pbi>/` in the current repository, `<pbi>` being the PBI's number or a short ASCII slug. Before the first write, run `git check-ignore -q <out>index.html`; when it fails, ask the user where to write.
- When `<out>` already holds pages, read `index.html` for the steps already approved, and ask whether to go on from the next one.

## Pages

Each step writes one page, `1-state.html`, `2-tasks.html`, `3-objects.html` or `4-flow.html`, and keeps `index.html` current. Start every page from a copy of `<skill>/template.html`; its comments say what goes where, and each procedure file lists its page's sections.

- Write in Japanese, in short sentences, following the target repository's writing rules when it has them.
- Every page ends with 出た問いと答え: each question the step raised, and the user's answer.
- `index.html` lists the four steps, each with its question, what it hands on, and a link, then 決めたこと: every answer from every page's 出た問いと答え, linked back to its page.
- Figures are Mermaid in `<pre class="mermaid">`, outside every fold. After writing a page with a figure, shoot it and look at the PNG:

  ```sh
  "${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}" --headless=new --disable-gpu --hide-scrollbars \
    --user-data-dir="<work>/chrome" --window-size=1280,5000 --virtual-time-budget=10000 \
    --screenshot="<work>/<page>.png" "file://<out, absolute><page>.html"
  ```

  Mermaid loads from jsDelivr, so this needs the network. Fix the source and shoot again until every figure is drawn (no syntax-error box), no label is cut off, and the figure's bottom edge is in the shot (raise the window height when it is not).

## Steps

Work the steps in order. Entering a step, read its procedure file; it ends with the step's done-when.

**Step boundary.** When a step's done-when holds, load the `grilling` skill and put the step's open questions to the user in its rounds. Write each answer into the page, and into the tasks when it changes one. Then update `index.html`, tell the user the page's path, what was decided and what stays open, and stop. Enter the next step only on the user's approval; when they ask for changes, make them and stop again.

**Back to the tasks.** Steps 3 and 4 find gaps the task list missed: an action nobody receives, a property nobody sets, a state nobody moves. Each gap is a question. Once the user decides, change `2-tasks.html` (marking the task 「ステップ3で足した」 or 「ステップ4で足した」), run 突き合わせ from [TASKS.md](TASKS.md) again, and list the change under タスクに戻した所 on the page that found it.

## Hand over

After step 4 is approved, `open <out>index.html`. Tell the user how many 期待状態 items, tasks and objects there are, and that what comes next is `/to-spec` in this session, whose context now holds all of it, or their team's own way of cutting tickets.
