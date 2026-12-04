## 何をするか

`diff-tour` は、1つの PR か branch の差分を、マージを決めるために読む1枚の HTML ページ、**差分ツアー**にする。読み手は、[spec](https://www.aihero.dev/ai-coding-dictionary/spec) を書いたがコードは書いていない人である。[agent](https://www.aihero.dev/ai-coding-dictionary/agent) が書いたコードを、spec の言葉で辿り直せるようにする。

差分ツアーは、今あるコードを説明するだけで、評価しない。問題を探して直すのは [code-review](https://aihero.dev/skills-code-review) と [retro](https://aihero.dev/skills-retro) の仕事で、差分ツアーはそれが済んだ後の、マージされるコードそのものを読む。だから直した経緯も、品質の判定も、助言も載らない。

## いつ使うか

自分で `/yoshino:diff-tour` と打つ。agent が勝手に呼ぶことはない。implement-spec と code-review が済み、マージを決める直前に使う。

| 状況 | 打つもの |
| --- | --- |
| PR が開いている | `/yoshino:diff-tour 49` か `/yoshino:diff-tour <PR の URL>` |
| PR を開く前の branch | `/yoshino:diff-tour <branch 名>` |
| 今いる branch | `/yoshino:diff-tour`（PR があればそれを使う） |

同僚に変更を説明する PR の本文なら、これではなく [pr](https://aihero.dev/skills-pr) を使う。差分ツアーは、spec を書いた本人が読む前提で書かれる。

## 前提

- macOS、Python 3、git、Google Chrome（別の場所にあるときは `CHROME` にそのパス）。PR を対象にするなら `gh` も。
- PR の head が手元にあること。skill は fetch しない。
- spec と[チケット](https://www.aihero.dev/ai-coding-dictionary/ticket)が GitHub Issues にあり、PR の `closes` から辿れること。辿れなければ spec の場所を聞かれる。「ない」と答えれば、章は差分からまとめられる。
- ページは `~/diff-tours/<repo>/<branch>-<sha>.html` に書かれる。図を描く Mermaid は、初回に `~/.cache/diff-tour` へ取ってくる。対象のリポジトリには書き込まない。

## 章は spec の振る舞いで切る

ページは**章**に分かれる。章はチケットやコミットではなく、spec の振る舞いのまとまりで、spec の順に並ぶ。チケットごとの diff には、レビューで書き直されて、もう存在しないコードが写るからである（[ADR 0001](../../.agents/adr/0001-chapters-follow-spec-behaviours-not-ticket-merges.md)）。

章への割り振りは agent の判断なので、間違えうる。そこで仕事を分けてある。agent は章を決め、図と文を書く。script は、数えられるもの、取り出せるもの、確かめられるものを全部持つ。行数、SHA、リンク、実物の diff を git から出し、変更されたどのファイルも1つの章か「説明しないファイル」にだけ入っていること、参照先が HEAD に実在することを確かめる。1つでも外れれば、ページはできない。

## one-way door から読む

全部の行を同じ重さで読む必要はない。[human review](https://www.aihero.dev/ai-coding-dictionary/human-review) を向けるべきなのは、戻せない変更、**one-way door** である（migration、外へ出ていくもの、消すもの）。差分ツアーは冒頭の「ゆっくり読むもの」にそれを並べ、各行から章の中の実物の diff へ飛ばす。two-way door の章は、一文と図で流し読みできる。

触れるもの（画面、コマンド、API）が変わったときは、冒頭の近くに「動かして確かめる」が入る。手元で起動する手順と、見えるはずのもの、HEAD を起動して撮ったスクリーンショットが並ぶ。動くかどうかは、読むより動かして確かめるほうが早い。

## よくある質問

**スクリーンショットを撮るとき、手元の開発環境に触らない？**

触らない。agent は HEAD を一時ディレクトリに取り出し、専用のデータベースと専用のポートで起動する。手元の checkout と開発用のデータベースはそのままである。起動の前に、走らせるコマンドと、それが書くもの（ディレクトリ、データベース、コンテナ、ポート）を見せて承認を求め、撮り終えたら片付ける。断れば、手順だけでスクリーンショットのないページになる。

**ページが長く、対応表やファイルの一覧が読む邪魔になる**

それらは折りたたんである。章の「振る舞いとテスト」と「実物」、末尾の「説明しないファイル」は、最初は閉じている。one-way door の diff を含む「実物」は、閉じていてもそう示し、「ゆっくり読むもの」から飛べば開く。

**図は文字で描いた絵になる？**

ならない。図は Mermaid で書かれ、build がページのライトとダークの色で SVG に描いて埋め込む。書けていない図があれば、build はその行を示して止まる。ページを渡す前に agent が、折りたたみを全部開いた状態で撮って見ているので、崩れた図はそこで直される。

**one-way door が「ゆっくり読むもの」に載っていなかった**

候補を挙げるのは script の規則で、agent はその候補を判定する。規則に当たらない one-way door は、agent が自分で気づかない限り載らない。見落としに気づいたら、`scripts/diff_tour.py` の `RULES` に規則を足す。

## うまくいっている目安

- 読み終えて、各章で何が増えたか（どの module と interface か）を言える。
- 「ゆっくり読むもの」の one-way door を全部、実物の diff で読んでから、マージを決められた。
- 「動かして確かめる」の手順どおりに手元で動かすと、スクリーンショットと同じものが見える。
- 章を2つ選んで GitHub の diff と突き合わせても、ページの誤りがなく、重要な書き落としもない。
- テストの対応表の空欄が、本当にテストのない振る舞いを指している。

## どこに位置するか

マージの前の最後の段である: `to-spec → to-tickets → implement-spec → code-review → retro → diff-tour → マージ`。

- [code-review](https://aihero.dev/skills-code-review) が先に走る。問題を探すのはあちらで、差分ツアーは直った後のコードを説明する。
- [pr](https://aihero.dev/skills-pr) は、同じ差分を同僚向けの本文にする。差分ツアーは、spec を書いた本人が章ごとに読む。

流れ全体は [ask-matt](https://aihero.dev/skills-ask-matt) が案内する。
