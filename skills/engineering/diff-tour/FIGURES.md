# Figures

Pick the smallest view that makes the chapter's point clear. One figure per chapter, one for the whole shape at the top. A figure is a picture, never a block of text: a Mermaid diagram that build draws to SVG, or hand-built SVG where Mermaid's layout fights the point. The menu is `/pr`'s Summary; the patterns and the mix are `/improve-codebase-architecture`'s report (see `CREDITS.md`).

Every figure is a **sketch**: drawn to explain, inside `<figure class="sketch">`, which the page labels and dashes so no reader takes it for the code. The real code reaches the page only through `<dt-diff>` and `<dt-code>`, which build fills from git.

## Choosing a view

| The chapter's point is… | View |
|---|---|
| a decision or an algorithm: the rule itself is the point | `flowchart TD` with `{…}` decision diamonds |
| runtime control flow, or parts talking to each other | `sequenceDiagram` |
| a lifecycle: states and what moves between them | `stateDiagram-v2` |
| tables, columns and their relations: a migration, a schema | `erDiagram` |
| which file or module is responsible for what, or a broad refactor | `flowchart LR`, one `subgraph` per directory or module |
| UI structure, with the state and module boundaries that matter | `flowchart TD` as a component tree |
| a change to a shape that already exists | before / after: the same view twice, side by side |
| layers a call passes through, one module that absorbed several, sizes compared | hand-built SVG |
| a block that is mostly new, where its order or ownership is the point | `<dt-code>` |

Mix the views. A page where every figure is the same flowchart reads as generic, and the reader stops looking. Keep only the calls, files, states and boundaries the point needs: about 4 to 10 nodes, no taller than about 400px. A figure that needs a paragraph to read gets redrawn, not explained.

## Mermaid

Write the diagram inside `<dt-mermaid>`, inside the sketch:

```html
<figure class="sketch"><dt-mermaid>
flowchart TD
  R[リリースの申請] --> G{閉じた Gate がある?}
  G -- はい --> S[止めて、Gate を名指す]:::add
  G -- いいえ --> D[リリースを始める]
</dt-mermaid></figure>
```

build draws each one to SVG in the page's light and dark colours, so a figure needs no script. A diagram that does not parse fails the build with Mermaid's message and the draft's line.

- Write labels in Japanese with the glossary's terms as they are. Quote a label that holds Mermaid punctuation (`P["Policy#change!"]`) and break a long one with `<br>`.
- Leave out `%%{init}%%`, themes, `style` and colours: build sets them to match the page.
- A `flowchart` or `stateDiagram-v2` has four classes ready, used as `A:::add` or `class A,B add`. In a `stateDiagram-v2` give a Japanese state an ASCII id first (`state "効いている" as live`, then `live:::add`); a class on a Japanese id does not take. The legend under the top figure names them; most nodes take none.
  - `add`: what this diff adds
  - `del`: what this diff removes
  - `ext`: outside the system (another service, a mail server, CI)
  - `key`: the one thing the figure is about
- A thick arrow `==>` is a connection this diff adds; a dotted `-.->` one that is optional or happens later.
- A `sequenceDiagram` takes no classes: end the label of what this diff adds with （新）.
- The source is read as HTML text: `&lt;`, `&gt;` and `&amp;` become the characters, and a literal `{{` is written `&#123;{`, since build reads any `{{` as a hole left unfilled.

### Before / after

For a change to a shape that already exists. Draw both sides with the same direction and the same node names, so the eye sees only what changed; mark removals `:::del` on the left and additions `:::add` on the right.

```html
<div class="fig-row wide">
  <figure class="sketch"><div class="ba">
    <div><p class="ba-label">前</p><dt-mermaid>flowchart LR
  …</dt-mermaid></div>
    <div><p class="ba-label">後</p><dt-mermaid>flowchart LR
  …</dt-mermaid></div>
  </div></figure>
  <div class="fig-text"><p>…</p></div>
</div>
```

## Hand-built SVG

For what Mermaid lays out badly: the layers a call passes through, one module that now holds what several did, two sizes compared. Inline SVG, inside the sketch, wrapped in `<div class="svg-scroll">`.

- `viewBox` about 640 wide for a figure in a `.fig-row`, about 1040 in a `.fig-row.wide`. Set `style="--minw: 560px"` so phones scroll it instead of shrinking the text.
- Participants are `<g class="nd"><rect … rx="6"/><text class="tn" text-anchor="middle">name</text><text class="tsub" text-anchor="middle">file or detail</text></g>`. Add `nd-add`, `nd-del` or `nd-ext` to the `g`, matching the legend.
- Messages are `<path class="e" d="M x,y H x" marker-end="url(#ch-slug-ah)"/>`, orthogonal, edges first and nodes after. `e-reply` dashes a reply. Label with `<text class="el">`.
- One `<marker>` per figure in its `<defs>`, id prefixed with the chapter id, path class `ah`.
- `role="img"` and an `aria-label` stating the figure's one claim.

## Real code

- `<dt-diff path="…"></dt-diff>`: the whole diff of one file, from git. Required for each one-way door; use it elsewhere only when the change itself is the point and is short.
- `<dt-code path="…" lines="N-M"></dt-code>`: lines of a file at HEAD, from git. The view for "most of this block is new". Leave out `lines` for the whole file.
- `<dt-ref path="…" lines="N-M"></dt-ref>`: a link to lines at HEAD, inline in a sentence. Use it to point at a file another chapter owns.
