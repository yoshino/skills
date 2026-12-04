# Engineering

コードの仕事で使う skill。

## User-invoked

自分で名前を打ったときだけ動く（`disable-model-invocation: true`）。

- **[diff-tour](./diff-tour/SKILL.md)**: 1つの PR か branch の差分を、spec の振る舞いごとの章に分けた1枚の HTML ページ（差分ツアー）にする。マージを決める前に、戻せない変更を実物の diff で読み、触れるものは動かして確かめる。
- **[no-comments](./no-comments/SKILL.md)**: ブランチの差分で足したコメントを、サブエージェント1つに消させる。残すのは決めた5種類の例外だけで、コメントの代わりにコードの形を直すべき所は、直さずに報告に残す。
- **[objectfinder](./objectfinder/SKILL.md)**: 1つの PBI を、現在の状態と期待状態から、タスク、OOUI のオブジェクト、オブジェクトの流れまで進め、4枚の HTML ページに残す。タスクは、PBI の手段を知らない3つのサブエージェントが別々の角度から出した案を比べて決める。
- **[ship](./ship/SKILL.md)**: ブランチを push して PR を開き、マージかクローズか7日経つまで見張る。平日の業務時間だけ起きて、CI の失敗、コンフリクト、書き込み権限のある人のレビューコメントに応え、マージと PR を閉じる判断は人に返す。
