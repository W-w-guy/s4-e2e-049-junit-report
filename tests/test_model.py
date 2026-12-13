# -*- coding: utf-8 -*-
"""口径单元测试。所有期望值都是手写字面量，不读被测模块的常量——
否则常量被改坏时期望值跟着漂移，测试会安静通过。
"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from e2e.tools import model as M   # noqa: E402

SAMPLES = os.path.join(ROOT, "samples")


# ---------------- 取整 ----------------

@pytest.mark.parametrize("num,den,want", [
    (1000, 16, 63),   # 62.5 → half-up 63；银行家舍入会得 62
    (5, 2, 3),        # 2.5 → 3
    (3, 2, 2),        # 1.5 → 2
    (7, 2, 4),        # 3.5 → 4
    (0, 5, 0),
    (9, 3, 3),
    (10, 3, 3),       # 3.33 → 3
    (11, 3, 4),       # 3.67 → 4
])
def test_half_up_div(num, den, want):
    assert M.half_up_div(num, den) == want


def test_half_up_div_rejects_bad_denominator():
    with pytest.raises(ValueError):
        M.half_up_div(1, 0)


# ---------------- 通过率文本 ----------------

@pytest.mark.parametrize("passed,denom,want", [
    (3, 4, "75.0%"),
    (3, 3, "100.0%"),
    (1, 2, "50.0%"),
    (2, 3, "66.7%"),      # 666.67‰ → 667 → 66.7%
    (17, 22, "77.3%"),    # 772.7‰ → 773 → 77.3%
    (0, 5, "0.0%"),
    (1, 16, "6.3%"),      # 62.5‰ → 63 → 6.3%（不是 6.2%）
    (0, 0, "—"),          # 0/0 不是 0%，是「无数据」
])
def test_pct_text(passed, denom, want):
    assert M.pct_text(passed, denom) == want


def test_permille_none_only_when_no_denominator():
    assert M.permille(0, 0) is None
    assert M.permille(0, 7) == 0


# ---------------- 状态口径 ----------------

def test_counted_set_excludes_notrun_and_quarantine_but_keeps_skip():
    """工单：未执行与已隔离不计入通过率。跳过必须留下（它跑过但没通过）。"""
    assert set(M.COUNTED) == {"通过", "失败", "跳过"}
    assert "未执行" not in M.COUNTED
    assert "已隔离" not in M.COUNTED


def _one(cid, group, quarantined, xml_status=None):
    rows = [{"case_id": cid, "name": cid, "group": group, "quarantined": quarantined}]
    xml = {}
    if xml_status:
        xml[cid] = {"status": xml_status, "seconds": 1.0, "trace": "", "screenshot": "",
                    "suite": "s", "timestamp": ""}
    return M.build(rows, xml, {})


def test_status_precedence():
    # 隔离优先于 XML 里的「通过」
    r = _one("A-1", "契约", True, "通过")
    assert r.cases[0].status == "已隔离"
    assert r.cases[0].in_xml is True
    # 隔离优先于「压根没跑」
    r = _one("A-2", "契约", True, None)
    assert r.cases[0].status == "已隔离"
    # 没隔离、XML 里没有 → 未执行
    r = _one("A-3", "契约", False, None)
    assert r.cases[0].status == "未执行"
    # 没隔离、XML 里有 → 用 XML 状态
    r = _one("A-4", "契约", False, "失败")
    assert r.cases[0].status == "失败"


def test_xml_only_case_goes_to_default_group_with_warning():
    rows = [{"case_id": "A-1", "name": "n", "group": "契约", "quarantined": False}]
    xml = {"A-1": {"status": "通过", "seconds": 1.0, "trace": "", "screenshot": "",
                   "suite": "s", "timestamp": ""},
           "X-9": {"status": "失败", "seconds": 2.0, "trace": "", "screenshot": "",
                   "suite": "s", "timestamp": ""}}
    rep = M.build(rows, xml, {})
    by = {c.case_id: c for c in rep.cases}
    assert by["X-9"].group == "其他"
    assert by["X-9"].name == "X-9"
    assert any("X-9" in w for w in rep.warnings)


def test_group_without_executed_cases_is_not_all_pass():
    """空组不能算「全部通过」——0/0 不是 100%。"""
    rows = [{"case_id": "A-1", "name": "n", "group": "会员数据", "quarantined": False}]
    rep = M.build(rows, {}, {})
    g = [x for x in rep.groups if x.name == "会员数据"][0]
    assert g.denom == 0
    assert g.rate_text == "—"
    assert g.all_pass is False


def test_history_is_truncated_to_ten():
    rows = [{"case_id": "A-1", "name": "n", "group": "契约", "quarantined": False}]
    hist = {"A-1": [{"run": "R%02d" % i, "status": "通过", "at": "2026-12-20T%02d:00:00" % (i % 24)}
                    for i in range(1, 13)]}
    rep = M.build(rows, {}, hist)
    c = rep.cases[0]
    assert len(c.history) == 12
    assert len(c.recent) == 10
    assert [h["run"] for h in c.recent] == ["R%02d" % i for i in range(3, 13)]
    assert c.last_run_at == "2026-12-20T12:00:00"


# ---------------- 真实样例的口径（硬编码期望） ----------------

@pytest.mark.parametrize("group,total,denom,passed,rate", [
    ("会员数据", 5, 4, 3, "75.0%"),
    ("SOP", 4, 3, 3, "100.0%"),
    ("需求成交", 4, 4, 3, "75.0%"),
    ("小程序回流", 3, 2, 1, "50.0%"),
    ("招商闭环", 4, 4, 3, "75.0%"),
    ("契约", 3, 3, 2, "66.7%"),
    ("其他", 2, 2, 2, "100.0%"),
])
def test_sample_group_numbers(group, total, denom, passed, rate):
    from e2e.tools import junit as J
    rows = M.load_cases(os.path.join(SAMPLES, "cases.csv"))
    xml, _ = J.merge([os.path.join(SAMPLES, n) for n in
                      ("junit_api.xml", "junit_web.xml", "junit_mini.xml")])
    rep = M.build(rows, xml, {})
    g = [x for x in rep.groups if x.name == group][0]
    assert (g.total, g.denom, g.passed, g.rate_text) == (total, denom, passed, rate)
    # 组分项之和必须等于组总数（防漏计/重计）
    assert (g.passed + g.count("失败") + g.count("跳过")
            + g.count("未执行") + g.count("已隔离")) == g.total
