# wayback stella

Stella / Satellite 難易度表の過去版（Wayback Machine 保存版）を beatoraja・LR2(BeMusicSeeker) に登録するためのサイト。

## 公開手順（初回のみ）
1. GitHub で新規リポジトリ（Public）を作り、このフォルダの中身を push
2. Settings → Pages → Source: "Deploy from a branch"、Branch: `main` / `/docs`
3. Actions → build → "Run workflow"（初回は数分〜十数分。以後は毎日自動更新）
4. `https://<ユーザー名>.github.io/<リポジトリ名>/` を開く

## 更新履歴から作る表（docs/h/）
- `data/stella_history.json`：stellabms.xyz の更新履歴（/history）を全件取得したもの。サイトがCloudflareで自動アクセスを止めているため、ブラウザで手動取得して置き換える。
- `data/stella_extra.json`：履歴に md5 がない譜面の md5（各スレッドから取得）と、取得時点の現行表。
- `python gen_history.py` で `docs/h/<st|sl>/<YYYYMMDD>/` に更新日ごとの表と差分が作られる。
