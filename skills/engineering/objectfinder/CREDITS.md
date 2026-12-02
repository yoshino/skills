# Credits

借りた文面と、その出典。元が変わったら、ここから見比べる。

- **オブジェクト抽出の手順**（`OBJECTS.md`）: 自作の OOUI の練習用の skill `/ooui`（公開していない。commit `58d82ce`）の `step1-objects.md`。名詞をオブジェクトとプロパティに、動詞をアクションに分けること、似た動詞を1つにまとめること、リレーションと多重度、タスクに出てこないアクションを足すこと（作成・閲覧・編集・削除と、リレーションの両端）、誰がするか決まらないアクションは足さずに問いに回すこと、完了条件の並びを写して英語にした。出発点を「タスク」から「やりたいこと」に変え、仕事の名前、載せる場所、外から来て読むだけのもの、1回きりの出来事、別々に動く状態の見分け方を足した。足した見分け方は、この流れを一度試したときに分かったことを、例を外して一般化したもの。図は、手で描く SVG から Mermaid の `classDiagram` にした。同じ作者の文面なので、ライセンスの表示は要らない。
- **ステップの切れ目で止まること、スクリーンショットで図を確かめること**（`SKILL.md` の Step boundary と Pages）: 同じ `/ooui` の `SKILL.md`。ステップを終えたら、開くファイル、決めたこと、決まっていないことを伝えて止まり、承認されたら次に進むこと。headless Chrome で撮って見ること。
- **案を並べて比べる**（`TASKS.md` のステップ2）: [mattpocock/skills](https://github.com/mattpocock/skills) の `skills/engineering/codebase-design/DESIGN-IT-TWICE.md`（commit `7739eae`、MIT License）。前の会話を持たないサブエージェントを並べて走らせ、それぞれに違う制約を与えて大きく違う案を出させること、案を1つずつ見せてから比べること、どれか1つか組み合わせを強く勧めることを写した。interface の設計をタスクの一覧に置き換え、制約を3つの角度に、比べる軸を5つの物差しにした。サブエージェントに渡すものは、状態のページと、読むだけのリポジトリに絞った。
- **Mermaid**（`template.html`）: [mermaid-js/mermaid](https://github.com/mermaid-js/mermaid) 12.3.0（MIT License）。リポジトリには入れず、ページを開いたときに jsDelivr から読み込む。

## mattpocock/skills の License

上の `DESIGN-IT-TWICE.md` から借りた部分には、次の License が及ぶ。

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
