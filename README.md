# reasoning-effort-lab

llama.cpp の `reasoning_effort` を 4 水準(`none` / `low` / `medium` / `xhigh`)で
振って、**思考の長さで何がどれだけ変わるか**を測る小さなプローブ。対象は
Qwen3.8-27B (Q4_K_M) を `llama-server --jinja` で立てた OpenAI 互換の口。

    URL=http://127.0.0.1:8005 python3 probe/inspect_template.py   # 水準が何を注入するか
    N=5 python3 probe/effort_probe.py cost                        # 思考量・時間・length 死
    N=5 python3 probe/effort_probe.py quality                     # 正答(型破り問題)

`results/` は手元の実行結果そのまま。記事は `articles/`。

## 測って分かったこと(要点)

- 水準は**トークン上限ではなく system への一節**。省略すると既定の `xhigh` に落ちる。
  テンプレが受けるのは `xhigh / medium / low` の 3 段だけで、**`high` と `minimal` は
  500**(`none` はテンプレの手前で llama.cpp が thinking off に変換する)。
- **`low` は `medium` より長く考える**。「簡潔に」の一節を刺す分、何も刺さない
  `medium`(= 素の思考量)より思考トークンが増える。名前の直感と逆。
- **正答は水準名ではなく思考トークン量に単調**。ただし有意に言えるのは
  「切ると落ちる」まで(`medium` と `xhigh` の差はこの N では出ない)。
- **課題が悪いと何も見えない**。検算できる問題は全水準が天井に張り付く。差が出たのは
  「有名問題の条件を変えた版」だけだった。

## 計器の作法(踏んだ穴)

- 時間とトークンは推定せず serve の `timings` を使う。思考と本文の切り分けは
  `reasoning_content` を `/tokenize` に投げた**実トークン数**(文字数で代用しない)。
- **採点の部分文字列一致は両方向に誤爆する**。「妥当ではありません」を
  「妥当ではない」で拾えず正解を誤答に数え、結論が「50 円」でも解説中の「5円」を
  拾って誤答を正解に数えた。対策は数字の境界つき正規表現を**結論(先頭 2 文)に
  だけ**当てること。
- 温度 0.6 では 1 走行で何も言えない。水準内の分散を先に出し、差は Fisher で見る。
