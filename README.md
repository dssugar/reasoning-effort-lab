# reasoning-effort-lab

llama.cpp の `reasoning_effort` を 4 水準(`none` / `low` / `medium` / `xhigh`)で
振って、**思考の長さで何がどれだけ変わるか**を測る小さなプローブ。対象は
Qwen3.8-27B (Q4_K_M) を `llama-server --jinja` で立てた OpenAI 互換の口。

    URL=http://127.0.0.1:8005 python3 probe/inspect_template.py   # 水準が何を注入するか
    N=5 python3 probe/effort_probe.py cost                        # 思考量・時間・length 死
    N=5 python3 probe/effort_probe.py quality                     # 正答(型破り問題)
    N=5 python3 probe/react_probe.py ceiling                      # 道具つき: 天井の実演
    N=5 python3 probe/react_probe.py quality                      # 道具つき: 型破り問題
    N=5 python3 probe/react_probe.py hard                         # 道具でも救えない帯
    python3 probe/judge_check.py                                  # 採点の検算(サーバ不要)

`results/` は手元の実行結果そのまま。記事は `articles/`。

## 道具(ReAct)側の再現条件

`react_probe.py` はモデルに python ツールを持たせる。砂場は **docker の公開
イメージ 1 行**で、ビルドも custom image も要らない:

    docker run --rm --network none -i python:3.12-alpine python -

⚠️ `--local` を付けるとホストの python で直接実行する。**モデルが書いたコードを
自分の機械で走らせる**ことになるので既定にしていない。docker があれば
`git clone` だけで両方の設定を再現できる。

## 測って分かったこと(要点)

- 水準は**トークン上限ではなく system への一節**。省略すると既定の `xhigh` に落ちる。
  テンプレが受けるのは `xhigh / medium / low` の 3 段だけで、**`high` と `minimal` は
  500**(`none` はテンプレの手前で llama.cpp が thinking off に変換する)。
- **`low` は `medium` より長く考える**。「簡潔に」の一節を刺す分、何も刺さない
  `medium`(= 素の思考量)より思考トークンが増える。名前の直感と逆。
- 効くのは **切るか切らないか**だけ。道具なしで `none` 4/15 vs `xhigh` 12/15
  (p=.009)、道具ありで `none` 10/15 vs 他 3 水準すべて 15/15(p=.042)。
  一方**思考ありどうしの差は全対 p=1.000〜.682 で出ない**。
- **絞った思考は消えず別の場所に出る**。隠れ思考を切ると、途中の本文とツール引数が
  536 tok(思考ありは 235〜342 tok)へ倍増した。ReAct の scratchpad は思考の置き場所。
- **課題が悪いと何も見えない**。検算できる問題は全水準が天井に張り付く。単発で
  差が出たのは「有名問題の条件を変えた版」、道具ありで差が出たのは「道具でも
  救えない帯」(`hard`)だけだった。
- **道具でも救えない帯では、注入なしの `medium` が `none` 側に落ちた**(4 本柱
  ハノイ 12 枚: `none`/`medium` 4/10 vs `low` 8/10・`xhigh` 9/10)。`medium` は
  思考中央値 173 tok で暗記の Frame–Stewart を書き損じ、砂場がその再帰を実行して
  誤答を"検算"してしまう。500 tok 以上考えた走行は 17/20 正解、未満は 4/10
  (p=.030)。**効くのは水準の名前ではなく、実際に費やされた思考トークン**。
- 一方、条件付き確率の変種(怠け者モンティ・偏った三囚人)は道具ありだと
  **全水準 10/10 で既に天井**。27B に「変種で引っかける」は通じない。

## 計器の作法(踏んだ穴)

- 時間とトークンは推定せず serve の `timings` を使う。思考と本文の切り分けは
  `reasoning_content` を `/tokenize` に投げた**実トークン数**(文字数で代用しない)。
- **採点の部分文字列一致は両方向に誤爆する**(4 回踏んだ)。「妥当ではありません」を
  「妥当ではない」で拾えず正解を誤答に数え、結論「50 円」でも解説中の「5円」を拾って
  誤答を正解に数え、markdown 見出しの次の行の数字まで拾い、正規表現に書いた
  **全角括弧が ASCII に化けて**「答え: 1（確実）」を取りこぼした。対策は数字の
  境界つき正規表現・結論の 1 区切りだけに当てる・**全文を JSONL に残す**
  (`DUMP=path`)・課題を足したら `judge_check.py` の手作り例(**全角・半角の
  両方を置く**)で先に検算。
- 温度 0.6 では 1 走行で何も言えない。水準内の分散を先に出し、差は Fisher で見る。
