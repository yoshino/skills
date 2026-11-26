# skills

自分用の [Claude Code](https://claude.com/claude-code) の skill。

| skill | 何をするか |
| --- | --- |
| [`/diff-tour`](skills/engineering/diff-tour/SKILL.md) | 1つの PR か branch の差分を、spec の振る舞いごとの章に分けた **差分ツアー**（1枚の HTML ページ）にする。戻せない変更を先に見せ、触れるものがあれば動かし方とスクリーンショットを載せる。詳しくは [docs/engineering/diff-tour.md](docs/engineering/diff-tour.md) |

## 使い方

skill のディレクトリを `~/.claude/skills/` にリンクする。

```sh
ln -s "$PWD/skills/engineering/diff-tour" ~/.claude/skills/diff-tour
```

diff-tour が使うもの: macOS（`sips`）、Python 3（標準ライブラリだけ）、git、`gh`（PR を対象にするとき）、Google Chrome（別の場所にあるときは `CHROME` にそのパス）。Mermaid は build が初回に jsDelivr から取り、`~/.cache/diff-tour` に置く。

## テスト

```sh
python3 -I -m unittest discover -s skills/engineering/diff-tour/tests
```

## 用語

skill が使う言葉は [CONTEXT.md](CONTEXT.md)、決めたことは [docs/adr/](docs/adr/) にある。
