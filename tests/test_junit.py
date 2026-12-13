# -*- coding: utf-8 -*-
"""JUnit 解析的边界情况：重复用例、DTD 拒绝、error 与 skipped 的区分、无名用例。"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from e2e.tools import junit as J     # noqa: E402
from e2e.tools import model as M     # noqa: E402


def _xml(tmp_path, name, body):
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return str(p)


def test_duplicate_case_across_files_last_wins(tmp_path):
    a = _xml(tmp_path, "a.xml",
             '<testsuites><testsuite name="a">'
             '<testcase name="X-1" time="1.0"/></testsuite></testsuites>')
    b = _xml(tmp_path, "b.xml",
             '<testsuites><testsuite name="b">'
             '<testcase name="X-1" time="2.0"><failure message="boom">t</failure>'
             '</testcase></testsuite></testsuites>')
    merged, warns = J.merge([a, b])
    assert merged["X-1"]["status"] == M.ST_FAIL      # 后一份为准
    assert merged["X-1"]["seconds"] == 2.0
    assert any("X-1" in w for w in warns)


def test_duplicate_within_one_file_last_wins(tmp_path):
    p = _xml(tmp_path, "c.xml",
             '<testsuite name="c">'
             '<testcase name="Y-1" time="1.0"/>'
             '<testcase name="Y-1" time="3.0"><failure message="x">t</failure></testcase>'
             '</testsuite>')
    cases, _s, _t, warns = J.parse_file(p)
    assert cases["Y-1"]["status"] == M.ST_FAIL
    assert cases["Y-1"]["seconds"] == 3.0
    assert warns


def test_error_counts_as_failure_not_skip(tmp_path):
    p = _xml(tmp_path, "d.xml",
             '<testsuite name="d">'
             '<testcase name="E-1" time="1.0"><error message="env">boom</error></testcase>'
             '<testcase name="E-2" time="1.0"><skipped/></testcase>'
             '<testcase name="E-3" time="1.0"/>'
             '</testsuite>')
    cases, _s, _t, _w = J.parse_file(p)
    assert cases["E-1"]["status"] == M.ST_FAIL     # <error> 不是「跳过」
    assert cases["E-2"]["status"] == M.ST_SKIP
    assert cases["E-3"]["status"] == M.ST_PASS


def test_dtd_is_rejected(tmp_path):
    p = _xml(tmp_path, "e.xml",
             '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]>'
             '<testsuite name="e"><testcase name="Z-1"/></testsuite>')
    with pytest.raises(J.ParseError):
        J.parse_file(p)


def test_unicode_xml_is_rejected(tmp_path):
    p = _xml(tmp_path, "f.xml", "这不是 XML")
    with pytest.raises(J.ParseError):
        J.parse_file(p)


def test_nameless_testcase_is_skipped_with_warning(tmp_path):
    p = _xml(tmp_path, "g.xml",
             '<testsuite name="g"><testcase time="1.0"/></testsuite>')
    cases, _s, _t, warns = J.parse_file(p)
    assert cases == {}
    assert warns


def test_trace_and_screenshot_from_properties(tmp_path):
    p = _xml(tmp_path, "h.xml",
             '<testsuite name="h"><testcase name="P-1" time="1.0">'
             '<properties><property name="trace" value="line1\nline2"/>'
             '<property name="screenshot" value="shots/P-1.png"/>'
             '</properties></testcase></testsuite>')
    cases, _s, _t, _w = J.parse_file(p)
    # XML 规范把属性值里的换行归一成空格，所以 property 里的多行会变成一行
    assert cases["P-1"]["trace"] == "line1 line2"
    assert cases["P-1"]["screenshot"] == "shots/P-1.png"


def test_multiline_trace_comes_from_failure_text(tmp_path):
    """多行 trace 必须写在 <failure> 元素文本里——那里换行会被保留。"""
    p = _xml(tmp_path, "i.xml",
             '<testsuite name="i"><testcase name="Q-1" time="1.0">'
             '<failure message="m">line1\nline2</failure>'
             '</testcase></testsuite>')
    cases, _s, _t, _w = J.parse_file(p)
    assert cases["Q-1"]["trace"] == "line1\nline2"
    assert cases["Q-1"]["status"] == M.ST_FAIL
