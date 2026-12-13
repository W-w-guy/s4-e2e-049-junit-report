# -*- coding: utf-8 -*-
"""AC3 的证据来源：用真实 Chromium 在【断网】状态下打开报告并检查样式与链接。

工单 AC3 原文：「HTML 在断网状态下打开，样式与链接正常（附截图）」

三件事必须同时成立：
  1) 断网（context offline + 拦截一切非 file:// 请求），页面仍能渲染；
  2) 样式真的生效——读 getComputedStyle，而不是看 HTML 里有没有 <style> 字样；
  3) 每个链接都指向 outdir 内真实存在的文件（断链会让买家点开是 404）。
另外附一条【反向对照】：故意造一份引用外部 CSS 的页面，断网打开时背景色必然
不是期望值——用来证明第 2 条断言不是恒真。
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

WANT_BODY_BG = "rgb(246, 248, 250)"     # 内联 CSS 的 body background:#f6f8fa
WANT_PASS_BG = "rgb(218, 251, 225)"     # .st-pass background:#dafbe1
WANT_BADGE_COUNT = 25                   # 25 条用例各一个状态胶囊


def _file_url(path):
    return "file:///" + os.path.abspath(path).replace("\\", "/").lstrip("/")


def check(report_html, shot_path="", want_shot=True):
    """返回 dict：{ok, errors[], facts{}}。没装浏览器时 ok=None（未跑，不算通过）。"""
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:                                  # pragma: no cover
        return {"ok": None, "reason": "playwright 不可用：%s" % e, "errors": [], "facts": {}}

    errors, facts = [], {}
    outdir = os.path.dirname(os.path.abspath(report_html))
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
            ctx = browser.new_context(viewport={"width": 1280, "height": 900},
                                      offline=True)
            reqs, failed = [], []
            ctx.on("request", lambda r: reqs.append(r.url))
            ctx.on("requestfailed", lambda r: failed.append(r.url))
            # 双保险：即使 offline 没生效，也把一切非 file:// 的请求全部 abort
            ctx.route("**/*", lambda route: route.abort()
                      if not route.request.url.startswith(("file://", "data:"))
                      else route.continue_())

            page = ctx.new_page()
            page.goto(_file_url(report_html), wait_until="load")
            facts["title"] = page.title()
            facts["body_bg"] = page.eval_on_selector("body", "e => getComputedStyle(e).backgroundColor")
            facts["pass_bg"] = page.eval_on_selector(
                ".st-pass", "e => getComputedStyle(e).backgroundColor")
            facts["badges"] = page.eval_on_selector_all(".st", "els => els.length")
            facts["h2"] = page.eval_on_selector_all("h2", "els => els.length")
            facts["links"] = page.eval_on_selector_all(
                "a[href]", "els => els.map(e => e.getAttribute('href'))")

            if facts["body_bg"] != WANT_BODY_BG:
                errors.append("body 背景色 %s != 期望 %s（内联样式没生效）"
                              % (facts["body_bg"], WANT_BODY_BG))
            if facts["pass_bg"] != WANT_PASS_BG:
                errors.append("通过胶囊背景色 %s != 期望 %s" % (facts["pass_bg"], WANT_PASS_BG))
            if facts["badges"] != WANT_BADGE_COUNT:
                errors.append("状态胶囊 %d 个 != 期望 %d 个" % (facts["badges"], WANT_BADGE_COUNT))

            for lk in facts["links"]:
                if lk.startswith(("http:", "https:", "//")):
                    errors.append("报告里存在外部链接：%s" % lk)
                    continue
                if not os.path.exists(os.path.join(outdir, lk.replace("/", os.sep))):
                    errors.append("断链：%s" % lk)

            ext = [u for u in reqs if not u.startswith(("file://", "data:"))]
            facts["requests"] = len(reqs)
            facts["external_requests"] = ext
            if ext:
                errors.append("断网后仍向外发起了 %d 个请求：%s" % (len(ext), ext[:3]))

            # ---- 反向对照：外部样式表在断网下必然加载失败，样式也就不会生效 ----
            neg = os.path.join(outdir, "_neg_external.html")
            with open(neg, "w", encoding="utf-8", newline="\n") as f:
                f.write('<!DOCTYPE html><html><head><meta charset="utf-8">'
                        '<link rel="stylesheet" href="https://example.invalid/x.css">'
                        '</head><body><p>neg</p></body></html>')
            page2 = ctx.new_page()
            page2.goto(_file_url(neg), wait_until="load")
            facts["neg_body_bg"] = page2.eval_on_selector(
                "body", "e => getComputedStyle(e).backgroundColor")
            facts["neg_style_applied"] = (facts["neg_body_bg"] == WANT_BODY_BG)
            if facts["neg_style_applied"]:
                # 若这份坏页面的背景也等于期望值，说明这条判据没有判别力
                errors.append("反向对照失效：外链 CSS 页面竟也得到期望背景色，断言无判别力")
            os.remove(neg)

            if want_shot and shot_path:
                os.makedirs(os.path.dirname(os.path.abspath(shot_path)), exist_ok=True)
                page.screenshot(path=shot_path, full_page=True)
                facts["shot_bytes"] = os.path.getsize(shot_path)
                if facts["shot_bytes"] < 8000:
                    errors.append("截图只有 %d 字节，页面多半没渲染出来" % facts["shot_bytes"])
            browser.close()
    except Exception as e:
        return {"ok": None, "reason": "浏览器启动/渲染失败：%s: %s" % (type(e).__name__, e),
                "errors": [], "facts": facts}
    return {"ok": not errors, "errors": errors, "facts": facts}


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    html = argv[0] if argv else os.path.join(ROOT, "out", "report.html")
    shot = os.path.join(ROOT, "docs", "shots", "report_offline.png")
    res = check(html, shot)
    if res["ok"] is None:
        print("[SKIP] %s" % res.get("reason"))
        return 4
    for k, v in sorted(res["facts"].items()):
        print("  %-22s %s" % (k, str(v)[:120]))
    for e in res["errors"]:
        print("  [FAIL] %s" % e)
    print("SHOT %s" % ("PASS" if res["ok"] else "FAIL"))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
