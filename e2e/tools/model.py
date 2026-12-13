# -*- coding: utf-8 -*-
"""报告的核心口径：状态判定、分组、通过率。

本模块刻意不依赖任何第三方库，也不读环境变量——它是「口径」的唯一来源。
所有可能被改坏的口径都收敛成模块级常量（见 ENGINE_CONST），便于变异测试定位。
"""
import csv
import os

# ---- 口径常量（变异测试的锚点） ----
GROUPS = ["会员数据", "SOP", "需求成交", "小程序回流", "招商闭环", "契约", "其他"]
# 工单：顶部汇总「四条闭环 + 招商闭环」是否全部通过
LOOP_GROUPS = ["会员数据", "SOP", "需求成交", "小程序回流", "招商闭环"]
DEFAULT_GROUP = "其他"

ST_PASS, ST_FAIL, ST_SKIP = "通过", "失败", "跳过"
ST_NOTRUN, ST_QUAR = "未执行", "已隔离"
# 工单：未执行与已隔离都不计入通过率；跳过仍在分母里（它跑过了但没通过）
COUNTED = (ST_PASS, ST_FAIL, ST_SKIP)
# 工单：被隔离的用例一律显示「已隔离」，优先于运行结果
QUARANTINE_WINS = True
# 小数位数：通过率保留 1 位（66.7%）
PCT_DECIMALS = 1
# 最近 N 次运行结果
HISTORY_LIMIT = 10


def half_up_div(num, den):
    """整数除法，四舍五入（half-up）。刻意不用 round()：后者是银行家舍入，
    62.5 会得到 62 而不是 63，与业务口径（.5 进位）不符。"""
    if den <= 0:
        raise ValueError("den 必须为正")
    if num < 0:
        raise ValueError("num 不得为负")
    return (num * 2 + den) // (den * 2)


def permille(passed, denom):
    """通过率，单位千分比（一位小数的百分比 = 千分比/10）。分母为 0 返回 None。"""
    if denom == 0:
        return None
    return half_up_div(passed * 1000, denom)


def pct_text(passed, denom):
    """工单要求「每组显示通过率」。分母 0 时给 — 而不是 0%（0/0 不是 0%）。"""
    pm = permille(passed, denom)
    if pm is None:
        return "—"
    if PCT_DECIMALS == 0:
        return "%d%%" % half_up_div(pm, 1000)
    return "%d.%d%%" % (pm // 10, pm % 10)


class Case(object):
    __slots__ = ("case_id", "name", "group", "status", "seconds", "in_xml",
                 "trace", "screenshot", "history")

    def __init__(self, case_id, name, group, status, seconds=None, in_xml=False,
                 trace=None, screenshot=None, history=None):
        self.case_id = case_id
        self.name = name
        self.group = group
        self.status = status
        self.seconds = seconds
        self.in_xml = in_xml
        self.trace = trace
        self.screenshot = screenshot
        self.history = history or []

    @property
    def counted(self):
        return self.status in COUNTED

    @property
    def last_run_at(self):
        return self.history[-1]["at"] if self.history else ""

    @property
    def recent(self):
        """最近 HISTORY_LIMIT 次，按时间从早到晚。"""
        return self.history[-HISTORY_LIMIT:]


class Group(object):
    def __init__(self, name):
        self.name = name
        self.cases = []

    def count(self, *sts):
        return sum(1 for c in self.cases if c.status in sts)

    @property
    def total(self):
        return len(self.cases)

    @property
    def xml_total(self):
        return sum(1 for c in self.cases if c.in_xml)

    @property
    def denom(self):
        return self.count(*COUNTED)

    @property
    def passed(self):
        return self.count(ST_PASS)

    @property
    def rate_text(self):
        return pct_text(self.passed, self.denom)

    @property
    def all_pass(self):
        """全部通过 = 有执行的用例 且 无一失败/跳过。空组不算「全部通过」。"""
        return self.denom > 0 and self.passed == self.denom


class Report(object):
    def __init__(self, cases, warnings=None):
        self.cases = cases
        self.warnings = warnings or []
        self.groups = []
        by = {}
        for name in GROUPS:
            g = Group(name)
            self.groups.append(g)
            by[name] = g
        for c in cases:
            by[c.group].cases.append(c)

    @property
    def total(self):
        return len(self.cases)

    @property
    def xml_distinct(self):
        return sum(1 for c in self.cases if c.in_xml)

    @property
    def loop_groups(self):
        return [g for g in self.groups if g.name in LOOP_GROUPS]

    @property
    def all_loops_pass(self):
        return all(g.all_pass for g in self.loop_groups)

    def loop_summary(self):
        """顶部汇总所需的判据：哪几条闭环没全过、为什么。"""
        bad = []
        for g in self.loop_groups:
            if g.all_pass:
                continue
            if g.denom == 0:
                bad.append("%s：无执行用例，无法确认通过" % g.name)
            else:
                bad.append("%s：%d 条未通过" % (g.name, g.denom - g.passed))
        return bad


def load_cases(path):
    """读用例清单 CSV。列为 case_id,name,closed_loop,quarantined[,owner]。"""
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            cid = (r.get("case_id") or "").strip()
            if not cid:
                continue
            q = (r.get("quarantined") or "").strip().lower() in ("1", "true", "yes", "y")
            g = (r.get("closed_loop") or "").strip() or DEFAULT_GROUP
            if g not in GROUPS:
                g = DEFAULT_GROUP
            rows.append({"case_id": cid, "name": (r.get("name") or "").strip(),
                         "group": g, "quarantined": q})
    return rows


def build(case_rows, xml_cases, history, warnings=None):
    """合并三份 JUnit XML 与用例清单，产出 Report。

    xml_cases: {case_id: {"status":..,"seconds":..,"trace":..,"screenshot":..,
                          "suite":..,"timestamp":..,"duplicate":bool}}
    history:   {case_id: [{"run":..,"status":..,"at":..}, ...]}  从早到晚
    """
    warn = list(warnings or [])
    hist = history or {}
    by_id = {}
    for r in case_rows:
        by_id[r["case_id"]] = r

    cases = []
    seen = set()
    for r in case_rows:
        cid = r["case_id"]
        seen.add(cid)
        x = xml_cases.get(cid)
        in_xml = x is not None
        if r["quarantined"] and QUARANTINE_WINS:
            st = ST_QUAR
        elif not in_xml:
            st = ST_NOTRUN
        else:
            st = x["status"]
        cases.append(Case(cid, r["name"], r["group"], st,
                          seconds=(x["seconds"] if in_xml else None),
                          in_xml=in_xml,
                          trace=(x.get("trace") if in_xml else None),
                          screenshot=(x.get("screenshot") if in_xml else None),
                          history=hist.get(cid) or []))

    # XML 里有、清单里没有的用例：归到「其他」，名字就用 case_id，并告警
    for cid in sorted(xml_cases):
        if cid in seen:
            continue
        x = xml_cases[cid]
        warn.append("用例 %s 出现在 JUnit XML（suite=%s）但不在用例清单里，已归入「%s」"
                    % (cid, x.get("suite", "?"), DEFAULT_GROUP))
        cases.append(Case(cid, cid, DEFAULT_GROUP, x["status"], seconds=x["seconds"],
                          in_xml=True, trace=x.get("trace"),
                          screenshot=x.get("screenshot"), history=hist.get(cid) or []))
    return Report(cases, warn)
