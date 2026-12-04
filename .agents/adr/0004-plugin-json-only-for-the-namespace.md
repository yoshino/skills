# 名前空間のためだけに .claude-plugin/plugin.json を置き、marketplace は持たない

skill を `/yoshino:<名前>` で呼べるように、リポジトリに `.claude-plugin/plugin.json` を置き、`~/.claude/skills/yoshino` からこのリポジトリへリンクする。Claude Code は `~/.claude/skills/` の下で `.claude-plugin/` を持つフォルダを plugin として自動で読み込み、`plugin.json` の名前を名前空間にする。組み込みのコマンドと同じ名前の skill（`ship`）を、ぶつけずに置くためにそうした。自分だけが使うリポジトリなので、marketplace（`marketplace.json`）は持たない。

## Considered Options

- **名前空間なし（それまでの、skill ごとのリンク）**: `ship` という skill を置くと、組み込みの `/ship` を `/ship-local` に押しのける。同じセッションで組み込みの見張りが動いていれば、`/ship stop` がそれも止める。
- **marketplace を持つ plugin（mattpocock/skills の形）**: `/plugin install` で入れた plugin はキャッシュにコピーされ、直したものが更新するまで反映されない。ほかの人に配る予定もない。

## Consequences

- すべての skill が `/yoshino:<名前>` になる。
- skill を足したら、`plugin.json` の `skills` にも足す。skill をバケットのフォルダに分けているので、一覧に書いておく。
- 読み込まれるのは、リンク先の作業フォルダで今チェックアウトしているブランチの skill になる。
