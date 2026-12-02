# Step 3: オブジェクト

Write `3-objects.html`: the system the tasks build, redrawn as the **objects** people see and operate. This is OOUI's object extraction, started from やりたいこと: the tasks are the builders' work, so first turn them into what people will do with the finished system.

An object has a name, **properties** (the information it holds), **actions** (what people do to it) and **relations** to other objects.

## Procedure

1. **やりたいこと.** For each task, write what people will do with the finished system because of it, one sentence each (〜を見る、〜を直す), numbered T1, T2, …. A task that leaves people nothing to see or operate (a one-off change, a permission, a setting) yields none.

2. **Nouns.** Sort each やりたいこと's nouns into objects and properties.
   - A noun that is created or removed on its own, or has actions of its own, is an object.
   - A value attached to something else is a property of that thing. Keep only the properties some やりたいこと uses.
   - The name of a piece of work (承認、対応、確認) is not an object; what is worked on is. The work's outcome becomes a property, its progress the 状態 property.
   - A place that holds objects (a list, an issue, a channel) shows them. It goes to 人が触る場所 in step 4.
   - Something from outside that people only read (an announcement, a notice) is not an object. The values people use from it become properties.
   - Something that happens to an object at most once and carries only a reason becomes two properties of that object: whether, and why.
   - Values that look like states but move apart (progress, and a reviewer's mark) are separate properties; 状態 holds one of them.
   - Say what one of each object is (one X per Y), and check that unit against how the thing gets fixed or handled.

3. **Verbs.** Make each やりたいこと's verbs actions on its objects. Merge similar verbs on one object (changing the title and changing the body make one 編集). Draw people's actions only; what the system does belongs to step 4's flow.

4. **Relations.** For each pair of related objects, set the multiplicity at both ends (`1`, `0..*`, `1..*`) and note the やりたいこと it came from.

5. **補い.** Add the actions the やりたいこと do not name but the object naturally has, marked 補い. Check each object for:
   - 作成、閲覧、編集、削除.
   - An action at both ends of each relation, to change it.

   An action whose doer is unclear (the system might do it) stays out and becomes a question. Record every action you added and every one you left out, with the reason.

6. **Values.** For each choice property (状態 and the like), list its values.

7. **Tasks.** Go through every task: the objects it brings, or なし with the reason.

8. **Gaps.** An object needs something no task makes: an action nobody receives, a property nobody sets, a value nobody can reach. Each is a question; once decided, it goes back to the tasks (SKILL.md, Back to the tasks).

9. **Glossary.** Name objects, properties and values with the target repository's glossary terms. Once the names hold, load the `domain-modeling` skill and settle them in that glossary: call out clashes, add the new terms.

## Page sections

- やりたいこと一覧: table ID, やりたいこと, オブジェクト, アクション, プロパティ, もとのタスク. In each sentence, mark objects, properties and actions with `<mark class="o">`, `<mark class="p">` and `<mark class="a">`.
- オブジェクト図: a Mermaid `classDiagram`. One class per object, with an ASCII id and its Japanese name (`class Order["注文"] { … }`), properties as `名前 : 型`, actions as `名前()`. Relations with the multiplicity at both ends and a label. One `note for` per class listing each action's T numbers or 補い. Under the figure, one paragraph per object saying what one of it is.
- リレーション: table リレーション, 多重度, 意味, 分かったやりたいこと.
- タスクとの対応: every task, its objects or なし, and a note.
- 抽出で判断したこと: what became an object and what did not, and why; the units; the actions added and left out; the values.
- タスクに戻した所, when any.
- 出た問いと答え.

## Done when

- Every やりたいこと maps to at least one object and action.
- Every action in the figure has its T numbers or 補い.
- Every object was checked for 作成・閲覧・編集・削除 and for actions at both relation ends, and 抽出で判断したこと records what was added and what was left out.
- Every relation is drawn with the multiplicity at both ends.
- Every task is in タスクとの対応.
- The names are in the target repository's glossary, or the user said to leave them out.
- The screenshot shows the figure drawn whole.
