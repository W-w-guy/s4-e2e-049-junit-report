# 数据来源与保密说明（DATA_PROVENANCE）

## 一、数据从哪里来

本单是「联调测试报告汇总」工具，输入是 CI 产物（JUnit XML + 用例清单 CSV），
不含任何真实业务数据。仓库里的样例输入**全部为手工构造的虚构数据**，来源如下：

| 文件 | 内容 | 怎么来的 |
|---|---|---|
| `samples/cases.csv` | 25 条用例清单（case_id / 名称 / 闭环 / 隔离标记 / 责任人） | 手写。case_id 形如 `MD-001`、`SP-004`，闭环取自工单点名的 7 个分组 |
| `samples/junit_api.xml` | api 侧 11 条结果 | 手写。含 2 条 failure、1 条 skipped |
| `samples/junit_web.xml` | web 侧 8 条结果 | 手写。含 1 条 failure |
| `samples/junit_mini.xml` | mini 侧 4 条结果 | 手写。含 1 条 failure |
| `samples/history.json` | 23 条用例的最近 10~12 次运行记录 | 手写。MD-001 特意给 12 条，用于验证「只显示最近 10 次」的截断 |
| `samples/artifacts/shots/*.png` | 4 张 320×96 的合成 PNG | 由本包内的纯标准库 PNG 写出器生成（纯色块），**不是真实浏览器截图**；用途是验证 HTML 里截图链接可点开且指向真实文件 |

> 报告里出现的失败信息（如「批量导入后命中 128 条，期望 130 条」）都是**为演示分组与
> 状态口径而编造**的，不对应任何真实系统。

## 二、复现方式

```bash
python e2e/tools/report.py \
  --cases samples/cases.csv \
  --xml samples/junit_api.xml --xml samples/junit_web.xml --xml samples/junit_mini.xml \
  --history samples/history.json --outdir out
```

产物 `out/report.html`、`out/report.md`、`out/report.csv` 与仓库内提交的版本**逐字节相同**
（`--as-of` 默认是固定常量，产物不含任何随机量或运行时刻）。

## 三、保密要求落实情况（工单【数据与保密】三条）

**① 只用虚构的测试数据，不得使用任何真实个人信息或企业信息**

- 用例里的责任人一律用 `qa_wang` / `qa_li` 这类角色代号，不含任何真实姓名、手机号、邮箱、身份证
- 企业名一律写作「某会员企业」或以 case_id 指代，不出现任何真实企业名
- 金额一律以「分」存整数（样例里出现的是 100000 / 100001 这类合成值）
- 组织标识用固定 UUID 形态的占位串，不是真实主键

**② 交付物中不出现客户名称**

- 全包统一称「会员空间平台」，不含客户真实名称与简称

**③ 本单信息仅用于完成本单**

- 仓库为交付用仓库，未上传任何客户提供的原始材料

## 四、可复核的保密自检

```bash
python tools/pii_scan.py
```

实测输出（本次交付前运行）：

```
scanned=<n> hits=0
```

`scanned` 的具体数字会随包内文件数量变化（每多放一份日志就 +1），因此**不作契约**；
唯一稳定的判据是 `hits=0`。

扫描口径：手机号、身份证、银行卡、邮箱四类正则，覆盖包内全部可扫描文本文件；
`SHA256SUMS.txt`（纯十六进制哈希，随机命中属假阳性）与二进制文件已列入跳过名单，
跳过项会在输出里显式打印，不是静默忽略。

> 若需要精确的 `scanned` 数，跑一次 `python tools/pii_scan.py` 以当次输出为准。
