# Credits

借りた文面と、その出典。元が変わったら、ここから見比べる。

- **図の使い分け**（`references/figures.md` の表と、各図の説明）: [mattpocock/skills](https://github.com/mattpocock/skills) の `/pr` の Summary 節（commit `abeeaf9`、MIT License）。擬似コード、call tree、component tree、浅い file tree、Mermaid の図、形を合わせた diff、ブロックまるごと、の7つと、「要点を見せる最小の図を選ぶ」「図をそれが支える短い文の隣に置く」を写した。擬似コードと浅い file tree は、文字の図をやめてそれぞれ Mermaid の flowchart に、ブロックまるごとは `<dt-code>`（build が git から取り出す）に置き換えた。`/pr` の CREDITS によれば、この部分の元は [Dex Horthy](https://github.com/dexhorthy) の [`show-me`](https://github.com/humanlayer/humanlayer)（Humanlayer）である。
- **図の型と混ぜ方**（`references/figures.md` の前と後の対比、手で描く SVG、classDef の色分けと凡例）: 同じ mattpocock/skills の `/improve-codebase-architecture` の `HTML-REPORT.md`（plugin 版 1.3.1、MIT License）。「グラフの形をしたものは Mermaid で描き、Mermaid の配置が合わないものは手で描く」「前と後を横に並べる」「色は控えめに、classDef で意味を付け、凡例を置く」「図を全部同じ見た目にしない」を写した。あちらは Mermaid を CDN から読むが、ここではページを1ファイルに保つため、build が描いた SVG だけを埋め込む。
- **Mermaid**（`scripts/diff_tour.py` の figures）: [mermaid-js/mermaid](https://github.com/mermaid-js/mermaid) 12.3.0（MIT License）。リポジトリには入れず、build が jsDelivr から一度だけ取り、SHA-256 を確かめてから `~/.cache/diff-tour` に置く。
- **door と blast radius の言葉**（`SKILL.md` の手順 4、ページの door 表示）: 同じ `/pr` の Merge Danger 節。two-way は戻すのが安い変更、one-way は破壊的な操作か戻しにくい決定。
- **動かして確かめる**（`references/trying.md`、テンプレートの「動かして確かめる」節）: Matt Pocock がレビューの後に「動くかどうかは動かして確かめる」（QA）と言い、[動画](https://www.youtube.com/watch?v=jVBlkOF8sHk&t=3115s)で実際にアプリを動かして確かめていること。スクリーンショットを最も強い証拠、実行の結果をその次とする順位は、同じ `/pr` の Evidence 節から写した。
- **look の撮り方**（`scripts/diff_tour.py` の look）: 同じ作者の video-summary skill（未公開）の `scripts/check.sh`。headless Chrome で全高を1枚撮り、`sips` で切る方法と、その2つの罠の注記を写した。

## mattpocock/skills の License

上の `/pr` と `/improve-codebase-architecture` から借りた部分には、次の License が及ぶ。

```
MIT License

Copyright (c) 2026 Matt Pocock

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
