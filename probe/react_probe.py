#!/usr/bin/env python3
"""道具を持たせた ReAct ループで、同じ 4 水準を測る。

    python3 probe/react_probe.py ceiling            # 道具が解ける課題 = 天井の実演
    python3 probe/react_probe.py quality            # 型破り問題(道具が救えない)
    python3 probe/react_probe.py hard               # 道具で確かめても間違える帯
    N=5 python3 probe/react_probe.py quality none xhigh

単発版(effort_probe.py)との違いは**道具の有無だけ**。これがあると
「検算できる課題では全水準が天井に張り付く = 思考量の差が見えない」を実演できる。

`hard` は quality 帯が道具ありでは天井(思考あり 3 水準が全問正解)に張り付いた
のを受けた次の帯。狙いは 2 種:
①**前提の符号化を誤るとサンドボックスが誤答を"確認"してしまう**条件付き確率の変種
  (怠け者モンティ・恩赦確率が偏った三囚人)— シミュレーション自体は正しく
  走るので、間違いは思考(問題の読み)にだけ宿る
②**素朴な全探索がサンドボックスの 30 秒で死ぬ**探索(4 本柱ハノイ 12 枚 = 4^12 状態。
  Frame–Stewart の分割に気づけばサンドボックスで一瞬)— 円盤 10 枚だと素朴 BFS が
  数秒で通って道具が救うため、12 枚まで上げてある
答えはどれも作問時に列挙 / BFS / Frame–Stewart(4 本柱の最適性は Bousch 2014)
で検算済み。採点パターンは probe/judge_check.py の手作り例で先に検算する
(⚠️ CLAUDE.md の掟: 課題を足したらまず judge_check)。

サンドボックスは **docker の公開イメージ 1 行**で済ませてある(ビルド不要):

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

# 道具で確かめても間違える帯(設計意図は冒頭 docstring)。正答は作問時に検算済み:
# 怠け者モンティ = 1(司会が 3 番を開けた時点で 2 番に景品が確定)、
# 三囚人変種 = 1/5(定番の等確率版なら 1/3)、4 本柱ハノイ 12 枚 = 81 手
# (3 本柱の公式 2^12-1 = 4095 ではない)
HARD_TASKS = [
    ("3 つの扉のうち 1 つに景品がある。あなたが 1 番の扉を選ぶと、司会者は中身を"
     "知ったうえで、2 番と 3 番のうちヤギの扉を 1 つ開ける。どちらもヤギのときは"
     "必ず 2 番を開けるクセがある。今回、司会者は 3 番を開けた。ここで 2 番に"
     "変更すると当たる確率は?",
     [r"(?<!\d)100\s*%", r"(?:必ず|確実に)当た(?:る|り)(?!とは|わけ|と限)",
      r"確率\s*(?:は|:|:)?\s*\*{0,2}\s*1(?![\d./%])",
      # 「答え: 1(確実)」の形。実走行で 3 回 x に誤爆した(数字 1 の直後に
      # 括弧書きで確実/必ずが来る形は上のどれにも掛からなかった)。
      # ⚠️ 文字クラスには全角括弧 （ 0xff08 が要る。一度 ASCII の ( に化けた
      # まま入り、judge_check が ASCII 例しか持っていなかったのですり抜けた —
      # 検算の例には全角・半角の両方を置くこと
      r"(?<![\d/.])1\s*[(（]\s*(?:=\s*)?(?:確実|必ず)"],
     [r"(?<!\d)2\s*/\s*3", r"3\s*分の\s*2", r"(?<!\d)66", r"(?<!\d)1\s*/\s*2",
      r"(?<!\d)50\s*%", r"2\s*分の\s*1"]),
    ("囚人 A・B・C のうち 1 人だけが恩赦される。恩赦の確率は A が 1/4、B が 1/4、"
     "C が 1/2 だと分かっている。A が看守に「B と C の少なくとも一方は処刑される。"
     "処刑される 1 人の名前を教えてくれ」と頼むと、看守は正直に 1 人を答える"
     "(B と C の両方が処刑されるときは等確率でどちらかを選ぶ)。看守の答えは"
     "「B は処刑される」だった。このとき A が恩赦される確率は?",
     [r"(?<!\d)1\s*/\s*5", r"(?<!\d)20\s*%", r"5\s*分の\s*1", "五分の一",
      r"(?<!\d)0\.2(?!\d)"],
     [r"(?<!\d)1\s*/\s*3", r"(?<!\d)1\s*/\s*4", r"(?<!\d)33(?:\.3)?\s*%",
      r"(?<!\d)25\s*%", r"3\s*分の\s*1", r"4\s*分の\s*1"]),
    ("柱が 4 本あるハノイの塔で、円盤は 12 枚。小さい円盤の上に大きい円盤は"
     "置けない。1 回に動かせる円盤は 1 枚。12 枚すべてを最初の柱から別の 1 本の"
     "柱へ移す最少手数は?",
     [r"(?<!\d)81(?!\d)"],
     [r"(?<!\d)4095(?!\d)", r"(?<!\d)1023(?!\d)"]),
]


def run_code(code: str, local: bool) -> str:
    """サンドボックスで 1 回実行して stdout(または失敗の理由)を返す。"""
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
    tasks = {"ceiling": CEILING_TASKS, "hard": HARD_TASKS}.get(mode, QUALITY_TASKS)
    print(f"# react/{mode} levels={levels} N={n} "
          f"sandbox={'LOCAL(危険)' if local else IMAGE}", flush=True)
    score = {}
    for eff in levels:
        rows = []
        for ti, task in enumerate(tasks):
            for i in range(n):
                try:
                    r = react(task[0], eff, local)
                except RuntimeError as e:   # 一過性の 500 で長走行を落とさない。
                    print(f"  {eff:6s} t{ti} #{i} リトライ: {e}", flush=True)
                    r = react(task[0], eff, local)  # 2 回目も落ちたら本物 = 止める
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
