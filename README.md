# cloudebooks-public

iPhone アプリ「それ持ってる！」の公開用のページです。GitHub Pages で公開しています。

- サポート：https://hokupi.github.io/cloudebooks-public/support.html
- プライバシーポリシー：https://hokupi.github.io/cloudebooks-public/privacy.html

## 新刊の一覧（TRC）

[TRC 新刊図書オープンデータ](https://www.trc.co.jp/trc_opendata/)を週 1 回取ってため、漫画だけの一覧を JSON で出しています。TRC は 4 週間分しか置かないので、ここにためています。アプリはこの JSON を読むだけです。

- 一覧：https://hokupi.github.io/cloudebooks-public/data/trc/index.json
- 週ごとの漫画：`data/trc/weeks/YYYYMMDD.json`
- 取ってきた TSV（そのまま）：`data/trc/raw/YYYYMMDD.txt`
- 取る仕組み：`.github/workflows/trc.yml`（土曜日と月曜日の 12:00、日本時間）が `scripts/trc_update.py` を動かす

TRC の書誌は「営利・非営利を問わず、利用手続きなしで自由に利用できる」とされています。
