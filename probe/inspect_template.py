#!/usr/bin/env python3
"""水準ごとにテンプレートが何を注入するかを目で見る(推測しないための一手)。

    python3 probe/inspect_template.py

`/apply-template` は messages をモデルに渡る直前の生プロンプトに変換して返す。
reasoning_effort が「トークン上限」ではなく **system への一節** であることは、
ここを見れば議論の余地なく分かる。`/props` の chat_template には、どの値が
許されるか(と 500 になるか)がそのまま書いてある。
"""
import json
import os
import urllib.request

URL = os.environ.get("URL", "http://127.0.0.1:8005")


def post(path: str, body: dict):
    req = urllib.request.Request(f"{URL}{path}", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=60))


msgs = [{"role": "system", "content": "SYS-CANARY"},
        {"role": "user", "content": "X"}]

for eff in (None, "none", "low", "medium", "xhigh"):
    body = {"messages": msgs}
    if eff:
        body["reasoning_effort"] = eff
    prompt = post("/apply-template", body)["prompt"]
    print(f"=== reasoning_effort={eff or '(省略)'}  len={len(prompt)}")
    print(prompt)

tpl = urllib.request.urlopen(f"{URL}/props", timeout=60)
tpl = json.load(tpl)["chat_template"]
print("=== chat_template のうち reasoning_effort を扱う行")
for i, line in enumerate(tpl.splitlines(), 1):
    if "reasoning_effort" in line:
        print(f"{i:4d}: {line.strip()}")
