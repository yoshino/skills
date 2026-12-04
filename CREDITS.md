# Credits

skill の外にあるファイルの出典。skill ごとの出典は、各 skill の `CREDITS.md` にある。

- **リポジトリの構成**（`CLAUDE.md`、`.agents/`、bucket の `README.md`、`scripts/link-skills.sh`）: [mattpocock/skills](https://github.com/mattpocock/skills)（commit `6f7f783`、MIT License）の `AGENTS.md`、`.agents/`、`scripts/link-skills.sh`。skill を bucket のフォルダに分けること、README で User-invoked と Model-invoked に分けて並べること、skill ごとに docs ページを置くこと、ADR を `.agents/adr/` に置くこと、参照ファイルを `SKILL.md` の隣に置くこと、em-dash を使わないこと、シンボリックリンクで入れることを写した。Codex 向けの `agents/openai.yaml`、changeset と CHANGELOG、issue の受付（`SCOPE.md`、`CONTRIBUTING.md`、`.out-of-scope/`）は、自分用のリポジトリには要らないので写していない。
- **docs ページの書き方**（`.agents/writing-docs.md`）: 同じリポジトリの `.agents/writing-docs.md`。節の順序と、各節が満たすもの、慣習、終わりの条件を写し、見出しを日本語にした。ページは aihero.dev に載せず GitHub で読むので、リンクを相対にし、質問の探し先をこのリポジトリのものにした。
- **名前空間**（`.claude-plugin/plugin.json`）: 同じリポジトリ（commit `49dd158`）の `.claude-plugin/plugin.json`。skill を1つずつ並べる形を写した。Claude Code の plugin のうち、写したのは名前空間を付けるためのこのファイルだけで、`marketplace.json` は写していない（[ADR 0004](./.agents/adr/0004-plugin-json-only-for-the-namespace.md)）。
- **engineering skill の設定**（`CLAUDE.md` の `## Agent skills`、`.agents/issue-tracker.md`、`.agents/triage-labels.md`、`.agents/domain.md`）: 同じリポジトリ（commit `49dd158`）の `skills/engineering/setup-matt-pocock-skills` が出す設定と、そのひな形 `issue-tracker-github.md`、`triage-labels.md`、`domain.md`。`docs/agents/` が bucket のフォルダに見えないよう `.agents/` に置いた。issue が公開されることを `issue-tracker.md` に足し、`domain.md` は glossary を1つだけ持つ構成に絞って、ADR の場所を `.agents/adr/` にした。

## mattpocock/skills の License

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
