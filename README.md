# skills

自分用の [Claude Code](https://claude.com/claude-code) の skill。[mattpocock/skills](https://github.com/mattpocock/skills) の流れ（`to-spec → to-tickets → implement-spec → code-review → retro`）と一緒に使い、そこにない段を足す。

## 入れ方

```sh
git clone https://github.com/yoshino/skills.git
skills/scripts/link-skills.sh
```

リポジトリが `~/.claude/skills/yoshino` へのシンボリックリンクになり、Claude Code が `yoshino` という plugin として読み込む。skill は `/yoshino:diff-tour` のように `yoshino:` を付けて呼ぶ。marketplace も `/plugin install` も使わない。リンクはこのリポジトリを指すので、`git pull` すれば入っている skill も新しくなる。走らせるのは最初の1回だけでよい。

## Reference

skill は、誰が呼べるかで2つに分かれる。**User-invoked** は自分で名前を打ったときだけ動き、**Model-invoked** は自分で打つほか、作業が合えば agent が自分で使う。

### Engineering

コードの仕事で使う skill。

**User-invoked**

- **[diff-tour](./skills/engineering/diff-tour/SKILL.md)**: 1つの PR か branch の差分を、spec の振る舞いごとの章に分けた1枚の HTML ページ（差分ツアー）にする。マージを決める前に、戻せない変更を実物の diff で読み、触れるものは動かして確かめる。詳しくは [docs](./docs/engineering/diff-tour.md)。
- **[no-comments](./skills/engineering/no-comments/SKILL.md)**: ブランチの差分で足したコメントを、サブエージェント1つに消させる。残すのは決めた5種類の例外だけで、コメントの代わりにコードの形を直すべき所は、直さずに報告に残す。詳しくは [docs](./docs/engineering/no-comments.md)。
- **[objectfinder](./skills/engineering/objectfinder/SKILL.md)**: 1つの PBI を、現在の状態と期待状態から、タスク、OOUI のオブジェクト、オブジェクトの流れまで進め、4枚の HTML ページに残す。タスクは、PBI の手段を知らない3つのサブエージェントが別々の角度から出した案を比べて決める。詳しくは [docs](./docs/engineering/objectfinder.md)。
- **[ship](./skills/engineering/ship/SKILL.md)**: ブランチを push して PR を開き、マージかクローズか7日経つまで見張る。平日の業務時間だけ起きて、CI の失敗、コンフリクト、書き込み権限のある人のレビューコメントに応え、マージと PR を閉じる判断は人に返す。詳しくは [docs](./docs/engineering/ship.md)。
