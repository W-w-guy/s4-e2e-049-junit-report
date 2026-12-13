# -*- coding: utf-8 -*-
"""渲染：单文件 HTML、Markdown 摘要、CSV 附件。

约束（工单原文）：
  · HTML 不依赖外部 CDN，可离线打开  → 全部内联 <style>，无 <script src>/<link href>
  · 每条用例显示 case_id、名称、状态、耗时、最近 10 次运行结果、trace 与截图链接
  · 每组显示通过率
  · CSV 作为验收报告附件，含 case_id、闭环、状态、耗时、最近一次运行时间 5 列
"""
import csv
import io
import os

from . import model as M

# 报告生成时刻：固定常量，保证同一份输入重跑得到逐字节相同的产物。
# 接入真实 CI 时由 --as-of 传入当时时刻，这里只作默认值。
DEFAULT_AS_OF = "2026-12-21T09:00:00+08:00"

CSS = """
*{box-sizing:border-box}
body{margin:0;padding:24px;font:14px/1.6 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif;
     color:#1f2328;background:#f6f8fa}
h1{font-size:20px;margin:0 0 4px}
h2{font-size:16px;margin:28px 0 8px;padding-bottom:6px;border-bottom:2px solid #d0d7de}
.meta{color:#656d76;font-size:12px;margin-bottom:16px}
.banner{padding:12px 16px;border-radius:6px;font-weight:600;margin:12px 0}
.banner.ok{background:#dafbe1;color:#1a7f37;border:1px solid #4ac26b}
.banner.bad{background:#ffebe9;color:#cf222e;border:1px solid #ff8182}
.banner ul{margin:6px 0 0 20px;font-weight:400}
.board{display:flex;flex-wrap:wrap;gap:10px;margin:12px 0}
.card{background:#fff;border:1px solid #d0d7de;border-radius:6px;padding:10px 14px;min-width:150px}
.card .n{font-size:12px;color:#656d76}
.card .v{font-size:20px;font-weight:700}
.card .v.ok{color:#1a7f37}.card .v.bad{color:#cf222e}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #d0d7de;border-radius:6px}
th,td{padding:6px 8px;text-align:left;border-bottom:1px solid #eaeef2;vertical-align:top}
th{background:#f6f8fa;font-size:12px;color:#656d76;font-weight:600;white-space:nowrap}
tr:last-child td{border-bottom:none}
code{font:12px/1.4 ui-monospace,Consolas,monospace;background:#f6f8fa;padding:1px 4px;border-radius:3px}
.st{display:inline-block;padding:1px 7px;border-radius:10px;font-size:12px;font-weight:600;white-space:nowrap}
.st-pass{background:#dafbe1;color:#1a7f37}
.st-fail{background:#ffebe9;color:#cf222e}
.st-skip{background:#fff8c5;color:#9a6700}
.st-notrun{background:#eaeef2;color:#656d76}
.st-quar{background:#fbefff;color:#8250df}
.hist{display:inline-flex;gap:2px}
.hist i{width:12px;height:12px;border-radius:2px;display:inline-block}
a{color:#0969da;text-decoration:none}a:hover{text-decoration:underline}
.muted{color:#8c959f}
.foot{margin-top:24px;color:#8c959f;font-size:12px}
"""

CLS = {M.ST_PASS: "st-pass", M.ST_FAIL: "st-fail", M.ST_SKIP: "st-skip",
       M.ST_NOTRUN: "st-notrun", M.ST_QUAR: "st-quar"}


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def fmt_sec(x):
    return "—" if x is None else "%.2fs" % x


def render_html(rep, as_of=DEFAULT_AS_OF, sources=()):
    ok = rep.all_loops_pass
    L = ['<!DOCTYPE html>', '<html lang="zh-CN"><head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width,initial-scale=1">',
         '<title>联调测试报告汇总</title>', '<style>%s</style>' % CSS, '</head><body>',
         '<h1>联调测试报告汇总</h1>',
         '<div class="meta">生成时刻 %s ｜ 用例 %d 条 ｜ 分组 %d 个 ｜ 来源 %d 份 JUnit XML</div>'
         % (esc(as_of), rep.total, len(rep.groups), len(sources))]

    if ok:
        L.append('<div class="banner ok">四条闭环 + 招商闭环：全部通过</div>')
    else:
        L.append('<div class="banner bad">四条闭环 + 招商闭环：未全部通过<ul>%s</ul></div>'
                 % "".join("<li>%s</li>" % esc(x) for x in rep.loop_summary()))

    # 顶部明细卡：每条闭环一张
    L.append('<div class="board">')
    for g in rep.loop_groups:
        cls = "ok" if g.all_pass else "bad"
        L.append('<div class="card"><div class="n">%s</div><div class="v %s">%s</div>'
                 '<div class="n">%d 条（执行 %d）</div></div>'
                 % (esc(g.name), cls, esc(g.rate_text), g.total, g.denom))
    L.append('</div>')

    L.append('<table><thead><tr><th>汇总</th><th>用例数</th><th>执行</th>'
             '<th>通过</th><th>失败</th><th>跳过</th><th>未执行</th><th>已隔离</th>'
             '<th>通过率</th></tr></thead><tbody>')
    for g in rep.groups:
        L.append('<tr><td><b>%s</b></td><td>%d</td><td>%d</td><td>%d</td><td>%d</td>'
                 '<td>%d</td><td>%d</td><td>%d</td><td><b>%s</b></td></tr>'
                 % (esc(g.name), g.total, g.denom, g.passed,
                    g.count(M.ST_FAIL), g.count(M.ST_SKIP),
                    g.count(M.ST_NOTRUN), g.count(M.ST_QUAR), esc(g.rate_text)))
    L.append('<tr><td><b>合计</b></td><td><b>%d</b></td><td>%d</td><td>%d</td><td>%d</td>'
             '<td>%d</td><td>%d</td><td>%d</td><td><b>%s</b></td></tr>'
             % (rep.total, sum(g.denom for g in rep.groups),
                sum(g.passed for g in rep.groups),
                sum(g.count(M.ST_FAIL) for g in rep.groups),
                sum(g.count(M.ST_SKIP) for g in rep.groups),
                sum(g.count(M.ST_NOTRUN) for g in rep.groups),
                sum(g.count(M.ST_QUAR) for g in rep.groups),
                esc(M.pct_text(sum(g.passed for g in rep.groups),
                               sum(g.denom for g in rep.groups)))))
    L.append('</tbody></table>')

    for g in rep.groups:
        L.append('<h2>%s ｜ 通过率 %s</h2>' % (esc(g.name), esc(g.rate_text)))
        L.append('<table><thead><tr><th>case_id</th><th>名称</th><th>状态</th>'
                 '<th>耗时</th><th>最近 %d 次</th><th>trace</th><th>截图</th>'
                 '</tr></thead><tbody>' % M.HISTORY_LIMIT)
        for c in g.cases:
            hist = "".join('<i class="%s" title="%s %s"></i>'
                           % (CLS.get(h["status"], "st-notrun"), esc(h.get("run", "")),
                              esc(h.get("status", "")))
                           for h in c.recent)
            trace = ('<a href="%s">trace</a>' % esc(c.trace)) if c.trace else '<span class="muted">—</span>'
            shot = ('<a href="%s">截图</a>' % esc(c.screenshot)) if c.screenshot else '<span class="muted">—</span>'
            L.append('<tr><td><code>%s</code></td><td>%s</td>'
                     '<td><span class="st %s">%s</span></td><td>%s</td>'
                     '<td><span class="hist">%s</span></td><td>%s</td><td>%s</td></tr>'
                     % (esc(c.case_id), esc(c.name), CLS.get(c.status, "st-notrun"),
                        esc(c.status), fmt_sec(c.seconds), hist, trace, shot))
        L.append('</tbody></table>')

    if rep.warnings:
        L.append('<h2>数据告警（%d）</h2><ul>%s</ul>'
                 % (len(rep.warnings), "".join("<li>%s</li>" % esc(w) for w in rep.warnings)))
    L.append('<div class="foot">本报告为单文件产物：样式全部内联，无任何外部脚本或样式引用，'
             '断网可直接打开。</div>')
    L.append('</body></html>')
    return "\n".join(L) + "\n"


def render_md(rep, as_of=DEFAULT_AS_OF, sources=()):
    L = ["# 联调测试报告汇总", "",
         "- 生成时刻：%s" % as_of,
         "- 用例：%d 条｜分组：%d 个｜来源：%d 份 JUnit XML" % (rep.total, len(rep.groups), len(sources)),
         "- 四条闭环 + 招商闭环：**%s**" % ("全部通过" if rep.all_loops_pass else "未全部通过"), ""]
    if not rep.all_loops_pass:
        L += ["> 未通过原因：", ""] + ["- %s" % x for x in rep.loop_summary()] + [""]
    L += ["## 分组通过率", "", "| 分组 | 用例数 | 执行 | 通过 | 失败 | 跳过 | 未执行 | 已隔离 | 通过率 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for g in rep.groups:
        L.append("| %s | %d | %d | %d | %d | %d | %d | %d | **%s** |"
                 % (g.name, g.total, g.denom, g.passed, g.count(M.ST_FAIL),
                    g.count(M.ST_SKIP), g.count(M.ST_NOTRUN), g.count(M.ST_QUAR), g.rate_text))
    L += ["", "> 通过率 = 通过 ÷（通过 + 失败 + 跳过）。**未执行与已隔离不计入分母**；",
          "> 跳过计入分母（它跑过但没通过），因此会拉低通过率。", ""]
    if rep.warnings:
        L += ["## 数据告警", ""] + ["- %s" % w for w in rep.warnings] + [""]
    return "\n".join(L)


CSV_HEADER = ["case_id", "闭环", "状态", "耗时", "最近一次运行时间"]


def render_csv(rep):
    """工单 AC4：导出 CSV 含 case_id、闭环、状态、耗时、最近一次运行时间 5 列。
    刻意固定 5 列——多一列就与验收报告附件的约定不符。"""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_HEADER)
    for g in rep.groups:
        for c in g.cases:
            w.writerow([c.case_id, c.group, c.status, fmt_sec(c.seconds), c.last_run_at])
    return buf.getvalue()
