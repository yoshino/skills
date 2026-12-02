# Step 4: 流れ

Write `4-flow.html`: the **オブジェクトの流れ**, how the central object changes its 状態 from the moment it exists until it closes, with the other objects around it; and the **人が触る場所** where people meet each object. Screens are not designed here: when the system has them, a screen is one more 人が触る場所.

Use step 3's names as they are: its objects, properties, values and actions.

## Procedure

1. **Center.** Choose the central object: the one whose 状態 carries the work from start to end, usually the one most やりたいこと touch.

2. **Draw.** In a Mermaid `stateDiagram-v2`:
   - The central object is a composite state (`state "注文" as Order { … }`) holding one state per 状態 value.
   - `[*]` marks where it comes into being, with what brings it: an outside event, the system, a person's action.
   - Every transition is labelled with its trigger: a property the system sets (`支払い＝済み`), or a person's action in 「」 (`「承認する」`).
   - Closed values take `class … closed`.
   - The other objects stand beside it, linked where they act on it. A property that moves apart from 状態 is drawn as its own branch or loop, never as a 状態 value.

3. **Transitions.** Make a table with one row per arrow: from, to, trigger, who (the system or a person), tasks. A transition left out of the figure gets a row too, saying why.

4. **Correspondence.** List every object, property and action from step 3 with where it enters the flow: for a property, who sets it and when; for an action, how it changes 状態, or that it does not. A name with no place is a gap: the flow lacks a path, or step 3 has a name too many.

5. **Paths.** List the common cases, each with the states it passes through and the people's actions on the way.

6. **人が触る場所.** For each object, and each situation in which it shows up differently, name where people see or operate it: an existing tool, a notification, a screen.

7. **Gaps.** Walk every state: a transition nobody performs, a value with no way out, a person's action with nothing after it. Each is a question; once decided, it goes back to the tasks (SKILL.md, Back to the tasks).

## Page sections

- オブジェクトの流れ: the figure, then a paragraph walking it from `[*]`, ending with the tasks the figure leaves out (those that bring no objects) and why.
- 状態の移り方: the table.
- ステップ3の言葉との対応.
- よくある道筋: table 場合, 通る状態, 人のアクション.
- 人が触る場所: table オブジェクト, 場面, 人が触る場所, 補足, タスク.
- A walkthrough for each recurring person's action that spans several places (a weekly review and the like): numbered rows of who does what, where. Left out when there is none.
- タスクに戻した所, when any.
- 出た問いと答え.

## Done when

- Every 状態 value is in the figure with a way in, and every value not closed has a way out.
- Every arrow has a row in 状態の移り方.
- Every object, property and action of step 3 is in the correspondence.
- Every object has a 人が触る場所.
- The screenshot shows the figure drawn whole.
