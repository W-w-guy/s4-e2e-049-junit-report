# -*- coding: utf-8 -*-
"""e2e/tools/report.py —— 合并 api / web / mini 三份 JUnit XML 与用例清单 CSV，
生成单文件 HTML 报告、Markdown 摘要与 CSV 附件。

用法（两种入口都支持）：
    python e2e/tools/report.py --cases samples/cases.csv \
        --xml samples/junit_api.xml --xml samples/junit_web.xml --xml samples/junit_mini.xml \
        --history samples/history.json --outdir out
    python -m e2e.tools.report ...（参数相同）

产物（全部落在 --outdir 下，自包含、可离线打开）：
    report.html  report.md  report.csv  traces/<case>.txt  shots/<name>
"""
import argparse
import json
import os
import shutil
import sys

# 两种入口都要能跑：直接执行时 sys.path 是脚本所在目录（e2e/tools），
# 找不到顶层包 e2e；-m 时 sys.path 是仓库根。按文件位置回推仓库根。
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
for _p in (_ROOT,):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from e2e.tools import junit as J          # noqa: E402
from e2e.tools import model as M          # noqa: E402
from e2e.tools import render as R         # noqa: E402

RC_OK, RC_DATA, RC_USAGE = 0, 2, 3


def _w(path, text):
    """一律 LF 换行：Windows 默认 CRLF 会让买家在 Linux clone 后校验和失配。"""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def build_report(cases_csv, xmls, history_json, outdir, as_of, assets_dir=None):
    """纯函数式入口，便于单元测试直接调用。返回 dict（不含任何随机/时钟量）。"""
    if assets_dir is None:
        assets_dir = os.path.join(os.path.dirname(os.path.abspath(cases_csv)), "artifacts")
    rows = M.load_cases(cases_csv)
    if not rows:
        raise ValueError("用例清单 %s 里没有任何 case_id" % cases_csv)
    xml_cases, w1 = J.merge(xmls)
    history = {}
    if history_json and os.path.exists(history_json):
        with open(history_json, encoding="utf-8") as f:
            history = json.load(f)
    rep = M.build(rows, xml_cases, history, warnings=w1)

    os.makedirs(outdir, exist_ok=True)
    os.makedirs(os.path.join(outdir, "traces"), exist_ok=True)
    os.makedirs(os.path.join(outdir, "shots"), exist_ok=True)

    # 把 trace 文本落成文件、把截图复制进 outdir，使 HTML 的链接都是相对路径、
    # 整个 outdir 可单独打包给别人离线打开。
    for c in rep.cases:
        if c.trace:
            rel = "traces/%s.txt" % c.case_id
            _w(os.path.join(outdir, rel.replace("/", os.sep)), c.trace + "\n")
            c.trace = rel
        if c.screenshot:
            src = os.path.join(assets_dir, c.screenshot.replace("/", os.sep))
            if os.path.exists(src):
                name = os.path.basename(c.screenshot)
                shutil.copy2(src, os.path.join(outdir, "shots", name))
                c.screenshot = "shots/" + name
            else:
                # 链接指向不存在的文件比没有链接更糟：直接降级为无，并留告警
                rep.warnings.append("用例 %s 的截图 %s 不存在，已置空" % (c.case_id, c.screenshot))
                c.screenshot = ""

    _w(os.path.join(outdir, "report.html"), R.render_html(rep, as_of, xmls))
    _w(os.path.join(outdir, "report.md"), R.render_md(rep, as_of, xmls))
    _w(os.path.join(outdir, "report.csv"), R.render_csv(rep))
    return {
        "total": rep.total,
        "xml_distinct": rep.xml_distinct,
        "groups": [{"name": g.name, "total": g.total, "xml_total": g.xml_total,
                    "denom": g.denom, "passed": g.passed, "rate": g.rate_text,
                    "all_pass": g.all_pass} for g in rep.groups],
        "all_loops_pass": rep.all_loops_pass,
        "warnings": rep.warnings,
        "report": rep,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="联调测试报告汇总")
    ap.add_argument("--cases", required=True, help="用例清单 CSV")
    ap.add_argument("--xml", action="append", required=True, help="JUnit XML（可重复）")
    ap.add_argument("--history", default="", help="最近运行历史 JSON")
    ap.add_argument("--outdir", default="out")
    ap.add_argument("--as-of", dest="as_of", default=R.DEFAULT_AS_OF,
                    help="报告生成时刻（默认固定值，保证产物可复现）")
    ap.add_argument("--assets-dir", dest="assets_dir", default=None,
                    help="截图等素材的根目录，默认 <cases 所在目录>/artifacts")
    ap.add_argument("--json", default="", help="把汇总 JSON 另存到该路径（供自检读取）")
    a = ap.parse_args(argv)
    try:
        res = build_report(a.cases, a.xml, a.history, a.outdir, a.as_of, a.assets_dir)
    except J.ParseError as e:
        print("[ERROR] %s" % e, file=sys.stderr)
        return RC_DATA
    except (ValueError, OSError) as e:
        print("[ERROR] %s" % e, file=sys.stderr)
        return RC_DATA

    brief = {k: v for k, v in res.items() if k != "report"}
    if a.json:
        _w(a.json, json.dumps(brief, ensure_ascii=False, indent=2) + "\n")
    print("REPORT total=%d xml=%d all_loops_pass=%s warnings=%d -> %s"
          % (res["total"], res["xml_distinct"], res["all_loops_pass"],
             len(res["warnings"]), a.outdir))
    for g in res["groups"]:
        print("  %-6s 用例%2d 执行%2d 通过%2d 通过率 %s" %
              (g["name"], g["total"], g["denom"], g["passed"], g["rate"]))
    return RC_OK


if __name__ == "__main__":
    sys.exit(main())
