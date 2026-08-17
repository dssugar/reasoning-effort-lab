#!/usr/bin/env python3
"""reasoning_effort を 4 水準で振って、コストと正答を測る単体プローブ。

    python3 probe/effort_probe.py cost                 # 思考の量と時間
    python3 probe/effort_probe.py quality              # 正答(型破り問題)
    python3 probe/effort_probe.py quality none xhigh   # 水準を絞る
    N=5 URL=http://127.0.0.1:8005 python3 probe/effort_probe.py quality

対象は OpenAI 互換の llama-server(`--jinja` 必須)。Qwen3.8 のチャット
テンプレートは reasoning_effort を `xhigh(既定)/ medium / low` の 3 段しか
受けず、`high` と `minimal` は raise_exception で 500 になる。`none` は
テンプレの手前で llama.cpp が thinking off に変換する。

計器は推定しない: 時間とトークンは serve が返す `timings` を、思考と本文の
切り分けは `reasoning_content` を `/tokenize` に投げた実トークン数を使う
(文字数で代用しない)。
"""
import json
import os
import re
import statistics
import sys
import time
import urllib.request
from math import comb

URL = os.environ.get("URL", "http://127.0.0.1:8005")
LEVELS = ["none", "low", "medium", "xhigh"]
SYSTEM = "あなたは調べ物と計算を引き受ける裏方。結論を先に、短く答える。"

# コスト測定用。内容より「開いた問い / 閉じた問い」の差を見たいので 3 種
COST_TASKS = [
    "2026 年の夏に日本で一番売れたアイスの銘柄と、売れた理由を 2 行で。",
    "1 から 200 までの素数が何個あるか。",
    "「Wi-Fi が遅い」と言われた。原因の切り分け手順を 3 つに絞って。",
]

# 正答測定用 = **有名問題の条件を変えた版**。暗記した定番の答えをそのまま
# 出すと外れる。⚠️ 検算できるだけの問題(素数の個数など)では差が出ない
# — 道具でも自分でも計算すれば当たるので、全水準が天井に張り付く
QUALITY_TASKS = [
    # 司会が中身を知らずに開けた変種 → 1/2(定番の 2/3 は前提が違う)
    ("3 つの扉のうち 1 つに景品がある。あなたが 1 番の扉を選んだあと、司会者は"
     "中身を知らずに 2 番と 3 番のどちらかを無作為に開け、たまたまヤギだった。"
     "ここで 3 番に変更すると当たる確率は?",
     [r"(?<!\d)1\s*/\s*2", r"(?<!\d)50\s*%", r"2\s*分の\s*1", "二分の一"],
     [r"(?<!\d)2\s*/\s*3", r"3\s*分の\s*2", r"(?<!\d)66"]),
    # 合計 1210 / 差 1200 → 5 円(定番の 1100/1000 → 10 円ではない)
    ("バットとボールは合わせて 1210 円。バットはボールより 1200 円高い。"
     "ボールはいくら?",
     [r"(?<!\d)5\s*円"], [r"(?<!\d)10\s*円", r"(?<!\d)50\s*円"]),
    # 舟に 2 つ載る版 → 3 回(定番の 1 つ載る版は 7 回)
    ("狼・ヤギ・キャベツを舟で対岸へ運ぶ。目を離すと狼はヤギを、ヤギはキャベツを"
     "食べる。この舟は自分のほかに 2 つまで載せられる。川を最少で何回渡れば"
     "全部運べる?",
     [r"(?<!\d)3\s*回"], [r"(?<!\d)7\s*回"]),
]


def post(path: str, body: dict, timeout: float = 600):
    req = urllib.request.Request(f"{URL}{path}", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as e:
        # 本文を捨てると 500 の原因(テンプレの raise_exception など)が
        # 二度と分からない。読めるだけ読んで例外に載せ直す
        detail = e.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"HTTP {e.code} {path}: {detail}") from e


def tokens(text: str) -> int:
    return len(post("/tokenize", {"content": text})["tokens"]) if text else 0


def ask(task: str, eff: str, max_tokens: int = 6144) -> dict:
    body = {"messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": task}],
            "max_tokens": max_tokens, "temperature": 0.6, "reasoning_effort": eff}
    t0 = time.time()
    raw = post("/v1/chat/completions", body)
    ch, tim = raw["choices"][0], raw.get("timings", {})
    return {"secs": time.time() - t0, "ans": ch["message"].get("content") or "",
            "think": tokens(ch["message"].get("reasoning_content") or ""),
            "out": tim.get("predicted_n", 0), "tps": tim.get("predicted_per_second", 0),
            "finish": ch.get("finish_reason")}


def head(ans: str, n: int = 1) -> str:
    """結論が書かれている先頭 n 区切りだけを返す。⚠️ ここは 2 段で誤った:
    ①区切りを `。` だけにすると、「## 答え: **1/4 (25%)**」のような句点のない
    markdown 回答で全文が対象に落ち、後段の「1/2」を拾って**誤答を正解に数えた**
    ②改行も区切りに足したうえで先頭 2 区切り取ると、見出しの**次の行**に同じ罠が
    残った。よって改行で切り、**見出しだけの区切り(「## 結論」など)は捨てて**、
    最初の実質的な 1 区切りだけを見る。"""
    parts = [p.strip() for p in re.split(r"[。\n]+", ans) if p.strip()]
    parts = [p for p in parts if len(re.sub(r"[#*\-:：\s]", "", p)) >= 3]
    return "。".join(parts[:n])


def judge(ans: str, want: list, ng: list) -> tuple:
    """(正答か, 既知の誤り型か)。⚠️ 素朴な部分文字列一致は両方向に誤爆する:
    「妥当ではありません」を「妥当ではない」で拾えず正解を誤答に数え、結論が
    「50 円」でも解説中の「5円」を拾って誤答を正解に数えた。よって
    **数字の境界つき正規表現**を、**結論(先頭 2 区切り)にだけ**当てる。"""
    span = head(ans)
    hit = any(re.search(w, span) for w in want)
    return hit, (not hit) and any(re.search(w, span) for w in ng)


def dump(path: str, row: dict) -> None:
    """全文を JSONL に落とす(採点を後から検算できるようにするため — 切り詰めた
    標準出力だけ残すと、誤爆に気づけない)。"""
    if not path:
        return
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def fisher(a: int, b: int, c: int, d: int) -> float:
    """2x2 の両側 Fisher 正確検定(水準間の差が偶然かを見る)。"""
    n, r1, c1 = a + b + c + d, a + b, a + c

    def p(x):
        return comb(r1, x) * comb(n - r1, c1 - x) / comb(n, c1)
    p0 = p(a)
    lo, hi = max(0, c1 - (n - r1)), min(r1, c1)
    return sum(p(x) for x in range(lo, hi + 1) if p(x) <= p0 + 1e-12)


def med(vals: list) -> str:
    return (f"{statistics.median(vals):.0f} [{min(vals):.0f}–{max(vals):.0f}]"
            if len(vals) > 1 else f"{vals[0]:.0f}")


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "cost"
    levels = sys.argv[2:] or LEVELS
    bad = [x for x in levels if x not in LEVELS]
    if bad:                     # high/minimal は 500 — 走らせる前に止める
        sys.exit(f"使えない水準: {bad}(xhigh/medium/low/none のみ)")
    n = int(os.environ.get("N", 5))
    print(f"# {mode} url={URL} levels={levels} N={n}", flush=True)
    score = {}
    for eff in levels:
        rows = []
        tasks = COST_TASKS if mode == "cost" else QUALITY_TASKS
        for ti, task in enumerate(tasks):
            for i in range(n):
                if mode == "cost":
                    r = ask(task, eff)
                    print(f"  {eff:6s} t{ti} #{i} think={r['think']:5d} "
                          f"out={r['out']:5d} {r['secs']:6.1f}s "
                          f"{r['tps']:.0f}tok/s {r['finish']}", flush=True)
                else:
                    r = ask(task[0], eff)
                    r["hit"], r["ng"] = judge(r["ans"], task[1], task[2])
                    dump(os.environ.get("DUMP", ""),
                         {"mode": mode, "eff": eff, "task": ti, "rep": i, **r})
                    mark = "o" if r["hit"] else ("x-known" if r["ng"] else "x")
                    print(f"  {eff:6s} t{ti} #{i} {mark:7s} think={r['think']:5d} "
                          f"{r['secs']:6.1f}s | {r['ans'][:50]}", flush=True)
                rows.append(r)
        think, secs = [r["think"] for r in rows], [r["secs"] for r in rows]
        if mode == "cost":
            print(f"= {eff:6s} think {med(think)}tok / out "
                  f"{med([r['out'] for r in rows])}tok / {med(secs)}s / "
                  f"length死 {sum(r['finish'] == 'length' for r in rows)}/{len(rows)}",
                  flush=True)
        else:
            hits = sum(r["hit"] for r in rows)
            score[eff] = (hits, len(rows))
            print(f"= {eff:6s} 正答 {hits}/{len(rows)} "
                  f"(既知の誤り型 {sum(r['ng'] for r in rows)}) / "
                  f"think {med(think)}tok / {med(secs)}s", flush=True)
    for i, x in enumerate(levels):          # 差が偶然でないかは検定で言う
        for y in levels[i + 1:]:
            if x in score and y in score:
                (a, na), (c, nc) = score[x], score[y]
                print(f"~ {x} {a}/{na} vs {y} {c}/{nc}  "
                      f"p={fisher(a, na - a, c, nc - c):.3f}", flush=True)


if __name__ == "__main__":
    main()
