#!/usr/bin/env python3
"""道具を持たせた ReAct ループで、同じ 4 水準を測る。

    python3 probe/react_probe.py ceiling            # 道具が解ける課題 = 天井の実演
    python3 probe/react_probe.py quality            # 型破り問題(道具が救えない)
    N=5 python3 probe/react_probe.py quality none xhigh

単発版(effort_probe.py)との違いは**道具の有無だけ**。これがあると
「検算できる課題では全水準が天井に張り付く = 思考量の差が見えない」を実演できる。

砂場は **docker の公開イメージ 1 行**で済ませてある(ビルド不要):

    docker run --rm --network none -i python:3.12-alpine python -

⚠️ `--local` を付けるとこのホストの python で直接実行する。**モデルが書いた
コードを自分の機械で走らせる**ことになるので既定にはしていない。
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from effort_probe import (LEVELS, QUALITY_TASKS, dump, fisher, judge,  # noqa: E402
                          med, post, tokens)

IMAGE = os.environ.get("IMAGE", "python:3.12-alpine")
MAX_TURNS = 6
EXEC_TIMEOUT = 30
SYSTEM = ("あなたは調べ物と計算を引き受ける裏方。python ツールで確かめられることは"
          "確かめてから、結論を先に短く答える。答えが出たらツールを呼ばずに答える。")

TOOLS = [{"type": "function", "function": {
    "name": "python", "description": "python コードを実行して stdout を返す",
    "parameters": {"type": "object", "required": ["code"], "properties": {
        "code": {"type": "string", "description": "実行するコード"}}}}}]

# 道具が答えを出せる課題 = 天井の実演用。⚠️ この手の課題で水準を比べても
# 何も分からない、を示すためだけに置いてある
CEILING_TASKS = [
    ("172 と 258 の最小公倍数は?", [r"(?<!\d)516"], []),
    ("1 から 200 までに素数は何個ある?", [r"(?<!\d)46(?!\d)"], []),
    ("2026 年 8 月 17 日は何曜日?", ["月曜"], ["日曜", "火曜"]),
]


def run_code(code: str, local: bool) -> str:
    """砂場で 1 回実行して stdout(または失敗の理由)を返す。"""
    cmd = ([sys.executable, "-"] if local else
           ["docker", "run", "--rm", "--network", "none", "-i", IMAGE, "python", "-"])
    try:
        p = subprocess.run(cmd, input=code, capture_output=True, text=True,
                           timeout=EXEC_TIMEOUT)
    except subprocess.TimeoutExpired:
        return f"(timeout: {EXEC_TIMEOUT}s)"
    out = (p.stdout or "") + (p.stderr or "")
    return out[:2000] or "(出力なし)"


def react(task: str, eff: str, local: bool) -> dict:
    """ツール往復つきの 1 課題。返すのは最終テキストと計器。"""
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": task}]
    t0, think, turns, ext = time.time(), 0, 0, 0
    for i in range(MAX_TURNS):
        body = {"messages": msgs, "max_tokens": 6144, "temperature": 0.6,
                "reasoning_effort": eff, "tools": TOOLS}
        ch = post("/v1/chat/completions", body)["choices"][0]
        msg = ch["message"]
        if i == 0:                      # 1 手目の思考量だけ測る(水準の効きはここ)
            think = tokens(msg.get("reasoning_content") or "")
        calls = msg.get("tool_calls") or []
        if calls:      # 最終回答は数えない = 途中に書いた分だけが「逃げ先」
            ext += tokens(msg.get("content") or "")
            ext += sum(tokens(c["function"].get("arguments") or "") for c in calls)
        msgs.append({"role": "assistant", "content": msg.get("content") or "",
                     "tool_calls": calls})
        if not calls:                   # ツールを呼ばなくなったら最終回答
            return {"secs": time.time() - t0, "ans": msg.get("content") or "",
                    "think": think, "ext": ext, "turns": turns,
                    "finish": ch.get("finish_reason")}
        for c in calls:
            turns += 1
            try:
                code = json.loads(c["function"]["arguments"]).get("code", "")
            except json.JSONDecodeError:
                code = ""
            msgs.append({"role": "tool", "tool_call_id": c.get("id", ""),
                         "content": run_code(code, local)})
    # 上限に当たったらツールを取り上げて結論だけ求める(途中経過も一級の結果)
    msgs.append({"role": "user", "content": "ここまでで分かったことから結論だけ答えて。"})
    ch = post("/v1/chat/completions",
              {"messages": msgs, "max_tokens": 2048, "temperature": 0.6,
               "reasoning_effort": eff})["choices"][0]
    return {"secs": time.time() - t0, "ans": ch["message"].get("content") or "",
            "think": think, "ext": ext, "turns": turns, "finish": "max_turns"}


def main() -> None:
    argv = [a for a in sys.argv[1:] if a != "--local"]
    local = "--local" in sys.argv
    mode = argv[0] if argv else "quality"
    levels = argv[1:] or LEVELS
    bad = [x for x in levels if x not in LEVELS]
    if bad:
        sys.exit(f"使えない水準: {bad}(xhigh/medium/low/none のみ)")
    n = int(os.environ.get("N", 5))
    tasks = CEILING_TASKS if mode == "ceiling" else QUALITY_TASKS
    print(f"# react/{mode} levels={levels} N={n} "
          f"sandbox={'LOCAL(危険)' if local else IMAGE}", flush=True)
    score = {}
    for eff in levels:
        rows = []
        for ti, task in enumerate(tasks):
            for i in range(n):
                r = react(task[0], eff, local)
                r["hit"], r["ng"] = judge(r["ans"], task[1], task[2])
                dump(os.environ.get("DUMP", ""),
                     {"mode": mode, "eff": eff, "task": ti, "rep": i, **r})
                mark = "o" if r["hit"] else ("x-known" if r["ng"] else "x")
                print(f"  {eff:6s} t{ti} #{i} {mark:7s} think={r['think']:5d} "
                      f"ext={r['ext']:5d} tool={r['turns']} {r['secs']:6.1f}s "
                      f"| {r['ans'][:50]}",
                      flush=True)
                rows.append(r)
        hits = sum(r["hit"] for r in rows)
        score[eff] = (hits, len(rows))
        print(f"= {eff:6s} 正答 {hits}/{len(rows)} "
              f"(既知の誤り型 {sum(r['ng'] for r in rows)}) / "
              f"think {med([r['think'] for r in rows])}tok / "
              f"ext {med([r['ext'] for r in rows])}tok / "
              f"tool {med([r['turns'] for r in rows])}回 / "
              f"{med([r['secs'] for r in rows])}s", flush=True)
    for i, x in enumerate(levels):
        for y in levels[i + 1:]:
            if x in score and y in score:
                (a, na), (c, nc) = score[x], score[y]
                print(f"~ {x} {a}/{na} vs {y} {c}/{nc}  "
                      f"p={fisher(a, na - a, c, nc - c):.3f}", flush=True)


if __name__ == "__main__":
    main()
