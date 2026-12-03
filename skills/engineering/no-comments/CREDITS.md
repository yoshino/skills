# Credits

借りた文面と、その出典。元が変わったら、ここから見比べる。

- **残してよいコメントの一覧、迷ったら消すこと、形を直す所の印、lint の抑制の見分け方、`IMPORTANT` などを確かめてから判断すること**（`SKILL.md` の Brief）: [cursor/plugins](https://github.com/cursor/plugins) の `pstack/agents/comment-sicko.md`（commit `2f87c85`、MIT License）。例外の一覧は5つのまま、`prettier-ignore` と lint の抑制だけを挙げていた項目を、ツールや実行環境が読むコメント全般に広げた。lint の抑制は消さずに残し、バグや安全を守るルールを黙らせているときだけ印を付ける形に変えた。印の名前は `MUST KILL` から reshape にした。名乗りと口調は写していない。
- **既定の範囲と、メインが差分を見て戻すこと**（`SKILL.md` の Scope と Steps）: 同じリポジトリの `pstack/skills/no-comments/SKILL.md`（commit `2f87c85`、MIT License）。既定の範囲は default branch との差分のまま、足した行と変えた行のコメントに絞った。作業ツリーの変更も含める形は、始める前にコミットしてもらう形に変えた。
- **写さなかったもの**: 同じ `no-comments` の、推論レベルを `poteto-mode` で選ぶこと、`/why` で記録をたどること、`/architect` で形を描くこと、根本原因まで直すこと、制約を型・テスト・lint に書き直すこと、却下した報告をやり直させること。トークンを抑え、コメントを消すことだけに絞るために切った。形を直す所と、守らせる仕組みのない制約は、報告に残して人に渡す。

## cursor/plugins の License

上の2つのファイルから借りた部分には、次の License が及ぶ。

```
MIT License

Copyright (c) 2026 Lauren Tan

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
