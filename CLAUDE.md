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
  新しい課題を足したら、手で作った正答・誤答の例で `judge` を先に検算すること
- **課題が天井だと何も測れない**。⚠️ 失効済みの帯を再提案しない:
  検算できる計算(react/ceiling)= 全水準 14〜15/15、立式の罠 = 全水準 5/5、
  型破り問題 + 道具 = 思考あり 3 水準がすべて 15/15。**次に作るなら「道具で
  確かめても間違える」帯**(前提ごと誤ったシミュレーション・矛盾する出典の統合・
  手数が足りない探索)
- 温度 0.6 なので **1 走行では何も言えない**。N を積んで Fisher で見る
  (`effort_probe.fisher`)。GPU は :8003 と同居 = 時間を測る間は他を回さない

## 実行

    URL=http://127.0.0.1:8005 python3 probe/inspect_template.py       # 水準が注入する一節
    N=5 python3 probe/effort_probe.py cost                            # 思考量・時間・length 死
    N=5 DUMP=results/quality.jsonl python3 probe/effort_probe.py quality
    N=5 DUMP=results/react-quality.jsonl python3 probe/react_probe.py quality
    N=5 python3 probe/react_probe.py ceiling                          # 天井の実演(対照区)

⚠️ **`DUMP=` を付ける**(全文 JSONL)。標準出力は 50 字で切り詰めているので、
それだけ残しても採点の誤爆に気づけない。
⚠️ 砂場は docker の公開イメージ 1 行(ビルド不要)。`--local` はホストで直接
実行 = モデルの書いたコードを自分の機械で走らせるので既定にしない。

## 現在地(2026-08-17)

計器と 2 系(単発 / ReAct + 砂場)の測定は完了、記事は `articles/` に
published: true で置いてある(⚠️ Zenn 連携はまだ = 公開されていない)。
残件は **(b) 側の天井を外す課題設計**。
