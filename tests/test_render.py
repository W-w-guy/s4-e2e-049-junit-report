# -*- coding: utf-8 -*-
"""渲染层测试：CSV 列契约、HTML 无外链、历史截断。期望值全部手写。"""
import csv
import io
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from e2e.tools import junit as J     # noqa: E402
from e2e.tools import model as M     # noqa: E402
from e2e.tools import render as R    # noqa: E402

SAMPLES = os.path.join(ROOT, "samples")
XMLS = [os.path.join(SAMPLES, n) for n in
        ("junit_api.xml", "junit_web.xml", "junit_mini.xml")]


@pytest.fixture(scope="module")
def rep():
    rows = M.load_cases(os.path.join(SAMPLES, "cases.csv"))
    xml, _ = J.merge(XMLS)
    import json
    hist = json.load(open(os.path.join(SAMPLES, "history.json"), encoding="utf-8"))
    return M.build(rows, xml, hist)


def test_csv_has_exactly_five_columns(rep):
    rows = list(csv.reader(io.StringIO(R.render_csv(rep))))
    assert rows[0] == ["case_id", "闭环", "状态", "耗时", "最近一次运行时间"]
    assert len(rows[0]) == 5
    assert all(len(r) == 5 for r in rows), "存在列数不为 5 的行"
    assert len(rows) == 26, "应为 1 行表头 + 25 行用例"


def test_csv_specific_rows_are_literal(rep):
    rows = {r[0]: r for r in csv.reader(io.StringIO(R.render_csv(rep)))}
    assert rows["MD-001"] == ["MD-001", "会员数据", "通过", "1.24s", "2026-12-21T08:10:00+08:00"]
    assert rows["MD-003"] == ["MD-003", "会员数据", "失败", "2.36s", "2026-12-21T08:12:00+08:00"]
    # 未执行：无耗时、无最近运行时间
    assert rows["MD-005"] == ["MD-005", "会员数据", "未执行", "—", ""]
    # 已隔离：SP-004 在 XML 里是「通过」，但隔离优先，且仍保留它跑过的时间
    assert rows["SP-004"] == ["SP-004", "SOP", "已隔离", "0.93s", "2026-12-21T08:24:00+08:00"]
    # 已隔离且从未跑过：时间留空
    assert rows["MB-003"] == ["MB-003", "小程序回流", "已隔离", "—", ""]


def test_csv_status_values_are_the_five_expected(rep):
    rows = list(csv.reader(io.StringIO(R.render_csv(rep))))
    sts = {r[2] for r in rows[1:]}          # 跳过表头行
    assert sts == {"通过", "失败", "跳过", "未执行", "已隔离"}


EXT = [
    (r"<script", "含 <script 标签（会引入外部脚本或内联脚本）"),
    (r"<link", "含 <link 标签（多半是外部样式表）"),
    (r"src\s*=\s*[\"'](?:https?:)?//", "存在指向外部的 src"),
    (r"href\s*=\s*[\"'](?:https?:)?//", "存在指向外部的 href"),
    (r"@import", "CSS 里有 @import"),
    (r"url\(\s*[\"']?(?:https?:)?//", "CSS 里有远程 url()"),
]


@pytest.mark.parametrize("pat,desc", EXT)
def test_html_has_no_external_dependency(rep, pat, desc):
    html = R.render_html(rep, "2026-12-21T09:00:00+08:00", XMLS)
    assert not re.search(pat, html, re.I), desc


def test_html_is_single_file_with_inline_style(rep):
    html = R.render_html(rep, "2026-12-21T09:00:00+08:00", XMLS)
    assert "<style>" in html and "background:#f6f8fa" in html
    assert html.lstrip().startswith("<!DOCTYPE html>")
    assert html.count("<html") == 1 and html.count("</html>") == 1


def test_html_renders_all_25_cases(rep):
    html = R.render_html(rep, "2026-12-21T09:00:00+08:00", XMLS)
    assert len(re.findall(r'<span class="st st-', html)) == 25
    for cid in ("MD-001", "SP-004", "DM-004", "MB-003", "ZS-004", "CT-003", "OT-002"):
        assert ">%s<" % cid in html or "%s</code>" % cid in html


def test_html_history_truncated_to_last_ten(rep):
    """MD-001 有 12 条历史，页面上必须只出现最近 10 条（R03..R12）。"""
    html = R.render_html(rep, "2026-12-21T09:00:00+08:00", XMLS)
    # 只取 MD-001 那一行：其余用例本来就只有 10 条，从 R01 开始是正常的
    m = re.search(r"<tr><td><code>MD-001</code>.*?</tr>", html, re.S)
    assert m, "页面上找不到 MD-001 的行"
    row = m.group(0)
    assert 'title="R12 通过"' in row
    assert 'title="R03' in row
    assert 'title="R01' not in row, "最早两次应被截掉"
    assert 'title="R02' not in row
    assert row.count('title="R') == 10
    # 10 格 × 23 条跑过的用例 = 230；隔离且未跑过的 MB-003 与未执行的 MD-005 无历史
    assert len(re.findall(r'<i class="st-', html)) == 230


def test_html_shows_loop_summary_banner(rep):
    html = R.render_html(rep, "2026-12-21T09:00:00+08:00", XMLS)
    assert "banner bad" in html and "四条闭环 + 招商闭环：未全部通过" in html
    for name in ("会员数据", "需求成交", "小程序回流", "招商闭环"):
        assert "<li>%s：1 条未通过</li>" % name in html
    assert "SOP：0 条未通过" not in html


def test_markdown_summary_numbers(rep):
    md = R.render_md(rep, "2026-12-21T09:00:00+08:00", XMLS)
    assert "| 契约 | 3 | 3 | 2 | 0 | 1 | 0 | 0 | **66.7%** |" in md
    assert "| 小程序回流 | 3 | 2 | 1 | 1 | 0 | 0 | 1 | **50.0%** |" in md
