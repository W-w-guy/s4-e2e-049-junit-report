# -*- coding: utf-8 -*-
"""「没跑」必须与「通过」区分开：SKIP 不能计进 PASS，互斥开关必须报错。

这条对应板上 #2809 的教训：把「没跑」记成「通过」会让变异测试变成假绿。
"""
import os
import re
import subprocess
import sys

import pytest

# ★ 本文件里的用例会自己再调 tools/verify.py，而 verify.py 内部又会跑 pytest tests。
#   不排除就会无限递归（实测一次刷出 40+ 个 python 进程、把机器拖死）。
#   verify.py 内部的 pytest 调用带 -m "not nested_verify"。
pytestmark = pytest.mark.nested_verify

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")


def _verify(*args):
    r = subprocess.run([sys.executable, "tools/verify.py", *args], cwd=ROOT, env=ENV,
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=900,
                       creationflags=0x08000000 if os.name == "nt" else 0)
    return r.returncode, r.stdout


def _summary(out):
    m = re.search(r"^SUMMARY (\d+)/(\d+) PASS(.*)$", out, re.M)
    assert m, "verify 输出里没有 SUMMARY 行"
    return int(m.group(1)), int(m.group(2)), m.group(3)


def test_no_browser_reports_skip_not_pass():
    rc, out = _verify("--no-browser")
    ok, tot, tail = _summary(out)
    assert rc == 0
    assert "SKIP" in tail, "SKIP 必须单独列出"
    # 关键：SKIP 那条不计入 PASS，所以分子分母都比完整跑时少 7 条
    assert (ok, tot) == (30, 30), "带 SKIP 时应为 30/30，实测 %d/%d" % (ok, tot)


def test_conflicting_switches_fail_loudly():
    rc, out = _verify("--no-browser", "--require-browser")
    assert rc != 0, "两个互斥开关同时给出必须报错，不能静默选一个"
    assert "断网渲染开关互斥" in out
    ok, tot, _tail = _summary(out)
    assert ok != tot, "有 FAIL 时分子不应等于分母"


def test_skip_line_is_marked_and_not_counted():
    _rc, out = _verify("--no-browser")
    assert "[SKIP] [AC3]" in out
    assert "不计入通过" in out
    # 不许出现「SKIP 但 SUMMARY 里算它通过」的假绿
    ok, tot, _t = _summary(out)
    n_pass = len([l for l in out.splitlines() if l.startswith("[PASS]")])
    assert ok == n_pass == 30, "SUMMARY 分子应等于 [PASS] 行数"
