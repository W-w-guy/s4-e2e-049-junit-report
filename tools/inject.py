# -*- coding: utf-8 -*-
"""注入测试：往【交付物本身】注入缺陷，校验链必须不放过。

与变异测试的分工：
  · mutate 改引擎代码 → 必须重跑 report.py 让产物跟上，再看断言会不会红；
  · inject 改的就是产物（out/*.html/csv、samples/*、README）→ **绝不能重跑生成**，
    否则注入会被正确内容覆盖，全部 MISSED，看起来像断言太弱。
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
COPY = ["e2e", "samples", "tests", "tools", "kitlib", "pytest.ini", "README.md", "out"]
IGNORE = shutil.ignore_patterns("__pycache__", ".git", "dist", "report", "_pgdata*", "_pgsock*")

# (编号, 说明, 注入函数) —— 每个函数接收 work 根目录
def _read(p):
    return open(p, encoding="utf-8").read()


def _write(p, s):
    open(p, "w", encoding="utf-8", newline="\n").write(s)


def inj_csv_extra_column(w):
    p = os.path.join(w, "out", "report.csv")
    lines = _read(p).splitlines()
    _write(p, "\n".join(l + ",EXTRA" for l in lines) + "\n")


def inj_csv_header_rename(w):
    p = os.path.join(w, "out", "report.csv")
    _write(p, _read(p).replace("最近一次运行时间", "最新一次运行时间"))


def inj_csv_notrun_duration(w):
    p = os.path.join(w, "out", "report.csv")
    _write(p, _read(p).replace("MD-005,会员数据,未执行,—,", "MD-005,会员数据,未执行,0.00s,"))


def inj_csv_quarantine_as_skip(w):
    p = os.path.join(w, "out", "report.csv")
    _write(p, _read(p).replace(",已隔离,", ",跳过,"))


def inj_html_external_link(w):
    p = os.path.join(w, "out", "report.html")
    _write(p, _read(p).replace(
        "<style>", '<link rel="stylesheet" href="https://cdn.example.com/a.css"><style>', 1))


def inj_html_drop_style(w):
    p = os.path.join(w, "out", "report.html")
    t = _read(p)
    t = re.sub(r"<style>.*?</style>", "", t, count=1, flags=re.S)
    _write(p, t)


def inj_html_drop_body_bg(w):
    """只删掉 body 的背景色声明：.st-pass 仍正确，只有 body 断言抓得住。"""
    p = os.path.join(w, "out", "report.html")
    _write(p, _read(p).replace("background:#f6f8fa", "background:#ffffff", 1))


def inj_html_drop_one_badge(w):
    p = os.path.join(w, "out", "report.html")
    t = _read(p)
    t = t.replace('<span class="st st-pass">通过</span>', "", 1)
    _write(p, t)


def inj_html_broken_trace_link(w):
    p = os.path.join(w, "out", "report.html")
    _write(p, _read(p).replace('href="traces/MD-003.txt"', 'href="traces/NOT-EXIST.txt"'))


def inj_csv_group_of_case(w):
    p = os.path.join(w, "samples", "cases.csv")
    _write(p, _read(p).replace("MD-005,会员数据导出,会员数据,0,", "MD-005,会员数据导出,SOP,0,"))


def inj_xml_drop_case(w):
    p = os.path.join(w, "samples", "junit_api.xml")
    t = _read(p)
    t = re.sub(r'\s*<testcase[^>]*name="MD-004".*?</testcase>', "", t, count=1, flags=re.S)
    _write(p, t)


def inj_csv_unquarantine(w):
    p = os.path.join(w, "samples", "cases.csv")
    _write(p, _read(p).replace("SP-004,SOP 全文检索,SOP,1,", "SP-004,SOP 全文检索,SOP,0,"))


def inj_csv_crlf_bytes(w):
    """★ 字节级注入：把 report.csv 的 LF 换成 CRLF。

    为什么必须字节级：Python 的 universal newlines 会把 \r\n 归一成 \n，
    文本模式读进来再写回去永远变不回 CR——于是「CSV 为纯 LF」这条断言
    在文本层注入下恒为真，等于没验（板上 #2335/#2439 两次踩过）。
    verify 里那条用 open(...,"rb").read().count(b"\r") 判，所以这条注入抓得住。
    """
    p = os.path.join(w, "out", "report.csv")
    b = open(p, "rb").read()
    open(p, "wb").write(b.replace(b"\n", b"\r\n"))


def inj_readme_drop_keyword(w):
    p = os.path.join(w, "README.md")
    _write(p, _read(p).replace("未执行", "没跑"))


INJECTIONS = [
    ("I01", "CSV 每行多一列（6 列）", inj_csv_extra_column),
    ("I02", "CSV 表头最后列改名", inj_csv_header_rename),
    ("I03", "未执行行填了耗时 0.00s", inj_csv_notrun_duration),
    ("I04", "已隔离被写成跳过", inj_csv_quarantine_as_skip),
    ("I05", "HTML 注入外部样式表", inj_html_external_link),
    ("I06", "HTML 删掉整个 <style>", inj_html_drop_style),
    ("I07", "HTML 只改 body 背景色", inj_html_drop_body_bg),
    ("I08", "HTML 少渲染一个状态胶囊", inj_html_drop_one_badge),
    ("I09", "HTML trace 链接指向不存在的文件", inj_html_broken_trace_link),
    ("I10", "清单里把一条用例挪到别的分组", inj_csv_group_of_case),
    ("I11", "XML 里删掉一条用例", inj_xml_drop_case),
    ("I12", "清单里取消一条用例的隔离标记", inj_csv_unquarantine),
    ("I13", "README 删掉「未执行」关键词", inj_readme_drop_keyword),
    ("I14", "CSV 换成 CRLF（字节级，验「纯 LF」断言不是恒真）", inj_csv_crlf_bytes),
]


def tree_hash(root):
    h = {}
    for r, ds, fs in os.walk(root):
        ds[:] = [x for x in ds if x not in ("__pycache__", ".git", "dist") and not x.startswith("_pg")]
        for f in fs:
            if f.startswith("_") and f not in ("__init__.py", "__main__.py"):
                continue
            p = os.path.join(r, f)
            h[os.path.relpath(p, root)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return h


def run(cmd, cwd):
    r = subprocess.run(cmd, cwd=cwd, env=ENV, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=900,
                       creationflags=0x08000000 if os.name == "nt" else 0)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def check_verify(cwd):
    """注入只跑 verify（带浏览器）：AC3 的样式/链接断言必须真跑，不能 SKIP。"""
    rc, out = run([sys.executable, "tools/verify.py"], cwd)
    fails = [l for l in out.splitlines() if l.startswith("[FAIL]")]
    return (rc != 0 or bool(fails)), fails, rc


def _clean(path):
    for r, ds, fs in os.walk(path, topdown=False):
        for f in fs:
            try:
                os.remove(os.path.join(r, f))
            except OSError:
                pass
        for x in ds:
            try:
                os.rmdir(os.path.join(r, x))
            except OSError:
                pass
    try:
        os.rmdir(path)
    except OSError:
        pass


def main():
    before = tree_hash(ROOT)
    tmp = tempfile.mkdtemp(prefix="inj2846_")
    work = os.path.join(tmp, "pkg")
    os.makedirs(work, exist_ok=True)
    for name in COPY:
        s = os.path.join(ROOT, name)
        if os.path.isdir(s):
            shutil.copytree(s, os.path.join(work, name), ignore=IGNORE)
        else:
            shutil.copy2(s, os.path.join(work, name))

    good, fails0, rc0 = check_verify(work)
    print("原件基线：%s（verify rc=%d，FAIL=%d）"
          % ("全绿" if not good else "不绿", rc0, len(fails0)))
    if good:
        print("[ABORT] 原件不绿，注入测试没有意义。先修原件。")
        return 3

    caught, missed = 0, []
    print("\n" + "=" * 78)
    print("下面每个 CAUGHT 都是【故意把交付物改坏后校验链报了红】，这是它该有的样子。")
    print("要看的是最后的 MISSED 是否为 0。")
    print("=" * 78)
    invalid = []
    for iid, desc, fn in INJECTIONS:
        for name in COPY:                      # 每轮从原件重新铺一份干净副本
            s = os.path.join(ROOT, name)
            dst = os.path.join(work, name)
            if os.path.isdir(dst):
                _clean(dst)
            elif os.path.exists(dst):
                os.remove(dst)
            if os.path.isdir(s):
                shutil.copytree(s, dst, ignore=IGNORE)
            else:
                shutil.copy2(s, dst)
        clean = tree_hash(work)            # 干净副本 hash，用于判「注入到底有没有生效」
        fn(work)
        if tree_hash(work) == clean:
            # 注入没改到任何字节：这条防线其实没被验证过。
            # 与「抓到」「没抓到」都不同，必须单独计数（板上 #1932：锚点没命中
            # 会被误记成 MISSED，看起来像断言弱，实际是注入失效）。
            invalid.append((iid, desc))
            print("  [INVALID] %s %s -> 注入后文件字节没变（注入本身失效，不是断言问题）"
                  % (iid, desc))
            continue
        bad, fails, rc = check_verify(work)
        if bad:
            caught += 1
            print("  [CAUGHT] %s %s -> verify rc=%d，%d 条 FAIL；首个=%s"
                  % (iid, desc, rc, len(fails), (fails[0][:100] if fails else "rc 非零")))
        else:
            missed.append((iid, desc))
            print("  [MISSED] %s %s -> 注入后校验链仍然全绿" % (iid, desc))

    after = tree_hash(ROOT)
    if before != after:
        diff = sorted(set(before) ^ set(after))[:5]
        print("\n[FAIL] 交付树被改动：%s" % diff)
        return 4

    print("\n" + "=" * 78)
    print("INJECT SUMMARY  抓到 %d/%d，未抓 %d，失效 %d"
          % (caught, len(INJECTIONS), len(missed), len(invalid)))
    for iid, desc in missed:
        print("  MISSED %s %s" % (iid, desc))
    for iid, desc in invalid:
        print("  INVALID %s %s（注入未生效）" % (iid, desc))
    print("交付树只读校验：源文件 sha256 前后一致")
    _clean(tmp)
    return 0 if (not missed and not invalid and caught == len(INJECTIONS)) else 1


if __name__ == "__main__":
    sys.exit(main())
