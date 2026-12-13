# -*- coding: utf-8 -*-
"""自检：逐条 AC 打印可核对的行，形如 [PASS] [AC3] 名称 实测值。

判据不是「我写了什么」，而是「跑出来是什么」：
  AC1 各组用例数与 XML 合计一致      → 组分项求和 vs XML 实际解析条数，并做少传一份的反证
  AC2 未执行/已隔离不计入通过率      → 硬编码期望 + 反事实分母对照 + 取整判别力自证
  AC3 HTML 断网可开、样式与链接正常  → 真实 Chromium 断网渲染 + computedStyle + 链接存在性 + 反向对照
  AC4 CSV 五列                      → 表头逐字、每行列数、逐行字面量
"""
import csv
import io
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (ROOT, os.path.join(ROOT, "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)

from e2e.tools import junit as J     # noqa: E402
from e2e.tools import model as M     # noqa: E402
from e2e.tools import render as R    # noqa: E402
from e2e.tools import report as RP   # noqa: E402

SAMPLES = os.path.join(ROOT, "samples")
OUT = os.path.join(ROOT, "out")
XMLS = [os.path.join(SAMPLES, n) for n in
        ("junit_api.xml", "junit_web.xml", "junit_mini.xml")]
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")

# 工单给的 7 个分组与它们的期望数字（硬编码，不读被测模块的常量）
WANT = {
    "会员数据": (5, 4, 3, "75.0%"),
    "SOP": (4, 3, 3, "100.0%"),
    "需求成交": (4, 4, 3, "75.0%"),
    "小程序回流": (3, 2, 1, "50.0%"),
    "招商闭环": (4, 4, 3, "75.0%"),
    "契约": (3, 3, 2, "66.7%"),
    "其他": (2, 2, 2, "100.0%"),
}
WANT_TOTAL, WANT_XML = 25, 23
WANT_XML_PER_FILE = {"junit_api.xml": 11, "junit_web.xml": 8, "junit_mini.xml": 4}

_ok = _fail = _skip = 0
LINES = []


def check(cond, tag, name, detail=""):
    global _ok, _fail
    if cond:
        _ok += 1
        LINES.append("[PASS] [%s] %s %s" % (tag, name, detail))
    else:
        _fail += 1
        LINES.append("[FAIL] [%s] %s %s" % (tag, name, detail))
    return cond


def _load(xmls=None, cases=None):
    rows = M.load_cases(cases or os.path.join(SAMPLES, "cases.csv"))
    xml, warns = J.merge(xmls if xmls is not None else XMLS)
    hist = json.load(open(os.path.join(SAMPLES, "history.json"), encoding="utf-8"))
    # ★ 告警必须一起传下去：之前这里丢掉了 warns，导致「重复用例」这条反向对照
    #   在报告里查不到告警而假红。丢警告等于丢证据。
    return M.build(rows, xml, hist, warnings=warns), xml


def ac1(rep, xml):
    # 每份 XML 单独解析出的 testcase 条数
    per = {}
    for p in XMLS:
        one, _s, _t, _w = J.parse_file(p)
        per[os.path.basename(p)] = len(one)
    check(per == WANT_XML_PER_FILE, "AC1", "三份 JUnit XML 各自解析出的用例数",
          "实测=%s 期望=%s 合计=%d" % (per, WANT_XML_PER_FILE, sum(per.values())))
    check(sum(per.values()) == WANT_XML, "AC1", "三份 XML 合计条数",
          "实测=%d 期望=%d" % (sum(per.values()), WANT_XML))

    check(rep.xml_distinct == WANT_XML, "AC1", "合并去重后 XML 用例数",
          "实测=%d 期望=%d（去重前 %d）" % (rep.xml_distinct, WANT_XML, sum(per.values())))
    check(rep.total == WANT_TOTAL, "AC1", "报告用例总数（清单 ∪ XML）",
          "实测=%d 期望=%d" % (rep.total, WANT_TOTAL))

    tot = sum(g.total for g in rep.groups)
    xt = sum(g.xml_total for g in rep.groups)
    check(tot == rep.total, "AC1", "各组用例数之和 == 报告总数",
          "各组之和=%d 报告总数=%d" % (tot, rep.total))
    check(xt == rep.xml_distinct, "AC1", "各组来自 XML 的用例数之和 == XML 合计",
          "各组之和=%d XML合计=%d" % (xt, rep.xml_distinct))

    # 每组四个分项之和必须等于该组用例数（防漏计/重计）
    bad = []
    for g in rep.groups:
        s = (g.passed + g.count(M.ST_FAIL) + g.count(M.ST_SKIP)
             + g.count(M.ST_NOTRUN) + g.count(M.ST_QUAR))
        if s != g.total:
            bad.append("%s(%d!=%d)" % (g.name, s, g.total))
    check(not bad, "AC1", "每组「通过+失败+跳过+未执行+已隔离」之和 == 该组用例数",
          "不成立的组=%s" % (bad or "无"))

    # 逐组硬编码比对
    got = {g.name: (g.total, g.denom, g.passed, g.rate_text) for g in rep.groups}
    check(got == WANT, "AC1", "七个分组的用例数/执行数/通过数/通过率逐组相符",
          "实测=%s" % json.dumps(got, ensure_ascii=False, sort_keys=True))

    # 反向对照①：同一份 XML 传两次，去重后条数不变
    dup_rep, _ = _load(XMLS + [XMLS[0]])
    check(dup_rep.xml_distinct == WANT_XML and dup_rep.total == WANT_TOTAL
          and any("重复" in w for w in dup_rep.warnings),
          "AC1", "反向对照：同一份 XML 传两次，去重后仍是 %d 条并给出告警" % WANT_XML,
          "xml=%d total=%d 告警数=%d" % (dup_rep.xml_distinct, dup_rep.total,
                                       len(dup_rep.warnings)))
    # 反向对照②：少传一份 XML，合计必须真的变小（证明等式不是恒真）
    fewer, _ = _load(XMLS[:2])
    check(fewer.xml_distinct == 19 and fewer.xml_distinct != WANT_XML,
          "AC1", "反向对照：少传 mini.xml 后 XML 合计降为 19（等式有判别力）",
          "实测=%d（完整时应为 %d）" % (fewer.xml_distinct, WANT_XML))


def ac2(rep):
    # ① 口径集合：未执行/已隔离不在分母，跳过在分母
    check(set(M.COUNTED) == {"通过", "失败", "跳过"}, "AC2", "计入通过率的状态集合",
          "实测=%s（未执行与已隔离不在其中，跳过在其中）" % sorted(M.COUNTED))

    # ② 四个组的硬数字 + 反事实分母对照
    g = {x.name: x for x in rep.groups}
    actual = {}
    counter = {}
    for name in ("会员数据", "SOP", "小程序回流"):
        gg = g[name]
        actual[name] = gg.rate_text
        # 反事实：若把「未执行 + 已隔离」也算进分母
        counter[name] = M.pct_text(gg.passed, gg.total)
    check(actual["会员数据"] == "75.0%" and counter["会员数据"] == "60.0%"
          and actual["会员数据"] != counter["会员数据"],
          "AC2", "会员数据：未执行(MD-005)不计入 → 3/4=75.0%；计入会变 3/5=60.0%",
          "实际=%s 反事实=%s 分母 4 vs 5" % (actual["会员数据"], counter["会员数据"]))
    check(actual["SOP"] == "100.0%" and counter["SOP"] == "75.0%"
          and actual["SOP"] != counter["SOP"],
          "AC2", "SOP：已隔离(SP-004，XML 里本是「通过」)不计入 → 3/3=100.0%；计入会变 3/4",
          "实际=%s 反事实=%s" % (actual["SOP"], counter["SOP"]))
    check(actual["小程序回流"] == "50.0%" and counter["小程序回流"] == "33.3%",
          "AC2", "小程序回流：已隔离且未跑过的 MB-003 不计入 → 1/2=50.0%",
          "实际=%s 反事实(计进分母)=%s" % (actual["小程序回流"], counter["小程序回流"]))

    # ③ 跳过必须仍在分母（与「未执行」区分开）
    ct = g["契约"]
    check(ct.denom == 3 and ct.passed == 2 and ct.rate_text == "66.7%",
          "AC2", "契约：跳过的 CT-003 计入分母 → 2/3=66.7%（若排除会是 2/2=100.0%）",
          "分母=%d 通过=%d 实际=%s 排除跳过会是=%s"
          % (ct.denom, ct.passed, ct.rate_text, M.pct_text(ct.passed, 2)))

    # ④ 空分母不是 0% 也不是 100%
    rows = [{"case_id": "Z-1", "name": "z", "group": "契约", "quarantined": True}]
    empty = M.build(rows, {}, {})
    eg = [x for x in empty.groups if x.name == "契约"][0]
    check(eg.denom == 0 and eg.rate_text == "—" and eg.all_pass is False,
          "AC2", "边界：整组都是已隔离时通过率显示「—」，不算全部通过",
          "分母=%d 显示=%s all_pass=%s" % (eg.denom, eg.rate_text, eg.all_pass))

    # ⑤ 取整判别力：6.3% 而不是 6.2%（银行家舍入会得 6.2）
    check(M.pct_text(1, 16) == "6.3%" and M.pct_text(2, 3) == "66.7%",
          "AC2", "取整用 half-up：1/16=6.3%（不是 6.2%）、2/3=66.7%",
          "实测 1/16=%s 2/3=%s" % (M.pct_text(1, 16), M.pct_text(2, 3)))

    # ⑥ 单元测试必须真跑通（AC 原文点名「单元测试断言」）
    r = subprocess.run([sys.executable, "-m", "pytest", "tests/test_model.py",
                        "-v", "--no-header", "-p", "no:cacheprovider", "-o", "addopts="],
                       cwd=ROOT, env=ENV, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300,
                       creationflags=0x08000000 if os.name == "nt" else 0)
    npass = len(re.findall(r"\bPASSED\b", r.stdout or ""))
    check(r.returncode == 0 and npass >= 30, "AC2", "tests/test_model.py 口径单测通过",
          "%d passed (rc=%d) ｜ 用例含 test_counted_set_* / test_status_precedence / "
          "test_pct_text" % (npass, r.returncode))


def ac3(rep):
    global _skip
    # 互斥检查放最前：两个开关同时给 + 有浏览器，会在 --no-browser 分支里被静默跳过，
    # 看起来「跑过了」，实际严格模式没生效。冲突必须显式报错。
    if "--no-browser" in sys.argv and ("--require-browser" in sys.argv
                                       or os.environ.get("SHOT_REQUIRE") == "1"):
        check(False, "AC3", "断网渲染开关互斥",
              "FAIL：--no-browser 与 --require-browser 同时给出，前者是主动不跑、后者要求必须真跑")
        return
    if "--no-browser" in sys.argv or os.environ.get("SHOT_SKIP") == "1":
        # 变异测试为了提速会关掉浏览器。★这里必须记 SKIP 而不是通过：
        # 把「没跑」记成「通过」会让变异测试变成假绿（板上 #2809 实测教训）。
        _skip += 1
        LINES.append("[SKIP] [AC3] 断网渲染（--no-browser）：未真跑，不计入通过")
        return
    import shot as SH
    html = os.path.join(OUT, "report.html")
    shot_png = os.path.join(ROOT, "docs", "shots", "report_offline.png")
    res = SH.check(html, shot_png)
    if res["ok"] is None:
        # ★ 缺浏览器时默认记 SKIP（未真跑，不计入通过）；--require-browser 则判 FAIL。
        #   交付方自验应该用严格模式，买家复跑用默认模式。
        #   注意与 --no-browser 互斥：--no-browser 是「主动不跑」，这里必须判 FAIL，
        #   否则「主动跳过」会被严格模式误报成「环境缺依赖」。
        if "--require-browser" in sys.argv or os.environ.get("SHOT_REQUIRE") == "1":
            check(False, "AC3", "Chromium 断网渲染",
                  "FAIL（--require-browser）：未真跑。%s" % res.get("reason"))
        else:
            _skip += 1
            LINES.append("[SKIP] [AC3] 断网渲染（环境缺浏览器）：未真跑，不计入通过；"
                         "要强制真跑用 --require-browser ｜ %s" % res.get("reason"))
        return
    f = res["facts"]
    check(f.get("body_bg") == SH.WANT_BODY_BG, "AC3", "断网打开后内联样式生效（body 背景色）",
          "实测=%s 期望=%s" % (f.get("body_bg"), SH.WANT_BODY_BG))
    check(f.get("pass_bg") == SH.WANT_PASS_BG, "AC3", "状态胶囊样式生效（.st-pass 背景色）",
          "实测=%s 期望=%s" % (f.get("pass_bg"), SH.WANT_PASS_BG))
    check(f.get("badges") == SH.WANT_BADGE_COUNT, "AC3", "页面上状态胶囊个数 == 用例数",
          "实测=%s 期望=%d" % (f.get("badges"), SH.WANT_BADGE_COUNT))
    check(not f.get("external_requests"), "AC3", "断网渲染期间没有任何外部请求",
          "请求总数=%s 外部=%s" % (f.get("requests"), f.get("external_requests") or "无"))
    links = f.get("links") or []
    missing = [lk for lk in links
               if not os.path.exists(os.path.join(OUT, lk.replace("/", os.sep)))]
    check(bool(links) and not missing, "AC3", "页面里每个链接都指向真实存在的文件",
          "链接 %d 个，全部命中（示例=%s）断链=%s" % (len(links), links[:2], missing or "无"))
    check(f.get("neg_style_applied") is False, "AC3",
          "反向对照：引用外链 CSS 的坏页面断网后拿不到期望背景色（判据有判别力）",
          "坏页面背景=%s（≠%s）" % (f.get("neg_body_bg"), SH.WANT_BODY_BG))
    check((f.get("shot_bytes") or 0) > 8000, "AC3", "已附断网截图",
          "docs/shots/report_offline.png %d 字节" % (f.get("shot_bytes") or 0))


def ac4(rep):
    raw = open(os.path.join(OUT, "report.csv"), encoding="utf-8").read()
    rows = list(csv.reader(io.StringIO(raw)))
    check(rows[0] == ["case_id", "闭环", "状态", "耗时", "最近一次运行时间"],
          "AC4", "CSV 表头逐字为 5 列", "实测=%s" % rows[0])
    check(len(rows[0]) == 5 and all(len(r) == 5 for r in rows),
          "AC4", "CSV 每行列数都等于 5",
          "行数=%d 列数分布=%s" % (len(rows), sorted({len(r) for r in rows})))
    check(len(rows) == 26, "AC4", "CSV 行数 = 1 表头 + 25 用例", "实测=%d" % len(rows))
    d = {r[0]: r for r in rows[1:]}
    check(d["MD-001"] == ["MD-001", "会员数据", "通过", "1.24s", "2026-12-21T08:10:00+08:00"],
          "AC4", "逐行字面量：MD-001", "实测=%s" % d["MD-001"])
    check(d["MD-005"] == ["MD-005", "会员数据", "未执行", "—", ""],
          "AC4", "逐行字面量：未执行的 MD-005 无耗时、无最近运行时间", "实测=%s" % d["MD-005"])
    check(d["SP-004"] == ["SP-004", "SOP", "已隔离", "0.93s", "2026-12-21T08:24:00+08:00"],
          "AC4", "逐行字面量：已隔离的 SP-004 保留它跑过的时间", "实测=%s" % d["SP-004"])
    sts = {r[2] for r in rows[1:]}
    check(sts == {"通过", "失败", "跳过", "未执行", "已隔离"}, "AC4", "状态取值集合",
          "实测=%s" % sorted(sts))
    # ★ detail 必须给实测值：写成固定的「CR 字节数=0」时，注入成 CRLF 后
    #   日志里仍显示 0，读的人无法从日志判断到底是几处 CR（板上「detail 必须是
    #   逐对象实测值」那条）。改成先算再打印。
    _cr = open(os.path.join(OUT, "report.csv"), "rb").read().count(b"\r")
    check(_cr == 0,
          "AC4", "CSV 为纯 LF（无 CR，Linux 侧校验和才不会失配）", "CR 字节数=%d" % _cr)


def scope(rep):
    """工单【交付物】那一行逐项，以及 README 覆盖度。这些不是 AC，但缺一项交付就是残的。"""
    must = [("e2e/tools/report.py", 3000, "report.py（工单点名路径）"),
            ("samples/cases.csv", 300, "样例输入：用例清单"),
            ("samples/junit_api.xml", 800, "样例输入：api JUnit XML"),
            ("samples/junit_web.xml", 600, "样例输入：web JUnit XML"),
            ("samples/junit_mini.xml", 500, "样例输入：mini JUnit XML"),
            ("samples/history.json", 2000, "样例输入：最近运行历史"),
            ("out/report.html", 8000, "样例输出：HTML 报告"),
            ("out/report.md", 500, "样例输出：Markdown 摘要"),
            ("out/report.csv", 500, "样例输出：CSV 附件"),
            ("tests/test_model.py", 2000, "单元测试：口径"),
            ("tests/test_render.py", 2000, "单元测试：渲染"),
            ("tests/test_report_e2e.py", 2000, "单元测试：端到端"),
            ("README.md", 2000, "README")]
    miss = []
    for rel, floor, desc in must:
        fp = os.path.join(ROOT, rel.replace("/", os.sep))
        if not os.path.exists(fp) or os.path.getsize(fp) < floor:
            miss.append(rel)
    check(not miss, "范围", "工单【交付物】逐项存在且非空（13 项，均过最小字节门槛）",
          "缺=%s" % (miss or "无"))

    readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    keys = ["运行", "测试", "通过率", "未执行", "已隔离", "CSV", "离线"]
    hit = {k: (k in readme) for k in keys}
    check(all(hit.values()), "范围", "README 覆盖运行/测试/口径/离线等关键节",
          "逐项命中=%s" % hit)

    # ★ -m "not nested_verify"：tests/test_skip_semantics.py 会再调本脚本，
    #   不排除就无限递归（实测刷出 40+ 进程）。这是自己踩出来的坑。
    r = subprocess.run([sys.executable, "-m", "pytest", "tests", "-v", "--no-header",
                        "-p", "no:cacheprovider", "-o", "addopts=",
                        "-m", "not nested_verify"],
                       cwd=ROOT, env=ENV, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600,
                       creationflags=0x08000000 if os.name == "nt" else 0)
    npass = len(re.findall(r"\bPASSED\b", r.stdout or ""))
    check(r.returncode == 0 and npass >= 50, "范围", "pytest 全套通过",
          "%d passed (rc=%d)" % (npass, r.returncode))

    # 报告产物必须是当前代码跑出来的（防「改了代码没重新生成」）
    newest_code = max(os.path.getmtime(os.path.join(ROOT, "e2e", "tools", f))
                      for f in os.listdir(os.path.join(ROOT, "e2e", "tools"))
                      if f.endswith(".py"))
    got = os.path.getmtime(os.path.join(OUT, "report.html"))
    check(got >= newest_code, "范围", "out/ 产物不早于生成它的代码",
          "report.html 比最新代码新 %.1f 秒" % (got - newest_code))


def main():
    if not os.path.exists(os.path.join(OUT, "report.html")):
        RP.build_report(os.path.join(SAMPLES, "cases.csv"), XMLS,
                        os.path.join(SAMPLES, "history.json"), OUT,
                        R.DEFAULT_AS_OF, os.path.join(SAMPLES, "artifacts"))
    rep, xml = _load()
    ac1(rep, xml)
    ac2(rep)
    ac3(rep)
    ac4(rep)
    scope(rep)
    for ln in LINES:
        print(ln)
    s = "SUMMARY %d/%d PASS" % (_ok, _ok + _fail)
    if _skip:
        s += " | SKIP %d（未真跑，不计入通过）" % _skip
    print(s)
    return 0 if _fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
