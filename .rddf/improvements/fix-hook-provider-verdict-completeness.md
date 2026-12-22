---
优先级: P2
priority: P2
来源: "2026-12-22 归档 7 个 change 时发现的既有观察项（rdd-verify provider=hook + AC 完整性契约）"
阶段: phase-2
分类: quality-gate
类型: bugfix
状态: 待审查
生成时间: 2026-12-22
主题: 阶段步骤化执行
依赖: ADR-0034, ADR-0036, ADR-0045, ADR-0068
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# fix-hook-provider-verdict-completeness

**主题**: 阶段步骤化执行

## 架构依据

- **ADR-0036** —— `project.yaml` 的 `verification.provider: hook` 是公开配置契约面
- **ADR-0045** —— rdd-verifier 自包含验证协议（默认 `provider: llm` 走 agent 侧验证）
- **ADR-0034** —— verifier verdict cache + 归档门
- **ADR-0068 D6/D7** —— ADR 验收映射闭合 + 0-AC fail-closed

## 范围

- In Scope：`_hook_runner` 产出的 verdict 项覆盖 proposal 的 AC 集（复用 `parse_acs`），满足
  `VERDICT_ITEM_SCHEMA` 与完整性检查；补齐带 AC 段的 hook provider 测试。
- Out Scope：不改默认 `provider: llm` 路径；不改完整性/归档门判据（不加 provider 豁免）；不改
  `ADR-0068` D7 的 0-AC fail-closed；不引入 hook 的逐 AC 细粒度能力。

## Why

`verification.provider: hook` 与 verifier-v2 的「verdict 完整性」契约互斥：`_hook_runner` 产出的
verdict 只用一个伪 AC id（`hook-<change>`），而 `run_one_change` 用 proposal `## Acceptance`
解析出的 `AC-1..AC-N` 做覆盖度检查 ⇒ **只要 proposal 有 AC 段，hook 判定必然被完整性规则判负/丢 cache**。

证据链（2026-12-22 归档 7 个 change 时发现并实测复现）：

| 位置 | 事实 |
|---|---|
| `_lib/cli/rdd_verify_cmd.py:62-105`（`_hook_runner`） | pass/fail 都只产 1 条 verdict 项，`ac_id = f"hook-{change_name}"`（`:79`）；且不含 `VERDICT_ITEM_SCHEMA` 必填的 `confidence` / `reasoning` / `evidence`（`_lib/verifier/protocol.py:62-73`） |
| `_lib/cli/rdd_verify_cmd.py:321`（`run_one_change`） | `_, integrity_problems = validate_verdict_completeness(verdict, acs)`；`:335` `elif integrity_problems and exit_code == 0:` ⇒ `vstate = "failed"` |
| `_lib/cli/rdd_verify_cmd.py:358` | `if vstate != "pending" and not integrity_problems:` 才写 cache ⇒ 有完整性 problems 时 **hook 任何结论都不落 cache** |
| `_lib/verifier/protocol.py:363+`（`validate_verdict_completeness`） | 只比 `ac_id` 集合（`^AC-\d+$`）；`hook-<change>` 不匹配被忽略 ⇒ 对非空 AC 集必报 `missing AC-1`（自 `5a8bda0c` verifier-v2 完整性检查，2026-09-07 起） |
| 时间线 | `hook_runner` 接线 `13ac2177`（2026-09-03）→ 完整性检查 `5a8bda0c`（2026-09-07）⇒ 此后即失效；D7（`a8bdbcbc`，2026-12-22）再加 0-AC→pending |
| 测试盲区 | `tests/integration/test_rdd_verifier_hook_provider.bats:23` 的 setup proposal **无 `## Acceptance`**；exit 0 用例（`:61`）D7 后靠「0-AC→pending→rc0」**巧合**通过 —— 从未测过带 AC 段的 proposal（2026-12-22 给 exit 1 / exit 2 用例补 AC 段后才暴露） |

实测复现（临时仓，proposal 含 1 条 AC + `provider: hook`，2026-12-22）：

```
hook exit 0 → rdd-verifier aggregate exit 1（states: ['failed']）· no cache   ← 应 pass
hook exit 1 → aggregate exit 1（states: ['failed']）· no cache                ← 无 fail cache
hook exit 2 → aggregate exit 3（states: ['error']）· no cache                 ← 无 error cache
```

后果：`provider: hook` 的仓（ADR-0036 配置面）一旦 proposal 正常带 AC 段，**通过的 change 永远拿不到
passed 判定**（归档门 `verdict cache missing/stale` 拒归档）⇒ 只剩 `SKIP_RDD_VERIFIER` 审计旁路，
把正常路径逼成旁路。

## What Changes

**In Scope**:

- `_hook_runner` 按 proposal 的 AC 集（`parse_acs` + `resolve_artifact_path`，与 `run_one_change` 同根）
  生成**每 AC 一条** verdict 项（`AC-1..AC-N`，`status` / `confidence` / `evidence` / `reasoning` 齐备），
  使 hook provider 的产物满足 `VERDICT_ITEM_SCHEMA` 与完整性覆盖度；
- 0-AC proposal 维持 D7 现状（pending + 归档门 fail-closed）；hook 脚本缺失（`skipped`）对带 AC 的
  proposal 也不得判 `failed`（建议落 pending，不得标 passed）；
- 测试补齐带 AC 段的 hook provider 三态（exit 0 / 1 / 2）与 verdict schema/完整性断言。

**Out of Scope**:

- 不改 `provider: llm`（默认）路径、不改完整性/归档门判据；
- 不做 hook 的逐 AC 细粒度判定（hook 只有单个退出码 ⇒ 所有 AC 共享同一 status，如实记明）；
- 不改 `ADR-0068` D7 的 0-AC fail-closed 语义；不改 `cache_key` 隔离语义。

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **(A) `_hook_runner` 按 `parse_acs` 扇出每 AC 一条 verdict** | 单退出码映射到所有 AC 的 status；evidence 记 hook 命令与 exit code；reasoning 说明「hook exit N：所有 AC 共享 hook 判定」 | **推荐**：不外扩判据，让 hook 产物满足既有完整性契约；AC 解析复用 `parse_acs` 单一真源 |
| (B) 对 `provider=hook` 豁免完整性检查 | 在 `run_one_change` 与 `validate_cache_for_archive` 加 provider 分支 | **拒绝**：归档门是 shell 侧调用、不知 provider；会造第二套判据，且 cache 仍无 AC 映射（与 ADR-0068 D6 映射闭合相悖） |
| (C) 退役 `provider: hook` | 删配置面与测试 | **拒绝**：ADR-0036 已把它写进配置契约且有真实下游（ChipForge 类）；收益不成比例 |

**推荐 (A)**。

### 具体动作

1. `_hook_runner(change_name, project_root)`：先解析 proposal 的 AC 列表（`resolve_artifact_path` 同根 +
   `parse_acs`），对 `passed` / `failed` 为每条 AC 生成 `{ac_id, description, status, confidence,
   evidence:[{tool:"Bash", query:"tools/verify_change.sh <change>", result_summary:"exit <rc>"}],
   reasoning:"hook exit <rc>: ..."}`。**不得手拼 `hook-<change>`**。
2. `skipped`（hook 脚本缺失）与 `error`（exit 2+/超时）的落点在 AC 里钉死：skipped ⇒ pending（非 failed、
   非 passed）；error ⇒ `vstate=error`（aggregate rc 3），是否落 cache 在 AC 明确。
3. 更新 `tests/integration/test_rdd_verifier_hook_provider.bats`：exit 0 用例补 AC 段并断言 aggregate rc 0
   + cache 落盘 + verdict 覆盖 AC-N；exit 1 断言 cache 落盘且 `failed_acs` 含各 AC；0-AC 用例保留 pending。
4. 单测：`_hook_runner` 产物过 `validate_verdict_items` + `validate_verdict_completeness`，`ac_id` 全为
   `AC-\d+` 且与 `parse_acs` 输出逐一对应。

## Acceptance

- [ ] **带 AC 的 hook 成功路径**：fixture proposal 含 N 条 `## Acceptance` + `provider: hook` + `tools/verify_change.sh` exit 0 ⇒ `rddf rdd-verify` aggregate exit 0、状态 passed、verdict cache 落盘、`failed_acs == []`
- [ ] **带 AC 的 hook 失败路径**：同一 fixture hook exit 1 ⇒ aggregate exit 1、状态 failed、cache 落盘且 `failed_acs` 覆盖全部 AC，`reasoning` 含 gap/drift 关键词（`_classify_route` 可路由）
- [ ] **带 AC 的 hook error 路径**：hook exit 2（或超时）⇒ aggregate exit 3、状态 error（不得标 passed）
- [ ] **verdict 满足既有契约**：`_hook_runner` 产出的每一项过 `VERDICT_ITEM_SCHEMA`（含 `confidence` / `reasoning` / `evidence`），且 `validate_verdict_completeness(verdict, parse_acs(proposal))` 无 problems（**AC id 唯一真源 = `parse_acs`，无手拼 `hook-<change>`**）
- [ ] **0-AC 不回归（D7）**：proposal 无 `## Acceptance` ⇒ 状态 `pending`、不写 cache、归档门仍 fail-closed（既有 `test_align_gate_at_archive` 断言不变）
- [ ] **skipped 不误判**：hook 脚本缺失 + 带 AC proposal ⇒ 不得判 `failed`，也不得标 passed
- [ ] **hook 既有语义不回归**：`hook script outside tools/`、`SHA-based cache isolation`、`default-provider` 用例不回归
- [ ] **默认 llm 路径无 diff**：`provider` 缺省 / `llm` 的判定与测试完全不改
- [ ] **回归绿**：`bats tests/integration/test_rdd_verifier_hook_provider.bats`、`pytest tests/unit/test_rdd_verify_cmd.py tests/unit/test_rdd_verifier_protocol.py -q`、`./test.sh --gates` 全绿

## Capabilities

- **MUST**：`provider: hook` 产出的 verdict 与 `parse_acs` 的 AC 集一一对应（`AC-1..AC-N`），满足 `VERDICT_ITEM_SCHEMA` 与 `validate_verdict_completeness`。
- **MUST**：AC 解析复用 `parse_acs`（单一真源），不新增第二套 AC 命名/解析。
- **MUST NOT**：不得为让 hook 通过而放宽完整性/归档门判据，也不得给 `validate_cache_for_archive` 加 provider 豁免分支。
- **MUST NOT**：不得把 0-AC proposal 变成 pass（D7 仍 fail-closed / pending）。

## Impact

- 触及：`_lib/cli/rdd_verify_cmd.py`（`_hook_runner`）、`tests/integration/test_rdd_verifier_hook_provider.bats`、可能 `tests/unit/test_rdd_verify_cmd.py`。
- 不受影响：默认 `provider: llm` 路径、归档门 `validate_cache_for_archive`、`cache_key`、ADR-0068 D7。
- 风险：低（仅 opt-in 的 provider=hook，且该路径现状即坏）；唯一待定是 `skipped` / `error` 的落点（AC 中固定）。
- 回滚：单文件 revert。
