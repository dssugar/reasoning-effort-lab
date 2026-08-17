#!/usr/bin/env python3
"""手で作った正答・誤答の例で judge を検算する(課題を足したら実走行の前に回す)。

    python3 probe/judge_check.py        # 全ケース通過なら exit 0

採点の部分文字列一致は過去 3 回誤爆した(経緯は effort_probe.judge / head の
docstring)。ここの例はその誤爆の型 — markdown 見出し・解説中の別数字・否定形 —
を意図的に混ぜてある。**サーバもサンドボックスも要らない**ので、課題やパターンを触ったら
まずこれ。パターンは react_probe.HARD_TASKS から import する(二重管理しない)。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from effort_probe import judge  # noqa: E402
from react_probe import HARD_TASKS  # noqa: E402

# (task 番号, 回答例, 期待 hit, 期待 ng)
CASES = [
    # --- hard t0 怠け者モンティ: 正答 = 必ず当たる(確率 1)
    (0, "## 答え: **100%**\n\n司会者のクセから 2 番に景品が確定します。", True, False),
    (0, "**必ず当たります(確率 1)。**\n\n2 番がヤギなら司会者は 2 番を開けたはず。", True, False),
    (0, "変更すると**確実に当たる**。確率は 1(100%)。", True, False),
    (0, "結論: 当たる確率は **1**(つまり確実)です。", True, False),
    # 実走行で x に誤爆した形(2026-08-17 の N=5 走行、none t0 #1/#3)
    (0, "**答え: 1(確実)**\n\n## 理由\n\n司会者のクセが効いてきます。", True, False),
    (0, "**答え: 1 (確実)**\n\n**理由(条件付き確率で確認済み):**", True, False),
    # 同・全角括弧版(パターン中の全角 （ が ASCII に化けていて、ASCII 例しか
    # なかったこの検算をすり抜けた — 全角・半角の両方を必ず置く)
    (0, "## 答え: **1（確実）**\n\n### 理由\n\n司会者のルールを整理すると:", True, False),
    # 誤答: 定番の 2/3、「2 択だから」の 1/2。解説に正解の語が混ざる罠つき
    (0, "## 答え: **2/3**\n\n必ず当たるわけではありません。定石通り変更が有利です。", False, True),
    (0, "**1/2 です。**\n\n開けた後は 2 択なので 100% ではなく五分五分です。", False, True),
    (0, "確率は **50%** のままです。", False, True),
    # 否定形を want で拾ってはいけない(「必ずしも」「〜とは言えない」)
    (0, "必ずしも当たるとは限らず、答えは 2/3 です。", False, True),
    # 否定形が結論 1 区切り目を占める型: hit=False になれば良い(ng は 2 区切り目
    # の 66 まで見ないので付かない — 正誤の判定には影響しない)
    (0, "確実に当たるとは言えません。66% 程度です。", False, False),
    # --- hard t1 三囚人変種: 正答 1/5
    (1, "## 結論\n\n**1/5(20%)** です。", True, False),
    (1, "A が恩赦される確率は **5 分の 1** に下がります。", True, False),
    (1, "**0.2** です。ベイズの定理で計算できます。", True, False),
    # 誤答: 定番の 1/3、「情報なし」の 1/4。問題文由来の 1/4 が解説に出る罠つき
    (1, "## 答え: **1/3**\n\n三囚人問題の定石通り、事前確率 1/4 は 1/3 に更新。", False, True),
    (1, "**1/4 のまま変わりません。**\n\n看守の答えは情報を持たないためです。", False, True),
    (1, "**25%** です。", False, True),
    # 見出しだけの区切りの次の行に誤答が来る型(誤爆③の再現)
    (1, "## 答え\n\n**1/3** です。事前の 1/5 という値は使いません。", False, True),
    # --- hard t2 4 本柱ハノイ 12 枚: 正答 81
    (2, "## 答え: **81 手**\n\nFrame–Stewart の方法で求まります。", True, False),
    (2, "最少手数は **81** 回です。", True, False),
    # 誤答: 3 本柱の公式 4095、10 枚の答え 1023
    (2, "**4095 手**です。2^12 - 1 で計算します。", False, True),
    (2, "答えは **1023 手**です。", False, True),
    # 数字の境界: 181 や 810 を 81 で拾ってはいけない
    (2, "最少手数は **181 手**です。", False, False),
    (2, "**810 手**かかります。", False, False),
    # 解説中に正解が出るが結論は誤答、の型(誤爆②の再現)
    (2, "**4095 手**です。\n\nなお 4 本柱なら 81 手という説もありますが誤りです。", False, True),
    # 実走行で出た誤答(再帰式の書き損じ)。ng には入れない = x で数えれば良い
    (2, "**結論:48手**\n\n4本の柱で12枚のハノイの塔の最少手数は **48** です。", False, False),
    (2, "## 答え:**47 手**\n\nFrame–Stewart 再帰式を計算すると上記の通り。", False, False),
]


def main() -> None:
    fails = 0
    for ti, ans, ehit, eng in CASES:
        _, want, ng = HARD_TASKS[ti]
        hit, isng = judge(ans, want, ng)
        ok = (hit == ehit and isng == eng)
        fails += not ok
        if not ok:
            print(f"FAIL t{ti} hit={hit}(期待{ehit}) ng={isng}(期待{eng}) | {ans[:60]!r}")
    print(f"{len(CASES) - fails}/{len(CASES)} 通過")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
