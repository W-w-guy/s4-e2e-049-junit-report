# 验证矩阵

由 `tools/build_docs.py` 从 `python tools/verify.py` 的实跑 stdout 生成；
变异与注入条目取自代码清单。

## 一、逐条断言


### [AC1]

| 状态 | 断言 |
|---|---|
| PASS | 三份 JUnit XML 各自解析出的用例数 实测={'junit_api.xml': 11, 'junit_web.xml': 8, 'junit_mini.xml': 4} 期望={'junit_api.xml': 11, 'junit |
| PASS | 三份 XML 合计条数 实测=23 期望=23 |
| PASS | 合并去重后 XML 用例数 实测=23 期望=23（去重前 23） |
| PASS | 报告用例总数（清单 ∪ XML） 实测=25 期望=25 |
| PASS | 各组用例数之和 == 报告总数 各组之和=25 报告总数=25 |
| PASS | 各组来自 XML 的用例数之和 == XML 合计 各组之和=23 XML合计=23 |
| PASS | 每组「通过+失败+跳过+未执行+已隔离」之和 == 该组用例数 不成立的组=无 |
| PASS | 七个分组的用例数/执行数/通过数/通过率逐组相符 实测={"SOP": [4, 3, 3, "100.0%"], "会员数据": [5, 4, 3, "75.0%"], "其他": [2, 2, 2, "100.0%"], "契约": [3 |
| PASS | 反向对照：同一份 XML 传两次，去重后仍是 23 条并给出告警 xml=23 total=25 告警数=11 |
| PASS | 反向对照：少传 mini.xml 后 XML 合计降为 19（等式有判别力） 实测=19（完整时应为 23） |

### [AC2]

| 状态 | 断言 |
|---|---|
| PASS | 计入通过率的状态集合 实测=['失败', '跳过', '通过']（未执行与已隔离不在其中，跳过在其中） |
| PASS | 会员数据：未执行(MD-005)不计入 → 3/4=75.0%；计入会变 3/5=60.0% 实际=75.0% 反事实=60.0% 分母 4 vs 5 |
| PASS | SOP：已隔离(SP-004，XML 里本是「通过」)不计入 → 3/3=100.0%；计入会变 3/4 实际=100.0% 反事实=75.0% |
| PASS | 小程序回流：已隔离且未跑过的 MB-003 不计入 → 1/2=50.0% 实际=50.0% 反事实(计进分母)=33.3% |
| PASS | 契约：跳过的 CT-003 计入分母 → 2/3=66.7%（若排除会是 2/2=100.0%） 分母=3 通过=2 实际=66.7% 排除跳过会是=100.0% |
| PASS | 边界：整组都是已隔离时通过率显示「—」，不算全部通过 分母=0 显示=— all_pass=False |
| PASS | 取整用 half-up：1/16=6.3%（不是 6.2%）、2/3=66.7% 实测 1/16=6.3% 2/3=66.7% |
| PASS | tests/test_model.py 口径单测通过 30 passed (rc=0) ｜ 用例含 test_counted_set_* / test_status_precedence / test_pct_text |

### [AC3]

| 状态 | 断言 |
|---|---|
| PASS | 断网打开后内联样式生效（body 背景色） 实测=rgb(246, 248, 250) 期望=rgb(246, 248, 250) |
| PASS | 状态胶囊样式生效（.st-pass 背景色） 实测=rgb(218, 251, 225) 期望=rgb(218, 251, 225) |
| PASS | 页面上状态胶囊个数 == 用例数 实测=25 期望=25 |
| PASS | 断网渲染期间没有任何外部请求 请求总数=1 外部=无 |
| PASS | 页面里每个链接都指向真实存在的文件 链接 8 个，全部命中（示例=['traces/MD-003.txt', 'shots/MD-003.png']）断链=无 |
| PASS | 反向对照：引用外链 CSS 的坏页面断网后拿不到期望背景色（判据有判别力） 坏页面背景=rgba(0, 0, 0, 0)（≠rgb(246, 248, 250)） |
| PASS | 已附断网截图 docs/shots/report_offline.png 183712 字节 |

### [AC4]

| 状态 | 断言 |
|---|---|
| PASS | CSV 表头逐字为 5 列 实测=['case_id', '闭环', '状态', '耗时', '最近一次运行时间'] |
| PASS | CSV 每行列数都等于 5 行数=26 列数分布=[5] |
| PASS | CSV 行数 = 1 表头 + 25 用例 实测=26 |
| PASS | 逐行字面量：MD-001 实测=['MD-001', '会员数据', '通过', '1.24s', '2026-12-21T08:10:00+08:00'] |
| PASS | 逐行字面量：未执行的 MD-005 无耗时、无最近运行时间 实测=['MD-005', '会员数据', '未执行', '—', ''] |
| PASS | 逐行字面量：已隔离的 SP-004 保留它跑过的时间 实测=['SP-004', 'SOP', '已隔离', '0.93s', '2026-12-21T08:24:00+08:00'] |
| PASS | 状态取值集合 实测=['失败', '已隔离', '未执行', '跳过', '通过'] |
| PASS | CSV 为纯 LF（无 CR，Linux 侧校验和才不会失配） CR 字节数=0 |

### [范围]

| 状态 | 断言 |
|---|---|
| PASS | 工单【交付物】逐项存在且非空（13 项，均过最小字节门槛） 缺=无 |
| PASS | README 覆盖运行/测试/口径/离线等关键节 逐项命中={'运行': True, '测试': True, '通过率': True, '未执行': True, '已隔离': True, 'CSV': True, '离线': True} |
| PASS | pytest 全套通过 59 passed (rc=0) |
| PASS | out/ 产物不早于生成它的代码 report.html 比最新代码新 5.2 秒 |

## 二、变异（16 处，改口径后重新生成产物再断言）

| 编号 | 目标 | 改法 |
|---|---|---|
| M01 | `e2e/tools/model.py` | `COUNTED = (ST_PASS, ST_FAIL, ST_SKIP)` → `COUNTED = (ST_PASS, ST_FAIL, ST_SKIP, ST_NOT` |
| M02 | `e2e/tools/model.py` | `COUNTED = (ST_PASS, ST_FAIL, ST_SKIP)` → `COUNTED = (ST_PASS, ST_FAIL, ST_SKIP, ST_QUA` |
| M03 | `e2e/tools/model.py` | `QUARANTINE_WINS = True` → `QUARANTINE_WINS = False` |
| M04 | `e2e/tools/model.py` | `COUNTED = (ST_PASS, ST_FAIL, ST_SKIP)` → `COUNTED = (ST_PASS, ST_FAIL)` |
| M05 | `e2e/tools/model.py` | `    return (num * 2 + den) // (den * 2)` → `    return round(num / den)` |
| M06 | `e2e/tools/model.py` | `        return "—"` → `        return "0.0%"` |
| M07 | `e2e/tools/model.py` | `HISTORY_LIMIT = 10` → `HISTORY_LIMIT = 5` |
| M08 | `e2e/tools/model.py` | `        return self.denom > 0 and self.passe` → `        return self.passed == self.denom` |
| M09 | `e2e/tools/render.py` | `            w.writerow([c.case_id, c.group, ` → `            w.writerow([c.case_id, c.name, c` |
| M10 | `e2e/tools/render.py` | `         '<title>联调测试报告汇总</title>', '<style>` → `         '<link rel="stylesheet" href="https` |
| M11 | `e2e/tools/junit.py` | `        return M.ST_FAIL⏎    if tc.find("ski` → `        return M.ST_SKIP⏎    if tc.find("ski` |
| M12 | `e2e/tools/model.py` | `LOOP_GROUPS = ["会员数据", "SOP", "需求成交", "小程序回流` → `LOOP_GROUPS = ["会员数据", "SOP", "需求成交", "小程序回流` |
| M13 | `e2e/tools/junit.py` | `            merged[cid] = v` → `            merged.setdefault(cid, v)` |
| M14 | `e2e/tools/model.py` | `PCT_DECIMALS = 1` → `PCT_DECIMALS = 0` |
| M15 | `e2e/tools/render.py` | `    return "—" if x is None else "%.2fs" % x` → `    return "0.00s" if x is None else "%.2fs"` |
| M16 | `e2e/tools/junit.py` | `REJECT_DTD = True` → `REJECT_DTD = False` |

## 三、注入（14 处，改交付物，不重新生成）

| 编号 | 注入 |
|---|---|
| I01 | CSV 每行多一列（6 列） |
| I02 | CSV 表头最后列改名 |
| I03 | 未执行行填了耗时 0.00s |
| I04 | 已隔离被写成跳过 |
| I05 | HTML 注入外部样式表 |
| I06 | HTML 删掉整个 <style> |
| I07 | HTML 只改 body 背景色 |
| I08 | HTML 少渲染一个状态胶囊 |
| I09 | HTML trace 链接指向不存在的文件 |
| I10 | 清单里把一条用例挪到别的分组 |
| I11 | XML 里删掉一条用例 |
| I12 | 清单里取消一条用例的隔离标记 |
| I13 | README 删掉「未执行」关键词 |
| I14 | CSV 换成 CRLF（字节级，验「纯 LF」断言不是恒真） |

## 四、怎么读这些读数

- `[PASS]` 是自检真的跑出来的读数；`[FAIL]` 表示该条判据不成立。
- 变异与注入的 CAUGHT 表示「故意改坏后测试报了红」，这是它们该有的样子；
  要看的是 MISSED 与 INVALID 是否为 0。
