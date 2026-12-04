# Writing docs pages

Every skill has a human-facing **docs page** at `docs/<bucket>/<skill-name>.md`, written in Japanese. The page is not the skill and not a copy of `SKILL.md`. A user-invoked skill never fires on its own, so the reader is the one who has to remember that it exists and when to reach for it. The page relieves that: it orients one reader around one skill and shows where it sits among the others.

Create or re-sync the page whenever a skill is added, renamed, or changes behaviour. A rename moves the page too.

The pages are read on GitHub. Links into this repository are relative; a link to a skill in mattpocock/skills points at `https://aihero.dev/skills-<name>`. There is no H1, because GitHub shows the file name. A page writes no install commands: they live in the top-level `README.md`.

## Page structure

Keep this order. 何をするか, いつ使うか and どこに位置するか are on every page; the others appear only when the skill has something to put in them.

**`## 何をするか`.** One or two paragraphs. Lead with the skill's job in one sentence, then its **defining constraint**: the one fact that makes it behave differently from the obvious default. Write it as a plain sentence, never as a labelled aside such as 「ポイントは」.

**`## いつ使うか`.** Two beats. The invocation mode: 「自分で `/yoshino:<name>` と打つ。agent が勝手に呼ぶことはない。」 for a user-invoked skill, 「`/yoshino:<name>` と打つか、作業が合えば agent が自分で使う。」 for a model-invoked one. Then the trigger boundary: when to reach for it and, where a sibling is easy to confuse with it, which to use instead.

**`## 前提`.** Only when the skill needs something in place: tools, an earlier setup, a place it writes to. Omit the heading otherwise.

**The middle.** One to three short sections, in the skill's own words, that make it click: the artifact it produces, the split it makes, the mistake it prevents. Head them however fits. Surface the skill's **leading word**, the word the reader will later think with when reaching for it.

**`## よくある質問`.** The questions readers really ask, each in bold with the answer beneath it, no sub-headings. Hunt before writing: this repository's issues (`gh issue list --repo yoshino/skills --search "<skill-name>" --state all`), the skill's commit log, and what the user ran into in sessions that used it. A question any reader would plainly ask may fill a thin hunt, but the count stays honest to the evidence: a skill with one real question gets one. Sharpest first, and say the unflattering thing where it is true. Omit the heading when nothing is worth answering.

**`## うまくいっている目安`.** A few bullets naming what the reader sees when the skill does its job, each checkable without opening `SKILL.md`. Omit the heading when the signals stay vague.

**`## どこに位置するか`.** Always. Name the role (a step in a chain such as `to-spec → to-tickets → implement-spec → code-review → retro → diff-tour`, or a standalone the reader reaches for anytime) and the one or two neighbours that matter, each with a because-clause.

## Conventions

- Explain the why, not the process. Never reproduce the steps of `SKILL.md`.
- Never name or quote the author. State the substance as a claim about the skill. What a user ran into stays fine, kept anonymous.
- Use the skill's leading words and `GLOSSARY.md`'s terms as they are.
- Where the [AI Coding Dictionary](https://www.aihero.dev/ai-coding-dictionary) has a term, use it and link its first use on the page to `https://www.aihero.dev/ai-coding-dictionary/<slug>` (the term lowercased, non-alphanumerics as hyphens). Link only where the word carries the dictionary's sense, and never inside a heading, a code span, or another link.
- Branches go in a table or a list, never in a paragraph.
- Keep the page low-load: no spare headings, no restated links.

## Done when

- The page is at `docs/<bucket>/<skill-name>.md`, and no stale page survives a rename.
- 何をするか states the defining constraint as plain prose.
- いつ使うか states the invocation mode and the trigger boundary.
- 前提 is there exactly when the skill needs something in place.
- The middle surfaces the leading word.
- よくある質問 is sized to what the hunt found.
- Every うまくいっている目安 bullet is checkable without opening `SKILL.md`.
- どこに位置するか names the role and the neighbours.
- The page names no author, writes no install command, and every link resolves.
