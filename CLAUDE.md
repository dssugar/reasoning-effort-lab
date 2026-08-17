# reasoning-effort-lab

llama.cpp の `reasoning_effort` を 4 水準で振って、**思考の長さで何が変わるか**を
測る小さなリポ。対象は :8005 の Qwen3.8-27B (Q4_K_M、`llama-server --jinja`)。
2026-08-17 に oshaberi #148(ask_brain の思考量)の副産物として開始。

**仕様は `probe/*.py` の docstring が SSoT**。ここに置くのは①読む前に踏むもの
②否決・失効した案③実行コマンド。⚠️ **数値をここに写さない**(結果は `results/`、
読み解きは `articles/`)。

## ⚠️ 踏むと痛いもの

- **`high` と `minimal` は 500**(テンプレの raise_exception)。送ってよいのは
  `xhigh` / `medium` / `low` の 3 段 + llama.cpp が手前で処理する `none` だけ。
  水準を増やすときは先に `probe/inspect_template.py` を見る
- **採点の部分文字列一致は 3 回誤爆した**(いずれも `judge` / `head` の docstring に
  経緯あり)。**良い方向にも誤爆する**のが厄介 = 数字が上がったときこそ疑う。
  新しい課題を足したら `probe/judge_check.py` に手作りの正答・誤答例を足して
  先に検算すること(サーバ不要で回る)
- **課題が天井だと何も測れない**。⚠️ 失効済みの帯を再提案しない:
  検算できる計算(react/ceiling)= 全水準 14〜15/15、立式の罠 = 全水準 5/5、
  型破り問題 + 道具 = 思考あり 3 水準がすべて 15/15、**条件付き確率の変種 + 道具
  (hard の t0/t1)= 全水準 10/10**。生きて差が出るのは hard の t2(4 本柱ハノイ)
  型 = 「暗記した式を書き損じ、サンドボックスがそれを"検算"してしまう」帯だけ。次を作る
  ならこの型(うろ覚えの定理・アルゴリズムを実装させ、正否が思考量に依存する課題)
- 温度 0.6 なので **1 走行では何も言えない**。N を積んで Fisher で見る
  (`effort_probe.fisher`)。GPU は :8003 と同居 = 時間を測る間は他を回さない

## 実行

    URL=http://127.0.0.1:8005 python3 probe/inspect_template.py       # 水準が注入する一節
    N=5 python3 probe/effort_probe.py cost                            # 思考量・時間・length 死
    N=5 DUMP=results/quality.jsonl python3 probe/effort_probe.py quality
    N=5 DUMP=results/react-quality.jsonl python3 probe/react_probe.py quality
    N=5 python3 probe/react_probe.py ceiling                          # 天井の実演(対照区)
    python3 probe/judge_check.py                                      # 採点の検算(サーバ不要)
    N=5 DUMP=results/react-hard.jsonl python3 probe/react_probe.py hard

⚠️ **`DUMP=` を付ける**(全文 JSONL)。標準出力は 50 字で切り詰めているので、
それだけ残しても採点の誤爆に気づけない。
⚠️ サンドボックスは docker の公開イメージ 1 行(ビルド不要)。`--local` はホストで直接
実行 = モデルの書いたコードを自分の機械で走らせるので既定にしない。

## 現在地(2026-08-17)

計器と 3 系(単発 / ReAct + サンドボックス / hard 帯)の測定は完了(hard は N=10、
確定値は `results/react-hard.txt` 末尾の再採点ブロック)。記事はタイトルを
「Qwen3.8-27B の reasoning_effort を変えると何が変わるか」にし、hard を本編
§5 に統合、**採点方法の節は削って README に寄せた**(記事は「何が変わるか」に
絞る方針)。**Zenn 公開済み**: `~/zenn/articles/reasoning-effort-measured.md` に
写しを置いて push した(原稿の正本はこちらの `articles/`。直すときはこちらを
直してから zenn 側へコピーし直す)。残件なし。
hard 走行中にサーバが一過性の 500 を 2 回返したため、react_probe は失敗走行を
1 回だけリトライし、post() はエラー本文を例外に載せるようにしてある。
