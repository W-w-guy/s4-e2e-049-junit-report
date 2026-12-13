# -*- coding: utf-8 -*-
"""端到端：真的把 report.py 跑起来（两种入口都测），并在临时目录里核对产物。"""
import csv
import io
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")


def _args(outdir, js):
    return ["--cases", os.path.join(SAMPLES, "cases.csv"),
            "--xml", os.path.join(SAMPLES, "junit_api.xml"),
            "--xml", os.path.join(SAMPLES, "junit_web.xml"),
            "--xml", os.path.join(SAMPLES, "junit_mini.xml"),
            "--history", os.path.join(SAMPLES, "history.json"),
            "--outdir", outdir, "--json", js]


def _run(prefix, outdir, js, cwd=ROOT):
    cmd = [sys.executable] + prefix + _args(outdir, js)
    r = subprocess.run(cmd, cwd=cwd, env=ENV, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=180)
    return r


@pytest.mark.parametrize("prefix", [["e2e/tools/report.py"], ["-m", "e2e.tools.report"]])
def test_both_entry_styles_work(tmp_path, prefix):
    out = str(tmp_path / "out")
    js = str(tmp_path / "summary.json")
    r = _run(prefix, out, js)
    assert r.returncode == 0, r.stderr[-1500:]
    assert "REPORT total=25 xml=23 all_loops_pass=False" in r.stdout
    for name in ("report.html", "report.md", "report.csv"):
        assert os.path.getsize(os.path.join(out, name)) > 0


def test_run_from_other_cwd(tmp_path):
    """买家可能在别的目录调用绝对路径，入口不能依赖 cwd。"""
    out = str(tmp_path / "out")
    js = str(tmp_path / "s.json")
    r = _run([os.path.join(ROOT, "e2e", "tools", "report.py")], out, js, cwd=str(tmp_path))
    assert r.returncode == 0, r.stderr[-1500:]
    assert os.path.exists(os.path.join(out, "report.html"))


def test_summary_numbers_are_literal(tmp_path):
    out, js = str(tmp_path / "out"), str(tmp_path / "s.json")
    assert _run(["e2e/tools/report.py"], out, js).returncode == 0
    s = json.load(open(js, encoding="utf-8"))
    assert s["total"] == 25
    assert s["xml_distinct"] == 23
    assert s["all_loops_pass"] is False
    want = {"会员数据": (5, 4, 3, "75.0%"), "SOP": (4, 3, 3, "100.0%"),
            "需求成交": (4, 4, 3, "75.0%"), "小程序回流": (3, 2, 1, "50.0%"),
            "招商闭环": (4, 4, 3, "75.0%"), "契约": (3, 3, 2, "66.7%"),
            "其他": (2, 2, 2, "100.0%")}
    got = {g["name"]: (g["total"], g["denom"], g["passed"], g["rate"]) for g in s["groups"]}
    assert got == want
    # 各组用例数之和 == 报告总数（AC1 的核心等式）
    assert sum(g["total"] for g in s["groups"]) == s["total"]
    # 各组「来自 XML 的用例数」之和 == XML 去重后的用例数（AC1 的另一半）
    assert sum(g["xml_total"] for g in s["groups"]) == s["xml_distinct"]


def test_outputs_are_self_contained(tmp_path):
    out = str(tmp_path / "out")
    assert _run(["e2e/tools/report.py"], out, str(tmp_path / "s.json")).returncode == 0
    html = open(os.path.join(out, "report.html"), encoding="utf-8").read()
    # 每个 href 都必须是 outdir 内真实存在的相对路径
    import re
    links = re.findall(r'href="([^"]+)"', html)
    assert links, "报告里应当有 trace / 截图链接"
    for lk in links:
        assert not lk.startswith(("http:", "https:", "//", "data:")), "不得有外部链接：%s" % lk
        assert os.path.exists(os.path.join(out, lk.replace("/", os.sep))), "断链：%s" % lk
    # 截图与 trace 真的被复制/写出了
    assert os.path.isdir(os.path.join(out, "shots"))
    assert os.path.isdir(os.path.join(out, "traces"))


def test_csv_attachment_matches_ac4(tmp_path):
    out = str(tmp_path / "out")
    assert _run(["e2e/tools/report.py"], out, str(tmp_path / "s.json")).returncode == 0
    rows = list(csv.reader(io.StringIO(open(os.path.join(out, "report.csv"), encoding="utf-8").read())))
    assert rows[0] == ["case_id", "闭环", "状态", "耗时", "最近一次运行时间"]
    assert len(rows) == 26
    assert all(len(r) == 5 for r in rows)


def test_missing_xml_fails_loudly(tmp_path):
    """输入缺失必须报错退出，不能悄悄生成一份空报告。"""
    r = subprocess.run([sys.executable, "e2e/tools/report.py",
                        "--cases", os.path.join(SAMPLES, "cases.csv"),
                        "--xml", str(tmp_path / "nope.xml"),
                        "--outdir", str(tmp_path / "o")],
                       cwd=ROOT, env=ENV, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    assert r.returncode != 0
    assert not os.path.exists(os.path.join(str(tmp_path / "o"), "report.html"))
