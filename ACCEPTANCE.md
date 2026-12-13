# 验收证据（ACCEPTANCE）

本文件由 `tools/build_docs.py` 从 `python tools/verify.py` 的真实输出生成，
每条 AC 的「实际输出原文」逐字摘取，未手工改写。

```
SUMMARY 37/37 PASS
```

## 逐条证据

### AC1 原文：用 3 份样例 JUnit XML 生成的报告中，各组用例数与 XML 合计一致

判定方式：见 `docs/VERIFICATION_MATRIX.md`；每条 AC 都配了反向对照。

复核命令：

```
python tools/verify.py
```

实际输出原文：

[PASS] [AC1] 三份 JUnit XML 各自解析出的用例数 实测={'junit_api.xml': 11, 'junit_web.xml': 8, 'junit_mini.xml': 4} 期望={'junit_api.xml': 11, 'junit_web.xml': 8, 'junit_mini.xml': 4} 合计=23
[PASS] [AC1] 三份 XML 合计条数 实测=23 期望=23
[PASS] [AC1] 合并去重后 XML 用例数 实测=23 期望=23（去重前 23）
[PASS] [AC1] 报告用例总数（清单 ∪ XML） 实测=25 期望=25
[PASS] [AC1] 各组用例数之和 == 报告总数 各组之和=25 报告总数=25
[PASS] [AC1] 各组来自 XML 的用例数之和 == XML 合计 各组之和=23 XML合计=23
[PASS] [AC1] 每组「通过+失败+跳过+未执行+已隔离」之和 == 该组用例数 不成立的组=无
[PASS] [AC1] 七个分组的用例数/执行数/通过数/通过率逐组相符 实测={"SOP": [4, 3, 3, "100.0%"], "会员数据": [5, 4, 3, "75.0%"], "其他": [2, 2, 2, "100.0%"], "契约": [3, 3, 2, "66.7%"], "小程序回流": [3, 2, 1, "50.0%"], "招商闭环": [4, 4, 3, "75.0%"], "需求成交": [4, 4, 3, "75.0%"]}
[PASS] [AC1] 反向对照：同一份 XML 传两次，去重后仍是 23 条并给出告警 xml=23 total=25 告警数=11
[PASS] [AC1] 反向对照：少传 mini.xml 后 XML 合计降为 19（等式有判别力） 实测=19（完整时应为 23）

### AC2 原文：未执行与已隔离的用例不计入通过率（单元测试断言）

判定方式：见 `docs/VERIFICATION_MATRIX.md`；每条 AC 都配了反向对照。

复核命令：

```
python -m pytest tests/test_model.py -v -k "counted or pct_text or precedence or truncated or group_without"
```

实际输出原文：

[PASS] [AC2] 计入通过率的状态集合 实测=['失败', '跳过', '通过']（未执行与已隔离不在其中，跳过在其中）
[PASS] [AC2] 会员数据：未执行(MD-005)不计入 → 3/4=75.0%；计入会变 3/5=60.0% 实际=75.0% 反事实=60.0% 分母 4 vs 5
[PASS] [AC2] SOP：已隔离(SP-004，XML 里本是「通过」)不计入 → 3/3=100.0%；计入会变 3/4 实际=100.0% 反事实=75.0%
[PASS] [AC2] 小程序回流：已隔离且未跑过的 MB-003 不计入 → 1/2=50.0% 实际=50.0% 反事实(计进分母)=33.3%
[PASS] [AC2] 契约：跳过的 CT-003 计入分母 → 2/3=66.7%（若排除会是 2/2=100.0%） 分母=3 通过=2 实际=66.7% 排除跳过会是=100.0%
[PASS] [AC2] 边界：整组都是已隔离时通过率显示「—」，不算全部通过 分母=0 显示=— all_pass=False
[PASS] [AC2] 取整用 half-up：1/16=6.3%（不是 6.2%）、2/3=66.7% 实测 1/16=6.3% 2/3=66.7%
[PASS] [AC2] tests/test_model.py 口径单测通过 30 passed (rc=0) ｜ 用例含 test_counted_set_* / test_status_precedence / test_pct_text

### AC3 原文：HTML 在断网状态下打开，样式与链接正常（附截图）

判定方式：见 `docs/VERIFICATION_MATRIX.md`；每条 AC 都配了反向对照。

复核命令：

```
python tools/shot.py
```

实际输出原文：

[PASS] [AC3] 断网打开后内联样式生效（body 背景色） 实测=rgb(246, 248, 250) 期望=rgb(246, 248, 250)
[PASS] [AC3] 状态胶囊样式生效（.st-pass 背景色） 实测=rgb(218, 251, 225) 期望=rgb(218, 251, 225)
[PASS] [AC3] 页面上状态胶囊个数 == 用例数 实测=25 期望=25
[PASS] [AC3] 断网渲染期间没有任何外部请求 请求总数=1 外部=无
[PASS] [AC3] 页面里每个链接都指向真实存在的文件 链接 8 个，全部命中（示例=['traces/MD-003.txt', 'shots/MD-003.png']）断链=无
[PASS] [AC3] 反向对照：引用外链 CSS 的坏页面断网后拿不到期望背景色（判据有判别力） 坏页面背景=rgba(0, 0, 0, 0)（≠rgb(246, 248, 250)）
[PASS] [AC3] 已附断网截图 docs/shots/report_offline.png 183712 字节

### AC4 原文：导出 CSV 含 case_id、闭环、状态、耗时、最近一次运行时间 5 列

判定方式：见 `docs/VERIFICATION_MATRIX.md`；每条 AC 都配了反向对照。

复核命令：

```
python tools/verify.py
```

实际输出原文：

[PASS] [AC4] CSV 表头逐字为 5 列 实测=['case_id', '闭环', '状态', '耗时', '最近一次运行时间']
[PASS] [AC4] CSV 每行列数都等于 5 行数=26 列数分布=[5]
[PASS] [AC4] CSV 行数 = 1 表头 + 25 用例 实测=26
[PASS] [AC4] 逐行字面量：MD-001 实测=['MD-001', '会员数据', '通过', '1.24s', '2026-12-21T08:10:00+08:00']
[PASS] [AC4] 逐行字面量：未执行的 MD-005 无耗时、无最近运行时间 实测=['MD-005', '会员数据', '未执行', '—', '']
[PASS] [AC4] 逐行字面量：已隔离的 SP-004 保留它跑过的时间 实测=['SP-004', 'SOP', '已隔离', '0.93s', '2026-12-21T08:24:00+08:00']
[PASS] [AC4] 状态取值集合 实测=['失败', '已隔离', '未执行', '跳过', '通过']
[PASS] [AC4] CSV 为纯 LF（无 CR，Linux 侧校验和才不会失配） CR 字节数=0
