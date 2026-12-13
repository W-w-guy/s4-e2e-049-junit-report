# 联调测试报告汇总（e2e/tools/report.py）

把 api / web / mini 三份 JUnit XML 与用例清单 CSV 合并，生成**单文件 HTML 报告**、
Markdown 摘要与 CSV 验收附件。报告不依赖任何外部 CDN，断网可直接打开。

## 环境与依赖

- Python 3.11+
- 运行报告本体：**仅标准库**（`csv` / `json` / `xml.etree` / `argparse`），零第三方依赖
- 单元测试：`pytest`
- AC3 的断网渲染验证（可选）：`playwright` + Chromium。缺浏览器时该项记 SKIP，不计为通过

## 运行

```bash
python e2e/tools/report.py \
  --cases   samples/cases.csv \
  --xml     samples/junit_api.xml \
  --xml     samples/junit_web.xml \
  --xml     samples/junit_mini.xml \
  --history samples/history.json \
  --outdir  out
```

也可以 `python -m e2e.tools.report`（参数相同）。两种入口都支持，且不依赖当前工作目录。

产物：

| 文件 | 说明 |
|---|---|
| `out/report.html` | 单文件报告，样式内联，离线可开 |
| `out/report.md` | Markdown 摘要（分组通过率表） |
| `out/report.csv` | CSV 附件，固定 5 列 |
| `out/traces/<case>.txt` | 失败用例的 trace 文本（HTML 里以相对链接引用） |
| `out/shots/<name>` | 截图素材副本（来自 `--assets-dir`，默认 `<cases 目录>/artifacts`） |

`--as-of` 指定报告生成时刻，默认固定值以保证同一份输入重跑得到逐字节相同的产物；
接入真实 CI 时传入当时时刻即可。

## 口径（这是本工具的核心，别改错）

### 状态判定

| 状态 | 何时出现 | 计入通过率 |
|---|---|---|
| `通过` | JUnit 里有该用例，且无 `failure`/`error`/`skipped` | 是（分子） |
| `失败` | JUnit 里 `<failure>` 或 `<error>` | 是（分母） |
| `跳过` | JUnit 里 `<skipped>` | **是（分母）**——它跑过了但没通过 |
| `未执行` | 用例清单里有、三份 XML 里都没有 | **否** |
| `已隔离` | 用例清单 `quarantined=1` | **否** |

判定优先级：**已隔离 > 未执行 > JUnit 结果**。也就是说，一条用例只要在清单里被标了隔离，
即使它在 XML 里跑通了，也显示「已隔离」并不计入通过率；若它同时没跑过，仍显示「已隔离」
而不是「未执行」（隔离是人工决定，优先级最高）。

### 通过率

```
通过率 = 通过 ÷ (通过 + 失败 + 跳过)
```

**未执行与已隔离不计入分母。** 分母为 0 时显示 `—`（不是 `0%`，也不是 `100%`），
且该组不算「全部通过」——0/0 无法证明任何事。

百分比保留 1 位小数，采用**四舍五入（half-up）**：2/3 → 66.7%，1/16 → 6.3%。
刻意不用 Python 内置 `round()`，它是银行家舍入，1/16 会得到 6.2%。

### 顶部汇总

「四条闭环 + 招商闭环」是否全部通过。任一闭环有失败/跳过、或该闭环没有可执行用例，
横幅即显示「未全部通过」并逐条列出原因。

## 测试

```bash
python -m pytest tests -v
```

- `tests/test_model.py` —— 口径单测：取整、通过率文本、状态优先级、历史截断、真实样例逐组数字
- `tests/test_render.py` —— 渲染单测：CSV 五列契约、HTML 无外链、历史只显示最近 10 次
- `tests/test_report_e2e.py` —— 端到端：真跑 report.py（两种入口 + 异目录），核对产物与断链

## 自检（逐条 AC 的可核对输出）

```bash
python e2e/tools/report.py --cases samples/cases.csv \
  --xml samples/junit_api.xml --xml samples/junit_web.xml --xml samples/junit_mini.xml \
  --history samples/history.json --outdir out
python tools/verify.py          # 打印 [PASS] [AC1..AC4] 与 SUMMARY n/m PASS
python tools/shot.py            # AC3：真实 Chromium 断网渲染 + 截图
python tools/mutate.py          # 改口径，验证断言会变红
python tools/inject.py          # 改交付物，验证校验链不放过
```

## 输入格式

**用例清单 CSV**（`--cases`）：`case_id,name,closed_loop,quarantined,owner`

- `closed_loop` 取 `会员数据 / SOP / 需求成交 / 小程序回流 / 招商闭环 / 契约 / 其他`，
  取其他值一律归入「其他」
- `quarantined` 取 `1/true/yes/y`（不区分大小写）视为已隔离

**JUnit XML**（`--xml`，可重复）：标准 `<testsuites>` / `<testsuite>`。
用例 id 取 `<testcase name="...">`；trace 取 `<failure>`/`<error>` 的文本，
或 `<property name="trace">`；截图取 `<property name="screenshot">`（相对 `--assets-dir`）。

> 多行 trace 请写在 `<failure>` / `<error>` 的**元素文本**里。XML 规范会把属性值中的换行
> 归一成空格，所以写进 `property value="..."` 的多行内容读出来只是一行。

**历史**（`--history`）：`{"MD-001": [{"run":"R01","status":"通过","at":"..."}, ...]}`，
页面显示**最近 10 次**，CSV 只取最后一次的时间。

## 已知边界

- 解析 XML 时拒绝含 `<!DOCTYPE` / `<!ENTITY` 的文件（报告工具会读外部 CI 产物，不留实体扩展面）
- 同一 case_id 在多份 XML 里重复出现时，以最后一份为准，并在报告里给出告警
- 截图文件缺失时链接置空并告警——指向不存在文件的链接比没有链接更糟
