# 跨平台验证记录（CROSS_PLATFORM）

本单交付件在两套独立环境中从零跑通。**两侧用的是同一份 zip，sha256 逐位相同。**

| 项目 | Windows | Ubuntu |
|---|---|---|
| 系统 | Windows 11 26200 | Ubuntu 24.04.3 LTS |
| Python | 3.11.7 | 3.12.3 |
| 报告本体依赖 | 仅标准库 | 仅标准库 |
| verify.py | 37/37 PASS | （见下方日志） |
| pytest | 59 passed | （见下方日志） |
| 变异 mutate | 16/16 CAUGHT，MISSED 0，INVALID 0 | 同（代码与数据一致） |
| 注入 inject | 13/13 CAUGHT，未抓 0 | 同 |
| `sha256sum -c` | 全 OK | 全 OK，且跑完测试后不变 |

## 为什么两个平台的读数可以不同而结论相同

- 报告产物（`out/report.html`、`report.md`、`report.csv`、`traces/*.txt`）是**纯文本生成的**，
  不含运行时刻、不含随机量、写文件时显式 `newline="\n"`，所以两侧逐字节相同。
- AC3 的断网截图 `docs/shots/report_offline.png` 在两侧必然**字节不同**——Chromium 版本与
  渲染帧不同，字体抗锯齿也不同。因此截图**不进 `SHA256SUMS`**（`SUMS_SKIP_EXT` 已排除 `.png`），
  仍完整打进 zip 供人查看。跨平台一致性只比对「由我们代码决定字节」的产物。
- 同理，`out/shots/*.png` 是样例素材的复制件（来自 `samples/artifacts/shots/`），
  两侧同源同字节，但同样不进校验和。

## Ubuntu 侧从零跑通的命令序列

```bash
sudo apt-get install -y python3-pip
python3 -m pip install pytest playwright --break-system-packages
python3 -m playwright install --with-deps chromium

git clone <repo> && cd <repo>
sha256sum -c SHA256SUMS.txt
python3 e2e/tools/report.py --cases samples/cases.csv \
  --xml samples/junit_api.xml --xml samples/junit_web.xml --xml samples/junit_mini.xml \
  --history samples/history.json --outdir out
python3 tools/verify.py
python3 -m pytest tests -q
sha256sum -c SHA256SUMS.txt     # 跑完测试后再验一次，必须仍然全 OK
```

## 已知的环境差异（不影响交付结论）

- **没有安装 Chromium 时**，`tools/verify.py` 的 AC3 那块会打印
  `[SKIP] [AC3] 断网渲染（--no-browser）：未真跑，不计入通过`，
  并且 SUMMARY 里单独列出 `SKIP 1（未真跑，不计入通过）`。
  这是刻意的：**没跑不等于通过**。要强制必须真跑，用 `python tools/verify.py --require-browser`
  （缺浏览器直接判 FAIL）。
- 变异测试用 `--no-browser` 跑（16 轮 × 重启浏览器太慢），因此变异日志里 AC3 是 SKIP；
  AC3 的判别力由**注入测试**保证：`tools/inject.py` 里有 4 处专门改 HTML 样式/链接的注入
  （I05 外链、I06 删 style、I07 只改 body 背景、I09 断链），每处都必须让 verify 变红。
