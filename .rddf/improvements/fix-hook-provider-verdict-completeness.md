---
优先级: P2
priority: P2
来源: "2026-12-22 归档 7 个 change 时发现的既有观察项（rdd-verify provider=hook + AC 完整性契约）"
阶段: phase-2
分类: quality-gate
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-22 归档） · 原记录：已批准（2026-12-22 · planner 审查通过 + 修订（metis 1 轮全采纳：3 处事实措辞纠偏 / spec delta 入 scope / skipped→pending 钉死 exit_code=2 / error 不写 cache / verdict_items 门接线裁决=不接线 / 测试矩阵 + 快照刷新）· metis 真审查 1 轮）"
生成时间: 2026-12-22
主题: 阶段步骤化执行
依赖: ADR-0034, ADR-0036, ADR-0045, ADR-0068
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# fix-hook-provider-verdict-completeness

**主题**: 阶段步骤化执行

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 3 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M-1 事实措辞：`evidence` 不在 `VERDICT_ITEM_SCHEMA` 的 JSON `required`（`protocol.py:64`：`ac_id` / `status` / `confidence` / `reasoning`）；它由 `validate_verdict_items` 对所有 status 语义强制 `len(evidence) >= 1`（`:346-347`） | **采纳**：Why 表与 AC-4 改写（结论不变：证据必填） |
| M-2 关键词消费者搞错：`_classify_route`（`rdd_verify_cmd.py:198-214`）只看 `failed_acs`、不读 reasoning；`GAP_KEYWORDS` 校验在 `validate_verdict_items`（`protocol.py:348-354`），失败分类在 `_lib/verifier/classify.py:17-42` | **采纳**：AC-2 改指正确消费者，并注明 `_classify_route` 口径 |
| M-3 AC id 来源：`parse_acs` 的 table 形式保留作者编号（可跳号，`protocol.py:121,143`），不保证 `AC-1..N` | **采纳**：正文/AC 统一为「`parse_acs` 返回的 `ac_id` 列表」，扇出不得 `range(1, N+1)` |
| M-4 推翻活 spec 却未列入：`openspec/specs/complete-project-yaml-config-gaps/spec.md:151-169` 明文写 `ac_id: hook-<change>`、`skipped = pass for backward compatibility` | **采纳**：spec delta 与 `_hook_runner` docstring 同步入 In Scope + AC |
| M-5 skipped→pending 未钉实现落点：`pending` 分支由 `rdd_verify_cmd.py:327` 的 `exit_code == 2` 触发（现状 skipped 返回 0 + 空 verdict ⇒ 带 AC 时被完整性判 failed） | **采纳**：钉死 skipped ⇒ `_hook_runner` 返回 `exit_code=2`；AC-6 断 `state=="pending"`、aggregate rc 0、不落 cache |
| M-6 error+AC 的 cache 行为未定 | **采纳**：钉死「error 不写 cache」+ 断言 |
| M-7 `validate_verdict_items` 未接入生产门（`run_one_change` / `validate_cache_for_archive` 只调 `validate_verdict_completeness`） | **采纳**：AC-4 明确为单测级契约；**不接线**（不改门判据，Out of Scope 保持） |
| M-8 测试矩阵缺口：超时（`hook_runner.DEFAULT_TIMEOUT_SECONDS=300` 硬编码、无 env override ⇒ 只能单测 monkeypatch `timeout=1`，见 `tests/unit/test_hook_runner.py:66`）、proposal 缺失、0-AC+exit1、跳号 AC、第二次命中 cache | **采纳**：动作 4/5 与测试矩阵 AC 补全 |
| M-9 改 improvement 正文须刷新语料快照（`tests/unit/test_generate_full_proposal_corpus.py`） | **采纳**：AC 增速快照刷新 + 具名 pytest 命令 |
| M-10 `cache_key`（`cache.py:86-119` / `hook_runner.py:81-96`）未接生产路径 ⇒ 「SHA-based cache isolation」只证 helper 回归 | **采纳**：Impact 写明已知限制，本稿不接线 |
| M-11 fail 路径 reasoning 编造关键词属伪造语义 | **采纳**：固定如实模板（含一个 `GAP_KEYWORDS` 词并注明「hook 单退出码，此关键词为路由兼容」） |

## 架构依据

- **ADR-0036** —— `project.yaml` 的 `verification.provider: hook` 是公开配置契约面
- **ADR-0045** —— rdd-verifier 自包含验证协议（默认 `provider: llm` 走 agent 侧验证）
- **ADR-0034** —— verifier verdict cache + 归档门
- **ADR-0068 D6/D7** —— ADR 验收映射闭合 + 0-AC fail-closed

## 范围

- In Scope：`_hook_runner` 产出的 verdict 项覆盖 proposal 的 AC 集（复用 `parse_acs`），满足
  `VERDICT_ITEM_SCHEMA` 与完整性检查；`_hook_runner` 的 skipped / error 落点钉死；同步
  `openspec/specs/complete-project-yaml-config-gaps/spec.md:151-169` 的旧断言与 `_hook_runner` docstring；
  补齐带 AC 段的 hook provider 测试。
- Out Scope：不改默认 `provider: llm` 路径；不改完整性/归档门判据（不加 provider 豁免，**不把
  `validate_verdict_items` 接进 `run_one_change`/归档门**）；不改 `ADR-0068` D7 的 0-AC fail-closed；
  不引入 hook 的逐 AC 细粒度能力；不接线 `cache_key`（见 Impact 已知限制）。

## Why

`verification.provider: hook` 与 verifier-v2 的「verdict 完整性」契约互斥：`_hook_runner` 产出的
verdict 只用一个伪 AC id（`hook-<change>`），而 `run_one_change` 用 proposal `## Acceptance`
解析出的 `AC-1..AC-N` 做覆盖度检查 ⇒ **只要 proposal 有 AC 段，hook 判定必然被完整性规则判负/丢 cache**。

证据链（2026-12-22 归档 7 个 change 时发现并实测复现）：

| 位置 | 事实 |
|---|---|
| `_lib/cli/rdd_verify_cmd.py:62-105`（`_hook_runner`） | pass/fail 都只产 1 条 verdict 项，`ac_id = f"hook-{change_name}"`（`:79`）；且缺 `VERDICT_ITEM_SCHEMA`（`_lib/verifier/protocol.py:62-73`）要求的 `confidence` / `reasoning`（JSON `required` = `ac_id/status/confidence/reasoning`，`:64`），`evidence` 由 `validate_verdict_items` 语义强制 ≥1 条（`:346-347`） |
| `_lib/cli/rdd_verify_cmd.py:321`（`run_one_change`） | `_, integrity_problems = validate_verdict_completeness(verdict, acs)`；`:335` `elif integrity_problems and exit_code == 0:` ⇒ `vstate = "failed"` |
| `_lib/cli/rdd_verify_cmd.py:358` | `if vstate != "pending" and not integrity_problems:` 才写 cache ⇒ 有完整性 problems 时 **hook 任何结论都不落 cache** |
| `_lib/verifier/protocol.py:363+`（`validate_verdict_completeness`） | 只比 `ac_id` 集合（`^AC-\d+$`）；`hook-<change>` 不匹配被忽略 ⇒ 对非空 AC 集必报 `missing AC-1`（自 `5a8bda0c` verifier-v2 完整性检查，2026-09-07 起） |
| 时间线 | `hook_runner` 接线 `13ac2177`（2026-09-03）→ 完整性检查 `5a8bda0c`（2026-09-07）⇒ 此后即失效；D7（`a8bdbcbc`，2026-12-22）再加 0-AC→pending |
| 测试盲区 | `tests/integration/test_rdd_verifier_hook_provider.bats:23` 的 setup proposal **无 `## Acceptance`**；exit 0 用例（`:61`）D7 后靠「0-AC→pending→rc0」**巧合**通过 —— 从未测过带 AC 段的 proposal（2026-12-22 给 exit 1 / exit 2 用例补 AC 段后才暴露） |
| 活 spec 冲突 | `openspec/specs/complete-project-yaml-config-gaps/spec.md:151-169` 明文要求 `ac_id: "hook-<change>"` 与 `skipped = pass`（本稿必须带 spec delta） |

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
  生成**每 AC 一条** verdict 项（`ac_id` 直接用 `parse_acs` 返回的 id，`status` / `confidence` /
  `evidence` / `reasoning` 齐备），使 hook provider 的产物满足 `VERDICT_ITEM_SCHEMA` 与完整性覆盖度；
- `skipped` / `error` 落点钉死：`skipped` ⇒ `_hook_runner` 返回 `exit_code=2`（走 `rdd_verify_cmd.py:327`
  的 pending 分支，0-AC 仍维持 D7）；`error` ⇒ `exit_code=3` 且**不写 cache**；
- synced spec delta：`openspec/specs/complete-project-yaml-config-gaps/spec.md:151-169` 的 4 个旧
  Scenario（`exit 0` / `exit 1` / `exit 2+` / `hook missing`）按新契约更新；`_hook_runner` docstring
  （`rdd_verify_cmd.py:68-72`）同步；
- 测试补齐带 AC 段的 hook provider 三态（exit 0 / 1 / 2）与 verdict schema/完整性断言、skipped/超时/跳号/缓存命中。

**Out of Scope**:

- 不改 `provider: llm`（默认）路径、不改完整性/归档门判据（**不把 `validate_verdict_items`
  接进 `run_one_change`/归档门**）；
- 不做 hook 的逐 AC 细粒度判定（hook 只有单个退出码 ⇒ 所有 AC 共享同一 status，如实记明）；
- 不改 `ADR-0068` D7 的 0-AC fail-closed 语义；不改 `cache_key` 隔离语义（也不接线它）；
- 不改 `vstate` 命名漂移（代码 `error` vs `skills/rdd-verifier/SKILL.md:278` `errored`）→
  `另案（backlog：verifier-state-errored-naming-drift）`。

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **(A) `_hook_runner` 按 `parse_acs` 扇出每 AC 一条 verdict** | 单退出码映射到所有 AC 的 status；evidence 记 hook 命令与 exit code；reasoning 说明「hook exit N：所有 AC 共享 hook 判定」 | **推荐**：不外扩判据，让 hook 产物满足既有完整性契约；AC 解析复用 `parse_acs` 单一真源 |
| (B) 对 `provider=hook` 豁免完整性检查 | 在 `run_one_change` 与 `validate_cache_for_archive` 加 provider 分支 | **拒绝**：归档门是 shell 侧调用、不知 provider；会造第二套判据，且 cache 仍无 AC 映射（与 ADR-0068 D6 映射闭合相悖） |
| (C) 退役 `provider: hook` | 删配置面与测试 | **拒绝**：ADR-0036 已把它写进配置契约且有真实下游（ChipForge 类）；收益不成比例 |

**推荐 (A)**。

### 具体动作

1. `_hook_runner(change_name, project_root)`：先解析 proposal 的 AC 列表（`resolve_artifact_path` 同根 +
   `parse_acs`），**逐条使用 `parse_acs` 返回的 `ac_id`**（不手拼 `hook-<change>`，不 `range(1, N+1)`），
   为每 AC 生成 `{ac_id, description?, status, confidence, evidence, reasoning}`：
   - `confidence`：固定常量（建议 `1.0`，在模块内定义具名常量并在 docstring 说明 hook 无置信度语义）；
   - `evidence`：`[{"tool": "Bash", "query": "tools/verify_change.sh <change>", "result_summary": "exit <rc>"}]`
     （与 `tests/unit/test_rdd_verify_cmd.py:176` 既有对象形状一致，≥1 条）；
   - `reasoning`：pass = `"hook exit 0: all ACs share the hook verdict"`；fail = 固定模板且含
     `GAP_KEYWORDS` 之一（`protocol.py:51`），并注明「hook 只有单个退出码，此关键词为路由兼容」。
2. skipped / error 落点钉死：
   - `skipped`（hook 脚本缺失）⇒ 返回 `{"exit_code": 2, "verdict": [], "failed_acs": [], "note": ...}`，
     由 `rdd_verify_cmd.py:327` 落到 `vstate="pending"`（0-AC proposal 仍先命中同一分支 ⇒ D7 不变）；
   - `error`（exit 2+/超时）⇒ 保持 `exit_code=3`；integrity 守卫（`:358`）下 verdict 为空 ⇒
     `integrity_problems` 非空 ⇒ **不写 cache**（断言）。
3. 同步文档与 spec delta：改 `openspec/specs/complete-project-yaml-config-gaps/spec.md:151-169` 的
   4 个 Scenario（`hook exit 0/1/2+`、`hook missing`）到新契约（`AC-<n>` 逐 AC、skipped→pending），
   同步 `_hook_runner` docstring `:68-72`（skipped 落点 / `failed_acs`）。
4. 集成测试 `tests/integration/test_rdd_verifier_hook_provider.bats`：exit 0 用例补 AC 段并断言
   aggregate rc 0 + cache 落盘 + verdict 覆盖 `parse_acs` 全集；exit 1 断言 cache 落盘且 `failed_acs`
   覆盖全部 AC；exit 2 断言 rc 3 + 无 cache；0-AC 用例保留 pending；补 skipped（带 AC）→ pending + rc 0。
5. 单测：`_hook_runner` 产物过 `validate_verdict_items` + `validate_verdict_completeness`；覆盖
   超时（monkeypatch `timeout=1`）、proposal 缺失、0-AC+exit 1、跳号 AC（table 形式 `| AC-2 | ... |`）、
   第二次 `rddf rdd-verify` 命中 cache 不重跑 hook。

## Acceptance

- [ ] **带 AC 的 hook 成功路径**：fixture proposal 含 N 条 `## Acceptance` + `provider: hook` + `tools/verify_change.sh` exit 0 ⇒ `rddf rdd-verify` aggregate exit 0、状态 passed、verdict cache 落盘、`failed_acs == []`；verdict 项覆盖 `parse_acs` 返回的 `ac_id` 集合
- [ ] **带 AC 的 hook 失败路径**：同一 fixture hook exit 1 ⇒ aggregate exit 1、状态 failed、cache 落盘且 `failed_acs` 覆盖全部 AC；每项 `reasoning` 含 `GAP_KEYWORDS` 词表内关键词（`validate_verdict_items` 通过、`classify_failure` 可路由）；注明 `_classify_route`（`rdd_verify_cmd.py:198-214`）只看 `failed_acs`、不读 reasoning
- [ ] **带 AC 的 hook error 路径**：hook exit 2（或超时，单测 monkeypatch `timeout=1`）⇒ aggregate exit 3、状态 error（不得标 passed）、**不写 verdict cache**（断言 cache 文件不存在）
- [ ] **verdict 满足既有契约（单测级）**：`_hook_runner` 产出的每一项过 `VERDICT_ITEM_SCHEMA`（`ac_id`/`status`/`confidence`/`reasoning` 齐备；`evidence` 为 `[{tool, query, result_summary}]` 对象数组且 ≥1 条），`validate_verdict_items` 与 `validate_verdict_completeness(verdict, parse_acs(proposal))` 无 problems；**AC id 唯一真源 = `parse_acs` 返回的 `ac_id` 列表（含 table 形式跳号），无手拼 `hook-<change>`**。说明：生产门（`run_one_change`/`validate_cache_for_archive`）**不调用** `validate_verdict_items`，本稿不接线 ⇒ 该项为单测级契约
- [ ] **0-AC 不回归（D7）**：proposal 无 `## Acceptance` ⇒ 状态 `pending`、不写 cache、归档门仍 fail-closed（含 hook exit 1 的 0-AC 场景仍为 pending 而非 failed）
- [ ] **skipped 不误判**：hook 脚本缺失 + 带 AC proposal ⇒ `_hook_runner` 返回 `exit_code=2` ⇒ `state == "pending"`、aggregate rc 0、**不落 cache**（不得判 failed、不得标 passed）
- [ ] **spec delta 与文档同步**：`openspec/specs/complete-project-yaml-config-gaps/spec.md:151-169` 四段旧断言更新为与实现一致（逐 AC `AC-<n>` + skipped→pending）；`_hook_runner` docstring（`rdd_verify_cmd.py:68-72`）同步
- [ ] **测试矩阵**：`tests/integration/test_rdd_verifier_hook_provider.bats` 覆盖带 AC 三态（exit 0/1/2）+ 0-AC（保留 pending）+ skipped；单测覆盖超时（monkeypatch）、proposal 缺失、0-AC+exit 1、跳号 AC、第二次 `rddf rdd-verify` 命中 cache 不重跑 hook
- [ ] **hook 既有语义不回归**：`hook script outside tools/`、`default-provider` 用例不回归；`cache_key` helper 回归通过（`tests/unit/` 中 `cache_key` 相关用例）
- [ ] **默认 llm 路径无 diff**：`provider` 缺省 / `llm` 的判定与 `tests/unit/test_rdd_verify_cmd.py` 不回归
- [ ] **门**：`bats tests/integration/test_rdd_verifier_hook_provider.bats`、`python3 -m pytest tests/unit/test_rdd_verify_cmd.py tests/unit/test_rdd_verifier_protocol.py tests/unit/test_hook_runner.py -q`、`./test.sh --gates` 全绿；改本 improvement 正文须同 commit 刷新语料快照（`python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`，`python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q` 绿）

## Capabilities

- **MUST**：`provider: hook` 产出的 verdict 与 `parse_acs` 的 AC 集一一对应（`AC-<n>` 逐条），满足 `VERDICT_ITEM_SCHEMA` 与 `validate_verdict_completeness`。
- **MUST**：AC 解析复用 `parse_acs`（单一真源），不新增第二套 AC 命名/解析。
- **MUST NOT**：不得为让 hook 通过而放宽完整性/归档门判据，也不得给 `validate_cache_for_archive` 加 provider 豁免分支。
- **MUST NOT**：不得把 0-AC proposal 变成 pass（D7 仍 fail-closed / pending）。

## Impact

- 触及：`_lib/cli/rdd_verify_cmd.py`（`_hook_runner` + docstring）、`openspec/specs/complete-project-yaml-config-gaps/spec.md`（:151-169 spec delta）、`tests/integration/test_rdd_verifier_hook_provider.bats`、可能 `tests/unit/test_rdd_verify_cmd.py`。
- 不受影响：默认 `provider: llm` 路径、归档门 `validate_cache_for_archive`、`ac_fingerprint`、ADR-0068 D7。
- 风险：低（仅 opt-in 的 provider=hook，且该路径现状即坏）；`skipped` / `error` 落点已在 AC 钉死。
- **已知限制**：`cache_key`（`_lib/verifier/cache.py:86-119`、`_lib/verifier/hook_runner.py:81-96`）在生产路径**从未被调用** ⇒ 「SHA-based cache isolation」只证明 helper 契约，不证明真实 provider 缓存隔离；本稿不接线。
- 回滚：单文件 revert（含 spec delta / 测试回退）。
