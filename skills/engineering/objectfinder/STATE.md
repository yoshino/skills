# Step 1: 状態

Write `1-state.html`: the **現在の状態**, checked against the real thing, and the **期待状態**, numbered and free of 手段. Step 2's subagents read this page and nothing of the PBI, so everything the tasks must respect has to be on it.

## Procedure

1. **Read.** Read the PBI and every page it links to: child pages, linked issues, plans. Read the target repository's glossary and the ADRs it points to. Note every repository and system the PBI touches.

2. **Themes.** Group the PBI's concerns into three to six themes, each named by an outcome (e.g. 申し込む、知らせる、守る). Each theme gets a 現在 side and an 期待 side.

3. **現在.** Under each theme, list what exists now, as facts. Check each against the real thing by reading only: files and history in the repositories, settings through read-only API calls (`gh api` GETs and the like). Leave everything as you found it: no writes, no setting changes, no deploys. A claim you cannot see for yourself (a cloud console, a chat tool, a paging service) keeps the PBI's words and the mark `PBI 記載`. Every item you checked gets a row in 確認の根拠: what, the value you found, how you found it.

4. **期待.** Under each theme, write what must be true when the PBI is done, one checkable sentence per item, in terms a person can observe: how soon, who is reached, what is kept, what can no longer happen. Number the items E1, E2, … across the page. Scope words stay (which repositories, which kinds of things); the tools, products, settings, files and mechanisms to be introduced go. Rewrite the PBI's completion criteria the same way:

   | PBI の書き方 | 期待状態 |
   |---|---|
   | 毎晩、データを外部のストレージに複製する | どの日のデータも、翌日のうちに戻せる |
   | 失敗したら、チャットツールに通知を送る | 失敗は、30 分以内に担当者に届く |

5. **手段.** The PBI's means (its tools, designs, planned steps) go on no part of the page, folded or not. Two kinds of content hide inside them and survive:
   - A constraint. Rewrite it without the means, as an E item or a やらないこと line: 「決済は外部の決済代行サービスに任せる」 carries 「カード番号は、こちらのどこにも残らない」.
   - A means the PBI rules out (「有料の一括ツールは入れない」). It goes to やらないこと as written: it narrows the work without steering it.

6. **ずれ.** Where the PBI's account of the present differs from what you found, write it under 計画とのずれ.

7. **Questions.** Collect what neither the PBI nor the real thing settles, phrased about the state: is this in scope, what counts as reached. They go to the user at the step boundary.

## Page sections

- 要約: what the PBI is for, in two or three sentences of outcomes; 計画とのずれ in one line; how far the work has got.
- 現在の状態と期待状態: one `.pair` block per theme, 現在 on the left, 期待 on the right.
- 計画とのずれ.
- やらないこと: the PBI's out-of-scope, and the lines from step 5.
- 確認の根拠: the table, then 確かめていないこと (everything marked `PBI 記載`, and anything else left unchecked).
- 出た問いと答え.

## Done when

- Every 現在 item has a row in 確認の根拠 or the mark `PBI 記載`.
- Every theme has 期待 items, numbered from E1 with no gaps.
- You have reread every E item and every やらないこと line, and none names a tool, product, setting, file or mechanism to be introduced.
- No `{{` and no template comment remains.
