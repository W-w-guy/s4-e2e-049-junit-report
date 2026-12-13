# 跨平台验证记录（CROSS_PLATFORM）

本单交付件在两套独立环境中从零跑通。**验证方式：把同一个 `dist/fin2846.zip` 推到公开仓库，Ubuntu 侧 `git clone` 后解压到全新空目录再跑，不依赖 Windows 侧的任何中间产物。**

| 项目 | Windows 11 26200 | Ubuntu 24.04.3 LTS |
|---|---|---|
| Python | 3.11.7 | 3.12.3 |
| 报告本体依赖 | 仅标准库 | 仅标准库 |
| `sha256sum -c SHA256SUMS.txt` | 49 条全 OK | **49 条全 OK** |
| `tools/verify.py` | 37/37 PASS，0 SKIP | **37/37 PASS，0 SKIP**（`--require-browser`，浏览器真跑） |
| `pytest` | 62 passed | **62 passed** |
| 变异 `tools/mutate.py` | 16/16 CAUGHT，MISSED 0，INVALID 0 | 16/16 CAUGHT，MISSED 0，INVALID 0（日志 `logs/mutate_ubuntu.log`） |
| 注入 `tools/inject.py` | 14/14 CAUGHT，未抓 0，失效 0 | 14/14 CAUGHT，未抓 0，失效 0（日志 `logs/inject_ubuntu.log`） |
| 跑完全套测试后再 `sha256sum -c` | 仍全 OK | **仍 49 条全 OK**（生成物幂等） |

日志文件：`logs/verify_win.log`、`logs/pytest_win.log`、`logs/mutate_win.log`、`logs/inject_win.log`、
`logs/verify_ubuntu.log`、`logs/pytest_ubuntu.log`、`logs/mutate_ubuntu.log`、`logs/inject_ubuntu.log`。
`logs/verify_ubuntu.log` 取自**解压 zip 到全新空目录**那一轮（不是仓库工作树），所以它同时验证了「包内字节自洽」。

## 为什么两侧读数可以不同而结论相同

- 报告产物（`out/report.html`、`report.md`、`report.csv`、`out/traces/*.txt`）是纯文本生成的，
  不含运行时刻、不含随机量，写文件时显式 `newline="\n"`，两侧逐字节相同（已由 `SHA256SUMS.txt` 49 条两侧全 OK 佐证）。
- AC3 的断网截图 `docs/shots/report_offline.png` 两侧**字节必然不同**（Windows 183712 B / Ubuntu 305284 B，
  Chromium 版本、字体栅格化与设备像素比都不同），因此 screenshot 不进 `SHA256SUMS.txt`
  （`kitlib/pack.py` 的 `SUMS_SKIP_EXT` 已排除 `.png`），但仍完整打进 zip 供人查看。
  跨平台一致性只比对「由我们代码决定字节」的产物。
- 两侧 verify 日志逐行对比只有 **2 行**不同：截图字节数，与「产物比代码新几秒」这个计时值。
  37 条断言的结论行逐字相同。

## Ubuntu 侧从零跑通的命令序列（实测过）

```bash
git clone https://github.com/W-w-guy/s4-e2e-049-junit-report.git
cd s4-e2e-049-junit-report
unzip -q dist/fin2846.zip -d /tmp/fresh && cd /tmp/fresh
sha256sum -c SHA256SUMS.txt                 # 49 条全 OK
python3 tools/verify.py --require-browser   # 37/37 PASS，0 SKIP
python3 -m pytest tests -q                  # 62 passed
sha256sum -c SHA256SUMS.txt                 # 跑完测试后仍全 OK
```

需要浏览器时：`python3 -m pip install pytest playwright && python3 -m playwright install --with-deps chromium`。

## SKIP 与 FAIL 的区分（这是刻意设计的）

- 没有安装 Chromium 时，`tools/verify.py` 的 AC3 会打印
  `[SKIP] [AC3] 断网渲染：未真跑，不计入通过`，SUMMARY 里单独列 `SKIP 1（未真跑，不计入通过）`。
  **没跑不等于通过**，这是板上 #2809 的教训。
- 要强制「必须真跑」，用 `python tools/verify.py --require-browser`：缺浏览器直接判 FAIL。
  交付方自验用的是严格模式，本文件里的 Ubuntu 读数就是严格模式跑出来的。
- `--no-browser`（主动不跑）与 `--require-browser`（要求必须跑）同时给出会直接被判 FAIL 并写明原因，
  避免「严格模式被静默跳过」看起来像跑过了。
- 变异测试用 `--no-browser` 跑（16 轮 × 重启浏览器太慢），所以变异日志里 AC3 是 SKIP；
  AC3 的判别力改由**注入测试**保证：`tools/inject.py` 里有 4 处专改 HTML 样式/链接的注入
  （I05 外链、I06 删 style 元素、I07 只改 body 背景、I09 断链），Ubuntu 侧实测 4/4 全抓到。
另有 I14 是**字节级**注入（把 `out/report.csv` 的 LF 写成 CRLF），专验「纯 LF」这条断言不是恒真：
文本层改写会被 Python 的 universal newlines 归一，读进来再写回去永远是 LF，只有 `open(..., "wb")` 直接写字节才验得动（板上 #2335/#2439 各踩过一次）。两侧实测均 CAUGHT，日志里显示 `CR 字节数=26`。
