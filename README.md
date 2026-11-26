# skills

自分用の [Claude Code](https://claude.com/claude-code) の skill。[mattpocock/skills](https://github.com/mattpocock/skills) の流れ（`to-spec → to-tickets → implement-spec → code-review → retro`）と一緒に使い、そこにない段を足す。

## 入れ方

```sh
git clone https://github.com/yoshino/skills.git
skills/scripts/link-skills.sh
```

各 skill が `~/.claude/skills` へのシンボリックリンクになるので、`git pull` すれば入っている skill も新しくなる。skill を足したり消したりしたら、もう一度走らせる。

## Reference

skill は、誰が呼べるかで2つに分かれる。**User-invoked** は自分で名前を打ったときだけ動き、**Model-invoked** は自分で打つほか、作業が合えば agent が自分で使う。

### Engineering

コードの仕事で使う skill。

**User-invoked**

- **[diff-tour](./skills/engineering/diff-tour/SKILL.md)**: 1つの PR か branch の差分を、spec の振る舞いごとの章に分けた1枚の HTML ページ（差分ツアー）にする。マージを決める前に、戻せない変更を実物の diff で読み、触れるものは動かして確かめる。詳しくは [docs](./docs/engineering/diff-tour.md)。
