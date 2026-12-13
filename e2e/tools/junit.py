# -*- coding: utf-8 -*-
"""JUnit XML 解析：把 api / web / mini 三份 XML 归一成 {case_id: {...}}。

只用标准库 xml.etree（不引 lxml），且不接受 DTD —— 报告工具会读外部 CI 产物，
实体扩展攻击面不该留。
"""
import xml.etree.ElementTree as ET

from . import model as M

TRACE_PROP = "trace"
SHOT_PROP = "screenshot"
# 解析时是否拒绝 DTD/实体（安全口径，变异锚点）
REJECT_DTD = True


class ParseError(Exception):
    pass


def _text(node):
    return "".join(node.itertext()).strip() if node is not None else ""


def _props(tc):
    out = {}
    for pr in tc.findall("./properties/property"):
        k = pr.get("name")
        if k:
            out[k] = pr.get("value", "")
    return out


def _status_of(tc):
    """失败与错误都算「失败」；skipped 算「跳过」；其余算「通过」。
    注意：JUnit 的 <error> 是环境/异常导致的失败，业务上同样不算通过。"""
    if tc.find("failure") is not None or tc.find("error") is not None:
        return M.ST_FAIL
    if tc.find("skipped") is not None:
        return M.ST_SKIP
    return M.ST_PASS


def parse_file(path):
    """解析单个 XML，返回 (cases, suite_name, timestamp, warnings)。"""
    warn = []
    raw = open(path, "rb").read()
    if REJECT_DTD and (b"<!DOCTYPE" in raw or b"<!ENTITY" in raw):
        raise ParseError("%s 含 DTD/ENTITY 声明，已拒绝解析" % path)
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        raise ParseError("%s 不是合法 XML：%s" % (path, e))

    suites = [root] if root.tag == "testsuite" else root.findall(".//testsuite")
    if root.tag == "testsuites":
        ts = root.get("timestamp") or ""
        suite_name = root.get("name") or "testsuites"
    else:
        ts = root.get("timestamp") or ""
        suite_name = root.get("name") or "testsuite"

    cases = {}
    for i, su in enumerate(suites):
        sname = su.get("name") or suite_name
        sts = su.get("timestamp") or ts
        for tc in su.findall("./testcase"):
            cid = (tc.get("name") or "").strip()
            if not cid:
                warn.append("%s 里有一个 testcase 没有 name，已跳过" % sname)
                continue
            pr = _props(tc)
            # 多行 trace 必须来自 <failure>/<error> 的元素文本：XML 规范会把属性值里的
            # 换行归一成空格，写进 property value="..." 的多行内容读出来会是一行。
            trace = (_text(tc.find("failure")) or _text(tc.find("error"))
                     or pr.get(TRACE_PROP, ""))
            try:
                sec = float(tc.get("time") or 0.0)
            except ValueError:
                sec = 0.0
            item = {"status": _status_of(tc), "seconds": sec, "trace": trace,
                    "screenshot": pr.get(SHOT_PROP, ""), "suite": sname, "timestamp": sts}
            if cid in cases:
                warn.append("用例 %s 在 %s 中重复出现，以最后一次为准（%s → %s）"
                            % (cid, sname, cases[cid]["status"], item["status"]))
            cases[cid] = item
    return cases, suite_name, ts, warn


def merge(paths):
    """合并多份 XML。同 case_id 跨文件重复时以最后一份为准并告警。"""
    merged, warn = {}, []
    for p in paths:
        one, _sn, _ts, w = parse_file(p)
        warn.extend(w)
        for cid, v in one.items():
            if cid in merged:
                warn.append("用例 %s 跨文件重复（%s → %s），以最后一次为准"
                            % (cid, merged[cid]["suite"], v["suite"]))
            merged[cid] = v
    return merged, warn
