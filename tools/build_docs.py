# -*- coding: utf-8 -*-
"""由实跑日志生成 ACCEPTANCE.md 与 docs/VERIFICATION_MATRIX.md。

用法：
    python tools/build_docs.py                      # 现跑一遍 verify（需要浏览器）
    python tools/build_docs.py --from-log logs/verify_win.log   # 用已有真实日志（不重跑）
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from kitlib import pii as P     # noqa: E402

SPEC = json.load(open(os.path.join(ROOT, "spec.json"), encoding="utf-8"))
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")


def W(rel, s):
    p = os.path.join(ROOT, rel.replace("/", os.sep))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def run(*a):
    r = subprocess.run([sys.executable, *a], cwd=ROOT, env=ENV, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=900,
                       creationflags=0x08000000 if os.name == "nt" else 0)
    return r.returncode, (r.stdout or "")


def acceptance(out):
    summary = [l for l in out.splitlines() if l.startswith("SUMMARY")]
    L = ["# 验收证据（ACCEPTANCE）", "",
         "本文件由 `tools/build_docs.py` 从 `python tools/verify.py` 的真实输出生成，",
         "每条 AC 的「实际输出原文」逐字摘取，未手工改写。", "",
         "```", (summary[-1] if summary else "（未取到 SUMMARY）"), "```", "",
         "## 逐条证据", ""]
    for ac in SPEC["acs"]:
        L += ["### AC%d 原文：%s" % (ac["n"], ac["text"]), "",
              "判定方式：见 `docs/VERIFICATION_MATRIX.md`；每条 AC 都配了反向对照。", "",
              "复核命令：", "", "```", ac["cmd"], "```", "", "实际输出原文：", ""]
        got = [l for l in out.splitlines() if any(l.startswith(p) for p in ac["prefixes"])]
        L += got if got else ["（未取到对应行——视为未通过）"]
        L.append("")
    return "\n".join(L)


def matrix(out):
    rows = []
    for ln in out.splitlines():
        m = re.match(r"^\[(PASS|FAIL|SKIP)\] (\[(?:AC\d|范围)\]) (.+)$", ln)
        if m:
            rows.append((m.group(1), m.group(2), m.group(3)[:120]))
    import inject as INJ
    import mutate as MU
    L = ["# 验证矩阵", "",
         "由 `tools/build_docs.py` 从 `python tools/verify.py` 的实跑 stdout 生成；",
         "变异与注入条目取自代码清单。", "", "## 一、逐条断言", ""]
    cur = None
    for st, ac, name in rows:
        if ac != cur:
            L += ["", "### %s" % ac, "", "| 状态 | 断言 |", "|---|---|"]
            cur = ac
        L.append("| %s | %s |" % (st, name.replace("|", "/")))
    L += ["", "## 二、变异（%d 处，改口径后重新生成产物再断言）" % len(MU.MUTATIONS), "",
          "| 编号 | 目标 | 改法 |", "|---|---|---|"]
    for mid, rel, old, new in MU.MUTATIONS:
        L.append("| %s | `%s` | `%s` → `%s` |"
                 % (mid, rel, old.replace("\n", "⏎")[:44], new.replace("\n", "⏎")[:44]))
    L += ["", "## 三、注入（%d 处，改交付物，不重新生成）" % len(INJ.INJECTIONS), "",
          "| 编号 | 注入 |", "|---|---|"]
    for iid, desc, _fn in INJ.INJECTIONS:
        L.append("| %s | %s |" % (iid, desc))
    L += ["", "## 四、怎么读这些读数", "",
          "- `[PASS]` 是自检真的跑出来的读数；`[FAIL]` 表示该条判据不成立。",
          "- 变异与注入的 CAUGHT 表示「故意改坏后测试报了红」，这是它们该有的样子；",
          "  要看的是 MISSED 与 INVALID 是否为 0。", ""]
    return "\n".join(L)


def main():
    if "--from-log" in sys.argv:
        rel = sys.argv[sys.argv.index("--from-log") + 1]
        out = open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace").read()
        rc = 0 if "SUMMARY" in out and not [l for l in out.splitlines()
                                            if l.startswith("[FAIL]")] else 2
    else:
        rc, out = run("tools/verify.py")
    W("ACCEPTANCE.md", acceptance(out))
    W("docs/VERIFICATION_MATRIX.md", matrix(out))
    scanned, hits = P.scan(ROOT)
    print("verify_rc=%d 断言=%d ｜ pii scanned=%d hits=%d"
          % (rc, len([l for l in out.splitlines() if l.startswith(("[PASS]", "[FAIL]"))]),
             scanned, len(hits)))
    return 0 if rc == 0 and not hits else 1


if __name__ == "__main__":
    sys.exit(main())
