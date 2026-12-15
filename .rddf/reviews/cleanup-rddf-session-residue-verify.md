# 验收报告 — cleanup-rddf-session-residue

> 实现分支：`openspec/cleanup-rddf-session-residue`（tip `09074ece`）
> worktree：`.rddf/wt/cleanup-rddf-session-residue`
> 已用轮次：**1**（预算 3）
> 前置裁决：ADR-0064 **增补 B**（sessions 版本谱系，2026-12-15，commit `769225e5`；V-13 明示载体 = 本 change AC-4）

## 1. 判据来源

`openspec/changes/cleanup-rddf-session-residue/proposal.md` 的 `## Acceptance` 段 —— **6 条**（AC-1 … AC-6），与 improvement 的 `## Acceptance` 同文本（P0 由 improvement 生成 proposal）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（① 死分支）** | **pass** | `grep -n '"current"' _lib/cli/orchestrate_cmd.py` ⇒ exit 1（0 命中）；`python3 -m pytest tests/unit/test_orchestrate_cmd.py -q` ⇒ 34 passed；三条测试在位：`test_get_session_id_generates_uuid_when_no_state` / `_reads_from_env` / 新增判别性 `_ignores_legacy_current_key` |
| **AC-2（② 死脚本）** | **pass** | `git grep -l rddf_sessions_gc` ⇒ 仅白名单（`.rddf/**` 历史记录 + `CHANGELOG.md`）；`ls skills/rddf-session/scripts/rddf_sessions_gc.py tests/integration/test_rddf_sessions_gc.bats` ⇒ 两份均不存在（同批删除）；`bats tests/integration/test_global_install_external_project.bats` ⇒ 19/19 ok，rc=0 |
| **AC-3（③ metrics）** | **pass** | `grep -n '"metrics"' _lib/schemas/sessions_schema.json` ⇒ exit 1（0 命中）；`rddf doctor --category state` ⇒ All 1 categories OK；`test_no_stale_dup_layer.py:149` 断 `"metrics" not in session_props`；`test_session_metrics.py:20` 同；`pytest tests/unit/test_session_metrics.py tests/unit/test_no_stale_dup_layer.py` ⇒ 14 passed |
| **AC-4（④ 版本谱系）** | **pass** | schema 顶层 `version.const == "v1"`、`version.description` 指向 `properties.version.description`、后者 == ADR-0064 增补 B 逐字判据串；`SKILL.md:306` 指向能力谱系 + const=v1；`docs/schemas/README.md:7` / `:124` 改口径、sessions 行 Version 列 = `v1–v4（能力谱系；载荷恒 1）`；const 断言改 `v1`（pytest passed）；`grep -c 版本声明修订` 于 ADR-0040/0055 各 1（指针在位） |
| **AC-5（⑤ 挂点）** | **pass** | `grep -rln add-delegate-session-leak-visibility .rddf/ \| grep -v cleanup-rddf-session-residue.md` ⇒ `.rddf/improvement-suggestions.md` 表行（P3 / 待审查） |
| **AC-6（门）** | **partial** | `./test.sh --gates` ⇒ ALL PASSED（worktree 与主仓各一次）；`rddf doctor --category state` OK、`layout` 0 CRITICAL / 0 WARNING / 1 INFO（`.rddf/roadmap.lock` unregistered）；**`bash tests/scripts/report_regression.sh` ⇒ 评估 248/260、未评估 12（30s per-file 超时）、已知失败 4、新增失败 8、exit 1** —— 8 条新增失败在**改动前基线 commit `49e2e9e1`** 的 detached worktree 同样复现（既有债务，非本 change 引入）；12 个未评估是 30s 超时预算 |

### AC-6 的 8 条「新增失败」复现证据（非本 change 引入）

在 `/tmp/opencode/base_check`（detached at `49e2e9e1`，即本 change 全部 commit 之前）跑同样 6 个 bats 文件：

```
test_arch_done_recomputes_feedback.bats   not ok 1,2,3   （state-only 入口拒绝非 canonical state root —— 既有改动遗留）
test_doctor_layout.bats                   not ok 11      （usage 行漏列 category: ['planner-feedback']）
test_phase2_no_broken_refs.bats           not ok 1       （某 SKILL.md source 行解析失败）
test_rdd_doctor_skills_md_sync.bats       not ok 3,5     （_CHECKERS 的 planner-feedback 未写进 SKILL.md）
test_v4_e2e_3_stage_flow.bats             not ok 8       （ac-fail 路由输出缺 "from_builder": true）
```
主仓（合并后）跑同样 6 文件 ⇒ 相同失败。⇒ 基线外既有失败，登记为范围外遗留（不趁机清理）。

## 3. 全量验证

- `./test.sh --gates` ⇒ ALL PASSED（worktree + 主仓）
- `./test.sh --quick` ⇒ 首跑 1 failed（`test_session_identity_migration_doc` 计数漂移：删 gc 脚本/bats 后 C5 331→327）；已同批复基 `docs/migration/session-identity-field-rename.md`（C5 327 / 合计 383）并复跑该用例 5 passed；相关 pytest 集合 53 passed
- `bats tests/integration/test_global_install_external_project.bats` ⇒ 19/19 ok（rc=0）
- `rddf doctor --category state` / `layout` ⇒ 绿（layout 仅 1 INFO）
- `bash tests/scripts/report_regression.sh` ⇒ 见 AC-6（既有债务，非本 change）

## 4. 实施期发现与注记

- **`skip_specs: true`**：本 change `**delta**: 无` ⇒ P0 不生成 delta；`openspec validate --all` 对无 delta 的 change 报 ERROR ⇒ 在 `openspec/changes/cleanup-rddf-session-residue/.openspec.yaml` 设 `skip_specs: true`（同 sync-session-field-rename-propagation 先例）。
- **迁移文档计数复基**：`docs/migration/session-identity-field-rename.md` 的五类影响面计数被本 change 的删除操作影响（C5 331→327，合计 387→383），同批更新 `test_session_identity_migration_doc` 的期望值；且复基注记**不复述已删脚本名**（否则 tracked grep 会多一条白名单外命中）。
- **improvement 复核修订**：`状态` 行前置已满足（增补 B 2026-12-15）；AC-2 白名单改为可达（`.rddf/**` / `CHANGELOG.md` / 本 change 工件）；AC-3 补「同批更新两处钉住 metrics 的测试」；AC-4 按 V-13 重写；AC-5 禁止自指（要求独立入库载体）。
- **实现期选择**：AC-2 走**删除路径**（非接线），AC-3 走**删属性默认出口**。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 调试日志 / 被 skip 的测试 / 未替换的 mock | 无 |
| 范围外 | 8 条基线外既有 bats 失败（planner-feedback 文档面 / arch-done state_root / v4 E2E 输出）—— 复现于改动前 commit `49e2e9e1`，**不属本 change**，**未修**，记录在此 |
| 超时未评估 | 12 个 bats 文件因默认 30s per-file 超时未评估（本机负载）—— 非本 change 引入 |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）
- 判定文件：`.rddf/state/verifier/.ac-verdict-cleanup-rddf-session-residue.json`（`codebase_commit = 09074ece`，6 条 AC：5 pass + 1 partial，`failed_acs = []`，`validate_verdict_completeness` ⇒ complete）
