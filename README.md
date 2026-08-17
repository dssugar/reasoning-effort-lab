# reasoning-effort-lab

llama.cpp の `reasoning_effort` を 4 水準（`none` / `low` / `medium` / `xhigh`）で
振って、**思考の長さで何がどれだけ変わるか**を測る小さなプローブです。対象は
Qwen3.8-27B（Q4_K_M）を `llama-server --jinja` で立てた OpenAI 互換の口です。

    URL=http://127.0.0.1:8005 python3 probe/inspect_template.py   # 水準が何を注入するか
    N=5 python3 probe/effort_probe.py cost                        # 思考量・時間・length 死
    N=5 python3 probe/effort_probe.py quality                     # 正答(型破り問題)
    N=5 python3 probe/react_probe.py ceiling                      # 道具つき: 天井の実演
    N=5 python3 probe/react_probe.py quality                      # 道具つき: 型破り問題
    N=5 python3 probe/react_probe.py hard                         # 道具でも救えない帯
    python3 probe/judge_check.py                                  # 採点の検算(サーバ不要)

`results/` は手元の実行結果そのまま、記事は `articles/` にあります。

## 道具（ReAct）側の再現条件

`react_probe.py` はモデルに python ツールを持たせます。サンドボックスは
**docker の公開イメージ 1 行**で、ビルドも custom image も要りません:

    docker run --rm --network none -i python:3.12-alpine python -

⚠️ `--local` を付けるとホストの python で直接実行します。**モデルが書いたコードを
自分の機械で走らせる**ことになるので、既定にはしていません。docker があれば
`git clone` だけで両方の設定を再現できます。

## 測って分かったこと（要点）

- 水準は**トークン上限ではなく system への一節**です。省略すると既定の `xhigh` に
  落ちます。テンプレが受けるのは `xhigh / medium / low` の 3 段だけで、**`high` と
  `minimal` は 500** になります（`none` はテンプレの手前で llama.cpp が thinking
  off に変換します）。
- **`low` は `medium` より長く考えます**。「簡潔に」の一節を刺す分、何も刺さない
  `medium`（＝素の思考量）より思考トークンが増えるためです。名前の直感と逆です。
- はっきり効くのは**切るか切らないか**です。道具なしで `none` 4/15 vs `xhigh`
  12/15（p=.009）、道具ありで `none` 10/15 vs 他 3 水準すべて 15/15（p=.042）。
  思考あり水準どうしは水準の順に並ぶものの 1〜2 問分で、全対 p=1.000〜.682 と
  有意になりません。
- **絞った思考は消えず別の場所に出ます**。隠れ思考を切ると、途中の本文とツール
  引数が 536 tok（思考ありは 235〜342 tok）へ倍増しました。ReAct の scratchpad は
  思考の置き場所です。
- **課題が悪いと何も見えません**。検算できる問題は全水準が天井に張り付きます。
  単発で差が出たのは「有名問題の条件を変えた版」、道具ありで差が出たのは
  「道具でも救えない帯」（`hard`）だけでした。
- **道具でも救えない帯では、注入なしの `medium` が `none` 側に落ちました**
  （4 本柱ハノイ 12 枚: `none`/`medium` 4/10 vs `low` 8/10・`xhigh` 9/10）。
  `medium` は思考中央値 173 tok で暗記の Frame–Stewart を書き損じ、サンドボックスが
  その再帰を実行して誤答を「検算」してしまいます。500 tok 以上考えた走行は 17/20
  正解、未満は 4/10（p=.030）。**効くのは水準の名前ではなく、実際に費やされた
  思考トークン**でした。
- 一方、条件付き確率の変種（怠け者モンティ・偏った三囚人）は道具ありだと
  **全水準 10/10 で既に天井**です。27B に「変種で引っかける」は通じません。

## 計器の作法（踏んだ穴）

- 時間とトークンは推定せず、serve の `timings` を使います。思考と本文の切り分けは
  `reasoning_content` を `/tokenize` に投げた**実トークン数**です（文字数で代用
  しません）。
- **採点の部分文字列一致は両方向に誤爆します**（4 回踏みました）。「妥当では
  ありません」を「妥当ではない」で拾えず正解を誤答に数え、結論「50 円」でも解説中の
  「5円」を拾って誤答を正解に数え、markdown 見出しの次の行の数字まで拾い、
  正規表現に書いた**全角括弧が ASCII に化けて**「答え: 1（確実）」を取りこぼし
  ました。対策は、数字の境界つき正規表現・結論の 1 区切りだけに当てる・**全文を
  JSONL に残す**（`DUMP=path`）・課題を足したら `judge_check.py` の手作り例
  （**全角・半角の両方を置く**）で先に検算する、の 4 つです。
- 温度 0.6 では 1 走行で何も言えません。水準内の分散を先に出し、差は Fisher で
  見ます。
