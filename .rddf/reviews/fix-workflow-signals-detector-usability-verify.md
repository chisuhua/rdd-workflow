# 验收报告：fix-workflow-signals-detector-usability

- **变更**：`fix-workflow-signals-detector-usability`（P1 · 编排能力完善 / phase-2）
- **来源 improvement**：`.rddf/improvements/fix-workflow-signals-detector-usability.md`（planner 2027-01-02 批准 · metis 1 轮 62 条逐条应答）
- **判据来源**：`openspec/changes/fix-workflow-signals-detector-usability/proposal.md` § `## Acceptance`（7 条；`ac_source=proposal`）
- **实现分支 tip**：`3167af826ef53ccb80ed71918771c545ae1adcb1`（worktree 内聚合 commit，已 `--no-ff` 合入 master）
- **verdict cache**：`.rddf/state/verifier/.ac-verdict-fix-workflow-signals-detector-usability.json`（schema v3 · `verification_state=passed` · `failed_acs=[]`）
- **已用轮次**：1（首轮全 PASS ⇒ `route=archive-ready`；未触发失败分类 / 回环）

---

## 逐条判定

| AC | 判定 | 置信度 | 证据（工具 → 结果摘要） |
|---|---|---|---|
| **AC-1** 规模级耗时 + 超时显式 | pass | 0.95 | `Bash` bats `-f '规模级扫描\|扫描超时显式失败'` → ok 1（200k tool 行生成库，wall clock 上界 60s 用例，实测扫描 ≈1.7s）+ ok 2（超时 ⇒ 非 0 + skipped 含「超时/截断」）；`Bash` 真实 3.8 GB 库 `--detector handoff_churn --scan-timeout-seconds 5` → 6.4s / exit 1 / `skipped=['handoff_churn: 扫描超时/已截断（命中集合不完整）']`（改造前：exit 124 / stdout 0 字节 / 静默空表） |
| **AC-2** 语义等价 | pass | 0.95 | `Bash` `git show dff709fe:...` 取旧实现，与新实现同夹具同窗口逐条比对（4 案例 × window 24/720 = 8 组）→ **8/8 逐条相等=True**（含族内首条早于窗口的反例）；`Bash` pytest `test_handoff_churn_hit_set_unchanged_on_fixture` → PASSED（count=3、ts=窗口内最早命中） |
| **AC-3** DB 形状与短路 | pass | 0.95 | `Bash` pytest `test_scan_with_single_detector_does_not_open_session_db` → PASSED（monkeypatch `sqlite3.connect` 后 `opened==[]`，skipped 不含 `session db missing`，hits 恒含 4 key）；`Bash` pytest `test_handoff_scan_sql_has_rowid_bounds` → PASSED（捕获到的每条 `session_part` SELECT 均含 `rowid`，无无界全表 LIKE） |
| **AC-4** 输出形状不变 | pass | 0.95 | `Bash` CLI `--detector stage_dangling --format json` → 顶层键 `[counts,hits,skipped,state_dir]`，`hits`/`counts` 恒含 4 key（未选中者 `[]` / `0`）；`Bash` `git show --numstat 3167af82 -- tests/integration/test_session_lesson_mining.bats` → **49 added / 0 deleted**（既有逐 key 断言逐字未改），该文件 38/38 全绿 |
| **AC-5** 两类跳过 + 未知值 | pass | 0.95 | `Bash` 缺证形态（无 DB / 无事件文件）→ **exit 0**（既有「缺证也 exit 0」断言未翻转）；`Bash` `--db` 缺表库 → **exit 1** + `skipped=['handoff_churn: session db error (no such table: session)']`；`Bash` `--detector nope` → **exit 2** + stderr `usage:` + 选项列表（argparse `choices` 显式报错） |
| **AC-6** 既有护栏不被削弱 | pass | 0.95 | `Bash` `git diff dff709fe 3167af82 -- <selftest.sh / 单测 / bats>` 的删除行 → **空**（selftest.sh 未进 diff；两测试文件 49/0、101/0）；`Bash` `selftest.sh` → 「自测通过」；`Bash` `./test.sh --full --regression` → **ALL PASSED**（unit 4818 passed / integration 185 passed / bats 全绿 / 无新增失败） |
| **AC-7** 文档同形 | pass | 0.90 | `Bash` SKILL.md P6 新增 6 组行为描述（规模维度 / 超时显式失败 / 剪枝 / 两类 skip / 未知值 / JSON 4 key）↔ 对应断言 unit 6 + bats 3 逐条对应；`Bash` `doctor --category docs-consistency` → **✅ OK（rc=0）**，drift 检查不报该项 |

**结论**：7/7 AC pass，0 fail，0 partial ⇒ `verification_state=passed`，归档门放行。

---

## 失败项与路由建议

无失败项 ⇒ 无需 `implementation_gap` / `proposal_drift` 分类与回环。

---

## 遗留清扫（本次范围）

| 项 | 结论 |
|---|---|
| TODO / FIXME / XXX / HACK | 0 处（`grep -nE` 覆盖实现脚本 / 构造器 / 两个测试文件 / SKILL.md） |
| 半截实现 / 未接线分支 | 0 处（`scan()` 剪枝、`detect_handoff_churn` 有界扫描、CLI 退出码三条路径均被断言覆盖） |
| 注释掉的代码 / 临时调试打印 | 0 处（`git show 3167af82` 的新增行中无被注释的语句；脚本内 `print` 仅为既有的 skip 提示与输出写入） |
| 被 skip 的测试 | 新增用例 **0 skip**（bats 文件内既有 skip 位于 23/32/52/68/654/712 行，均为本次范围外的真库依赖用例） |
| 未替换的 mock / 测试替身 | 单测中 `sqlite3.connect` 的替身**就是被测行为本身**（AC-3 要求 monkeypatch），非未替换 mock |
| 临时 fallback / 临时文件 | 0 处（规模库构造器按需生成到 `$BATS_TMPDIR`，不入仓；提交内无 `.tmp` / `.log` / `.bak`） |
| 死代码 | 旧 `_session_root(con, sid)` 已被 `_session_root_from(parents, sid)` 取代并**删除**（全仓无残留引用） |

范围外的历史遗留（仅记录，不在本次处理）：bats 文件中若干「真库不存在 ⇒ skip」的既有 skip 属 session-export / i19 段的存量设计。

---

## 门禁与流程记录

- P0 approve（用户裁决 option 1）→ P1 plan + design + tasks → P1.5 `mode=worktree`（files=8>2 AND tasks=6>3）→ P2 worktree 执行 → P2.5 review（用户裁决 option 1 = merge）→ worktree commit `3167af82` → `--no-ff` 合入 master → 本验收 → P3 归档。
- review-debt 门：`found=0`（本 change 未引入未登记 TODO）。
- `./test.sh --gates`：ALL PASSED（ruff / mypy strict / 隔离门 / doctor structural / openspec validate --all 185 passed）。
- `./test.sh --full --regression`：ALL PASSED（unit 4818 passed · 7 skipped · integration 185 passed · bats 全绿 · 无新增失败）。
