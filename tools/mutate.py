# -*- coding: utf-8 -*-
"""变异测试：把口径改坏，断言必须变红。

每条变异都写成 (编号, 相对路径, 原文整行, 改后整行)，只改临时副本，交付树只读。
★ 必须先重跑 report.py 再跑 verify：out/ 里的 HTML/CSV 是生成物，
  改了引擎不重新生成，断言读到的还是旧产物，变异会安静通过。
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
COPY = ["e2e", "samples", "tests", "tools", "kitlib", "pytest.ini", "README.md"]
IGNORE = shutil.ignore_patterns("__pycache__", ".git", "dist", "report", "_pgdata*", "_pgsock*",
                                "out", "docs")

MUTATIONS = [
    ("M01", "e2e/tools/model.py",
     "COUNTED = (ST_PASS, ST_FAIL, ST_SKIP)",
     "COUNTED = (ST_PASS, ST_FAIL, ST_SKIP, ST_NOTRUN)"),
    ("M02", "e2e/tools/model.py",
     "COUNTED = (ST_PASS, ST_FAIL, ST_SKIP)",
     "COUNTED = (ST_PASS, ST_FAIL, ST_SKIP, ST_QUAR)"),
    ("M03", "e2e/tools/model.py",
     "QUARANTINE_WINS = True",
     "QUARANTINE_WINS = False"),
    ("M04", "e2e/tools/model.py",
     "COUNTED = (ST_PASS, ST_FAIL, ST_SKIP)",
     "COUNTED = (ST_PASS, ST_FAIL)"),
    ("M05", "e2e/tools/model.py",
     "    return (num * 2 + den) // (den * 2)",
     "    return round(num / den)"),
    ("M06", "e2e/tools/model.py",
     '        return "—"',
     '        return "0.0%"'),
    ("M07", "e2e/tools/model.py",
     "HISTORY_LIMIT = 10",
     "HISTORY_LIMIT = 5"),
    ("M08", "e2e/tools/model.py",
     "        return self.denom > 0 and self.passed == self.denom",
     "        return self.passed == self.denom"),
    ("M09", "e2e/tools/render.py",
     "            w.writerow([c.case_id, c.group, c.status, fmt_sec(c.seconds), c.last_run_at])",
     "            w.writerow([c.case_id, c.name, c.group, c.status, fmt_sec(c.seconds), c.last_run_at])"),
    ("M10", "e2e/tools/render.py",
     "         '<title>联调测试报告汇总</title>', '<style>%s</style>' % CSS, '</head><body>',",
     "         '<link rel=\"stylesheet\" href=\"https://cdn.example.com/x.css\">',"
     " '<style>%s</style>' % CSS, '</head><body>',"),
    ("M11", "e2e/tools/junit.py",
     '        return M.ST_FAIL\n    if tc.find("skipped") is not None:',
     '        return M.ST_SKIP\n    if tc.find("skipped") is not None:'),
    ("M12", "e2e/tools/model.py",
     'LOOP_GROUPS = ["会员数据", "SOP", "需求成交", "小程序回流", "招商闭环"]',
     'LOOP_GROUPS = ["会员数据", "SOP", "需求成交", "小程序回流"]'),
    ("M13", "e2e/tools/junit.py",
     "            merged[cid] = v",
     "            merged.setdefault(cid, v)"),
    ("M14", "e2e/tools/model.py",
     "PCT_DECIMALS = 1",
     "PCT_DECIMALS = 0"),
    ("M15", "e2e/tools/render.py",
     '    return "—" if x is None else "%.2fs" % x',
     '    return "0.00s" if x is None else "%.2fs" % x'),
    ("M16", "e2e/tools/junit.py",
     "REJECT_DTD = True",
     "REJECT_DTD = False"),
]


def tree_hash(root):
    """交付树指纹。跳过运行产物与临时件，否则一次运行就会报「被改动」。"""
    h = {}
    for r, ds, fs in os.walk(root):
        ds[:] = [x for x in ds if x not in ("__pycache__", ".git", "dist", "out")
                 and not x.startswith("_pg")]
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


def regen(cwd):
    return run([sys.executable, "e2e/tools/report.py",
                "--cases", "samples/cases.csv",
                "--xml", "samples/junit_api.xml",
                "--xml", "samples/junit_web.xml",
                "--xml", "samples/junit_mini.xml",
                "--history", "samples/history.json", "--outdir", "out"], cwd)


def check_all(cwd):
    """返回 (是否全绿, 详情)。pytest 与 verify 任一红即不算绿。"""
    rc1, o1 = run([sys.executable, "-m", "pytest", "tests", "-q", "--no-header",
                   "-p", "no:cacheprovider", "-o", "addopts="], cwd)
    rc2, o2 = run([sys.executable, "tools/verify.py", "--no-browser"], cwd)
    fails = [l for l in o2.splitlines() if l.startswith("[FAIL]")]
    ok = (rc1 == 0 and rc2 == 0 and not fails)
    detail = "pytest rc=%d；verify rc=%d；FAIL=%d" % (rc1, rc2, len(fails))
    if fails:
        detail += "；首个=" + fails[0][:110]
    elif rc1 != 0:
        m = re.findall(r"^FAILED [^\s]+", o1, re.M)
        detail += "；pytest 首个=" + ((m[0] if m else "见日志")[:110])
    return ok, detail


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
    tmp = tempfile.mkdtemp(prefix="mut2846_")
    work = os.path.join(tmp, "pkg")
    os.makedirs(work, exist_ok=True)
    for name in COPY:
        s = os.path.join(ROOT, name)
        if os.path.isdir(s):
            shutil.copytree(s, os.path.join(work, name), ignore=IGNORE)
        else:
            shutil.copy2(s, os.path.join(work, name))

    rc, out = regen(work)
    if rc != 0:
        print("[ABORT] 临时副本里 report.py 跑不通，变异结论无意义：rc=%d\n%s" % (rc, out[-800:]))
        return 2
    ok0, det0 = check_all(work)
    print("原件基线：%s（%s）" % ("全绿" if ok0 else "不绿", det0))
    if not ok0:
        print("[ABORT] 原件不绿，变异测试没有意义。先修原件。")
        return 3

    caught, missed, invalid = 0, [], []
    print("\n" + "=" * 78)
    print("下面的 FAILED / AssertionError 都是【故意改坏后测试变红】，是它该有的样子。")
    print("要看的是最后的 MISSED / INVALID 是否为 0。")
    print("=" * 78)
    for mid, rel, old, new in MUTATIONS:
        fp = os.path.join(work, rel.replace("/", os.sep))
        src = open(fp, encoding="utf-8").read()
        if old not in src:
            invalid.append((mid, "锚点没命中：%s" % old.replace("\n", "\\n")[:60]))
            print("  [INVALID] %s 锚点没命中（这行改动根本没生效）" % mid)
            continue
        backup = src
        open(fp, "w", encoding="utf-8", newline="\n").write(src.replace(old, new, 1))
        if open(fp, encoding="utf-8").read() == backup:
            invalid.append((mid, "替换后内容没变"))
            print("  [INVALID] %s 替换后内容没变" % mid)
            continue
        regen(work)
        ok, detail = check_all(work)
        open(fp, "w", encoding="utf-8", newline="\n").write(backup)
        if ok:
            missed.append((mid, detail))
            print("  [MISSED ] %s 改坏后仍然全绿 —— 这条口径没被任何断言咬住" % mid)
        else:
            caught += 1
            print("  [CAUGHT ] %s -> 测试正确地变红了（%s）" % (mid, detail))

    after = tree_hash(ROOT)
    if before != after:
        diff = sorted(set(before) ^ set(after)) or \
            [k for k in before if before[k] != after.get(k)]
        print("\n[FAIL] 交付树被改动：%s" % diff[:5])
        return 4

    print("\n" + "=" * 78)
    print("上面的 CAUGHT 都是「故意改坏、测试及时发现」；这里才是结果：")
    print("MUTATION SUMMARY  CAUGHT %d / MISSED %d / INVALID %d"
          % (caught, len(missed), len(invalid)))
    for mid, det in missed:
        print("  MISSED  %s  %s" % (mid, det))
    for mid, det in invalid:
        print("  INVALID %s  %s" % (mid, det))
    print("交付树只读校验：源文件 sha256 前后一致")
    _clean(tmp)
    return 0 if (not missed and not invalid and caught == len(MUTATIONS)) else 1


if __name__ == "__main__":
    sys.exit(main())
