---
优先级: P1
priority: P1
来源: "2026-12-24 归档实测（本批 4/4 change：fix-v4-recommender-ladder-routing / fix-v4-phase-status-handoff-read / fix-deferral-registration-noise / fix-planner-handoff-objective-drift 归档时均触发）：归档门两条非阻断 warning 失真 —— ① change_alignment 把「design.md 缺失导致的 3 项 skipped」合并写成「引用为空（missing design.md / tasks.md）」；② verifier contract 读 iteration.json 的 verification 登记（rdd-verifier skill 路径不写它）⇒ 在 AC 门刚 ♻️ 复用同一份新鲜 verdict cache 的同一时刻仍报「verification missing: rdd-verifier not run (legacy fallback)」"
阶段: phase-2
分类: 架构治理
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-25 归档） · 原记录：已批准（2026-12-24 · planner 审查通过 + 修订（metis 1 轮全采纳 22 条：根因纠偏为「design.md 缺失」而非无 ADR 引用 / 选方案 α 如实按缺失输入分列（β 降级需 ADR-0068 D3 修订，另案）/ 契约同步（spec delta + 点名既有测试）/ 保留机器 token `verification missing:` / 单一 cache 判据（commit tip + 完整性 + 无 failed AC，不用 ac_fingerprint）/ exit code 矩阵 AC / worktree 双路径 + rdd-quick 回归）· metis 真审查 1 轮）"
生成时间: 2026-12-24
主题: 编排能力完善
依赖: ADR-0068（D2/D3 archive alignment 门 + skipped 显式态）、ADR-0035（verifier archive gate / verdict cache）、ADR-0034（rdd-verifier 自包含验证回环）、ADR-0065（P0 生成器 / design.md 归属）
roadmap_ref:
  project_id: 编排能力完善
  phase: phase-2
---

# fix-archive-warning-signal-truth

**主题**: 编排能力完善

**delta**: modified align-gate-at-archive
**语义要求**: archive-gate-change-alignment | The archive gate SHALL run `ChangeAlignmentReport.verify` on the authoritative artifact root (worktree first, main repo fallback) before the `FORCE_ARCHIVE_INCOMPLETE` early return; that bypass SHALL be audited. Missing `design.md` / `tasks.md` SHALL be reported as `skipped` (visible in `warnings` + `detail.severity="skipped"`, escalated to a block under `STRICT_CHANGE_GATE=yes`); the stderr notice SHALL name the skipped checks and the missing input file(s) truthfully (e.g. `design.md` when only design.md is missing) and SHALL NOT emit the merged 「引用为空（missing design.md / tasks.md）」 wording. | missing input is visible, not a silent pass | a change has no `design.md` (or no `tasks.md`) and the archive alignment gate runs | the check reports `severity="skipped"`, stderr lists the skipped checks together with the missing input file name with no merged 「missing design.md / tasks.md」 wording, and under `STRICT_CHANGE_GATE=yes` the archive gate returns 1

## metis 结论（planner 阶段固定审查者 · 批外 1 轮 · 覆盖本批 2 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| A-1 | 隐藏意图：两门不要依据两套验证记录判断；`design.md` 缺失若对每个 v4 change 都触发，应「不再为常态发出误报」或说明 design.md 非必需 | **采纳**：根因纠偏（见 A-3）；本稿选 α（如实分列），β（降级为常态不告警）涉及 ADR-0068 D3 口径修订 ⇒ 写进 Out of Scope「另案」 |
| A-2 | 严格/默认模式对「未验证」的行为语义应可预测（exit code 矩阵） | **采纳**：新增 AC-3（4 格 exit code 矩阵）+ AC-2b |
| A-3 | **根因错位**：`change_alignment.py:207-283,373-383` 的 skipped 仅在 `design.md` 缺失时触发（3 项：change_adr_refs_valid / change_no_contradiction / adr_verification_mapping）；`change_task_traceability` 仅在 `tasks.md` 缺失时 skipped ⇒ 本批 skipped 集合恰为前 3 项 = **design.md 缺失、tasks.md 在**，不是「无 ADR 引用」 | **采纳**：全文重写根因（Why / 架构依据 / 来源 / AC-1 fixture 全部改正）；`skills/rdd-builder/SKILL.md:53` 明确 design.md 不由 builder 生成 ⇒ v4 change 归档时 design.md 恒缺失 |
| A-4 | 「同一份 verdict cache freshness 判据」指哪一份不清楚（AC 门 / `is_cache_fresh` / `check_archive_readiness` 三者不同） | **采纳**：写死判据 = `codebase_commit == openspec/<change> 分支 tip` + `validate_cache_for_archive` 完整性 + 无 failed AC；**不使用** `ac_fingerprint`（与 AC 门一致）；显式写进 Capabilities「单一判据、不新造第四套」 |
| A-5 | fresh 回退是否要求完整性 + 无 failed AC | **采纳**：要求（两者都满足才 `READY`）；新增 AC-2b（fresh 但 verdict 长度 ≠ AC 数 / 有 failed AC ⇒ 非 READY） |
| A-6 | 文案与既有契约冲突：`openspec/specs/align-gate-at-archive/spec.md:13-22` 要求「引用为空」；`test_align_gate_at_archive.py:205` / `test_archive_alignment_gate.bats:24-31` 断言同一文案 | **采纳**：In Scope 增加 spec delta（MODIFIED `align-gate-at-archive`）+ 同 change 更新这两处测试；AC-4 点名 |
| A-7 | 文案改动会打断 `archive.sh:751` 的子串判定 `*"verification missing"*`（默认模式会被误升级为阻断）；`test_archive_gate_verifier.py:71` 断言 reason 含 `"missing"` | **采纳**：保留稳定机器 token `verification missing:` 前缀不变，人类可读后缀如实；`archive.sh:751` 子串判定不动；AC-2/AC-4 显式钉住该 token |
| A-8 | 未区分「change 不在 iteration.json」与「verification: null」；`verification` 存在但陈旧/失败的分支未处理 | **采纳**：缓存回退只在 `find_change_verification` 返回 None（两种情形同判，不靠文案区分）；`verification` 存在但陈旧/失败 ⇒ 维持现有阻断/警告路径（写进 Out of Scope「维持现状」） |
| A-9 | 别改 `ChangeAlignmentReport.detail` 结构与 4 个 check 的返回签名（`(bool, Optional[str])` 第二元素是 severity） | **采纳**：在 `archive_alignment_cmd.py` 做「检查名 → 缺失输入」映射（3 个 ADR 映射检查 ⇒ design.md；traceability ⇒ tasks.md）；不动 detail 结构与 check 签名 |
| A-10 | 「对齐 resolver」不得在 `archive_gate.py` 写第四套判定 | **采纳**：复用 `_lib/verifier/cache.py`（`read_verdict_cache` / `validate_cache_for_archive`）与 `resolve_branch_tip`；cache 根查找顺序与 AC 门一致（gate root → state root） |
| A-11 | 不得把 `verification is None` 静默变成 `ready=True`；无 cache 时严格模式仍阻断、默认仍显式 warning | **采纳**：AC-3 矩阵 + Capabilities MUST NOT |
| A-13 | 缺「既有契约同步」AC | **采纳**：AC-4（spec delta + 点名测试） |
| A-14 | 缺 exit code 矩阵 AC（含「严格 + fresh cache ⇒ 0 无 warning」「默认 + fresh cache ⇒ 0 无 warning」正向格） | **采纳**：AC-3 四格矩阵；AC-2 改正向断言（`archive_gate check` 输出 `READY` 且 exit 0） |
| A-16 | 缺 worktree/state-root 双路径 AC；`rdd-quick` closeout（`quick_closeout.sh:308`）也调 `verifier_contract_check` | **采纳**：AC-5（cache 只在 state root 仍能回退命中）+ AC-4 加 rdd-quick closeout 回归 |
| A-17 | 缺稳定 token / 消费者断言 | **采纳**：见 A-7；AC-2 断言失败路径仍含 `verification missing:`；`test_archive_gate_verifier.py:71` 的 `"missing" in reason` 保持成立 |
| A-18 | AC-4 测试清单太笼统 | **采纳**：点名 `test_align_gate_at_archive.py` / `test_archive_gate_verifier.py` / `test_change_alignment*.py` / `test_archive_alignment_gate.bats` / `test_archive_gate*.bats` / `test_verifier*.py` |
| A-19/A-20/A-22 | 边界：iteration.json 缺失/损坏、change 无条目、verification `{}`、branch 不存在但 cache 在、ac_fingerprint 不匹配、多 root 缓存优先级、`SKIP_VERIFIER_CONTRACT`/`FEATURE_ARCHIVE_GATE=hard`/`STRICT_CHANGE_GATE` 组合、空 design.md 不算 skipped | **采纳**：写进「具体动作 4」的守卫测试面与边界段；空 design.md（空串非 None）行为不变写明 |
| A-21 | `rdd-quick` closeout 可能被回退逻辑改变行为 | **采纳**：见 A-16 回归覆盖 |
| A-12 | AC-1 fixture 前提错（无 ADR 引用不会 skip） | **采纳**：AC-1 改为三 fixture（有 design.md 无引用 ⇒ 无 skipped 行；缺 design.md ⇒ 3 项 + 「缺 design.md」；缺 tasks.md ⇒ traceability + 「缺 tasks.md」） |

## 架构依据

- **ADR-0068 D3**：缺失输入（design.md / tasks.md）是**显式 skipped 态**（`severity="skipped"` 进 `detail` + `warnings`，strict 模式下进 `failed_checks`）—— **不是**静默通过。
- **`_lib/change_alignment.py:207-283, 373-383`（已核对）**：`change_adr_refs_valid` / `change_no_contradiction` / `adr_verification_mapping` **只在 `design.md` 缺失时**返回 `"skipped"`（无 ADR 引用时返回 `(True, None)`）；`change_task_traceability` 只在 `tasks.md` 缺失时 `"skipped"`。本批 skipped 恰为前 3 项 ⇒ **design.md 缺失、tasks.md 在**。
- **`skills/rdd-builder/SKILL.md:53`**：`design.md` **不由 rdd-builder 生成**（executing agent 可写但不强制）⇒ v4 的 P0 生成 change 默认没有 design.md ⇒ 3 项 skipped 在每个 v4 change 归档时恒触发。
- **`_lib/cli/archive_alignment_cmd.py:37-42`**：把所有 `severity=="skipped"` 的检查拼成固定文案「引用为空（missing design.md / tasks.md）」—— 实测仅缺 design.md 却写成两者皆缺。
- **ADR-0035 / ADR-0034 + `_lib/verifier/archive_gate.py:110 find_change_verification`**：读 `iteration.json::changes[].verification`；该字段唯一写者是 `rddf rdd-verify` CLI（`_lib/cli/rdd_verify_cmd.py::update_iteration_summary`）；rdd-verifier skill Step 5 路径只写 verdict cache（`.ac-verdict-<change>.json`）+ `.ac-verification.jsonl` ⇒ 实测本批 4/4 change 归档后 `verification: null`。
- **`_lib/archive.sh:733-754`**：`verifier_contract_check` 走 `archive_gate check` ⇒ `find_change_verification is None` ⇒ `"verification missing: rdd-verifier not run"`；:751 用子串 `*"verification missing"*` 判 legacy fallback。

## 范围

**In Scope**:

- `_lib/cli/archive_alignment_cmd.py`：skipped 提示**如实**按「缺失输入」分组/逐项列（检查名 + 缺失文件），不再输出合并文案「missing design.md / tasks.md」；不动 `ChangeAlignmentReport.detail` 结构与 4 个 check 的返回签名；
- **契约同步**：`openspec/specs/align-gate-at-archive/spec.md`（「引用为空」条目出 MODIFIED delta）+ 同 change 更新 `tests/unit/test_align_gate_at_archive.py:205` 与 `tests/integration/test_archive_alignment_gate.bats:24-31`；
- `_lib/verifier/archive_gate.py`：`find_change_verification is None` 时回退读 verdict cache，判据 = `codebase_commit == 分支 tip` **且** `validate_cache_for_archive` 完整性 **且** 无 failed AC（**不用** `ac_fingerprint`）；fresh 完整 ⇒ READY / exit 0 / 不打 warning；否则维持未验证路径且**保留** `verification missing:` 机器 token；
- `_lib/archive.sh` 的 `verifier_contract_check` legacy fallback / strict 分支按新结果对齐（子串 token 不变；`RDDF_REQUIRE_VERIFIER_CONTRACT=yes` 时无 fresh 完整 cache ⇒ 阻断）；
- 守卫测试（AC-1..AC-5 全部覆盖，含边界与 exit code 矩阵）。

**Out of Scope**:

- **不**把 design.md 缺失降级/免警（方案 β：需修订 ADR-0068 D3 + `align-gate-at-archive` spec 的 skipped 显式态口径 ⇒ 属 architect 面，**不在本稿范围**）；
- 不改 `change_alignment` 4 项检查的**判据**与返回签名、不改 `detail` 结构；
- 不改 AC 归档门的**阻断**语义（`STRICT_AC_GATE`、verdict cache 的 `ac_fingerprint` 判据）；
- `verification` 字段**存在**但陈旧/失败时的既有路径**维持现状**（不在本稿改）；
- 不改 `iteration.json` schema；不新增 `iteration.json::verification` 的第二写入口（single writer 仍是 `rddf rdd-verify` CLI）；
- 不改 `design.md` 的生成流程（是否让 P1 生成 design.md 属另一 change）；
- 不动治理面（`~/.config/opencode/**`）。

## Why

**症状：归档门两条非阻断 warning 说假话 / 自相矛盾 —— 本批 4/4 change 命中。**

实测（2026-12-24，C1–C4 归档输出逐条相同）：

```
⚠️  change_alignment: 引用为空（missing design.md / tasks.md）— change_adr_refs_valid, change_no_contradiction, adr_verification_mapping
⚠️  verifier contract: verification missing: rdd-verifier not run (legacy fallback, set RDDF_REQUIRE_VERIFIER_CONTRACT=yes to enforce)
♻️  Reusing verifier verdict cache (commit 42999beddd...)
```

- **第一条（根因 = design.md 缺失，不是无 ADR 引用）**：`design.md` 在 v4 不由 rdd-builder 生成（`SKILL.md:53`）⇒ 归档时 `design.md` 缺失 ⇒ `change_adr_refs_valid` / `change_no_contradiction` / `adr_verification_mapping` 三项返回 `skipped`（`tasks.md` 存在，`change_task_traceability` 不 skip）。CLI 把 3 个 skipped 名拼成固定文案「引用为空（**missing design.md / tasks.md**）」⇒ 把「只缺 design.md」说成「两个文件都缺」⇒ 读者会去找一个并不缺的 `tasks.md`。
- **第二条（两门口径不同源）**：`archive.sh:733-754` 的 contract 判定读 `iteration.json::changes[].verification`；只有 `rddf rdd-verify` CLI 写该字段，而本批走 rdd-verifier skill 的 Step 5 路径（只写 verdict cache + audit jsonl）⇒ 4/4 change 归档后 `verification: null`。**同一轮归档里 AC 门已 ♻️ 复用同一份 verdict cache（`codebase_commit` == 分支 tip）**，contract 门却报「rdd-verifier not run」。

后果：两条 warning 都与事实不符 / 自相矛盾，且都是非阻断 ⇒ 长期训练用户忽略告警（告警疲劳）。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **(A) 文案如实分列 + contract 门回退到与 AC 门同一份 cache 判据，保留稳定 token** | 两处都在读侧修 | **推荐**：不改 ADR/契约语义、不新增写入口；严格模式语义不变（无 fresh 完整 cache 仍阻断） |
| (B) 把「design.md 缺失」定为 v4 常态、不再告警（或降为 info） | 消除常态噪声 | **不在本稿**：需修订 ADR-0068 D3（skipped 显式态）+ spec `align-gate-at-archive` ⇒ 属 architect 面；本稿不做 |
| (C) 让 rdd-verifier skill Step 5 同步写 `iteration.json::verification` | 写入侧补 | 拒绝：新增第二写入口（single writer 是 `rddf rdd-verify` CLI）；skill 是文本指引，无法保证 |

**推荐 (A)**。原候选「只改文案（保留 `rdd-verifier not run` 文案）」被否：cache 新鲜时该断言本身是错的 ⇒ 必须读 cache 对齐。

### 具体动作

1. `_lib/cli/archive_alignment_cmd.py`：skipped 提示改为按缺失输入分组/逐项（`检查名 → 缺失输入`：`change_adr_refs_valid` / `change_no_contradiction` / `adr_verification_mapping` ⇒ `design.md`；`change_task_traceability` ⇒ `tasks.md`），不再出现合并文案「missing design.md / tasks.md」。
2. 契约同步：`openspec/specs/align-gate-at-archive/spec.md` 出 `## MODIFIED Requirements` delta（「引用为空」条目改为如实描述），同 change 更新 `tests/unit/test_align_gate_at_archive.py:205`、`tests/integration/test_archive_alignment_gate.bats:24-31`。
3. `_lib/verifier/archive_gate.py`：`find_change_verification is None` 时，用与 AC 门同一组既有函数（`resolve_branch_tip` + `read_verdict_cache` + `validate_cache_for_archive`；cache 根查找顺序 gate root → state root）判 `fresh & 完整 & 无 failed AC` ⇒ 视为已验证（READY / exit 0 / 不打 warning）；否则走失败路径且 `reason` 仍以 `verification missing:` 开头，人类可读后缀如实说明（无 cache / cache 不新鲜 / 不完整）。
4. `_lib/archive.sh`：legacy fallback 子串判定（`:751`）与 strict 分支不动；严格模式下仅 fresh+完整 cache 放行。
5. 守卫测试（点明）：
   - 对齐门：fixture A 有 design.md 且无 ADR 引用 ⇒ 无 skipped 行；fixture B 缺 design.md + tasks.md 在 ⇒ 列 3 项 + 「缺 design.md」；fixture C design.md 在 + 缺 tasks.md ⇒ 列 `change_task_traceability` + 「缺 tasks.md」；任一 fixture 均不含「missing design.md / tasks.md」；
   - contract：fresh+完整 cache + registry null ⇒ `archive_gate check` 输出 `READY`（exit 0）、输出不含 `rdd-verifier not run`；fresh 但 verdict 长度 ≠ AC 数 / 有 failed AC ⇒ 非 READY（AC-2b）；
   - exit code 矩阵：默认无 cache 无 registry ⇒ 0 + warning；严格 + 无 fresh cache ⇒ ≠ 0；严格 + fresh 完整 ⇒ 0 无 warning（AC-3）；
   - 边界：iteration.json 缺失/损坏、change 无条目、verification `{}`、branch `openspec/<change>` 不存在但 cache 在、cache schema 不可读、多 root 缓存优先级、空 design.md（空串非 None，不 skip）、`STRICT_CHANGE_GATE=yes` + skipped 仍失败、`SKIP_VERIFIER_CONTRACT=yes`；
   - `rdd-quick` closeout（`_lib/quick_closeout.sh:308`）回归；worktree 下 cache 只在 canonical state root 时仍能回退命中；
   - 既有测试全绿（点名）：`tests/unit/test_align_gate_at_archive.py`、`tests/unit/test_archive_gate_verifier.py`、`tests/unit/test_change_alignment*.py`、`tests/integration/test_archive_alignment_gate.bats`、`tests/integration/test_archive_gate*.bats`、`tests/unit/test_verifier*.py`。

## Acceptance

- [ ] **AC-1（skipped 文案如实）**：fixture B（缺 design.md、tasks.md 在）⇒ stderr 列出 3 项 skipped 检查名并说明缺 `design.md`（不出现 `tasks.md`）；fixture C（缺 tasks.md）⇒ 列出 `change_task_traceability` 并说明缺 `tasks.md`；两者均**不含**合并文案「missing design.md / tasks.md」；fixture A（design.md 在、无 ADR 引用）⇒ 无 skipped 行
- [ ] **AC-2（contract 回退 · 正向）**：registry `verification: null` + fresh 且完整 verdict cache（`codebase_commit` == 分支 tip）⇒ `archive_gate check` 返回 `READY`、exit 0、输出不含 `rdd-verifier not run`；失败路径仍保留稳定机器 token `verification missing:`
- [ ] **AC-2b（完整性/failed AC）**：fresh（commit 匹配）但 verdict 长度 ≠ AC 数 或含 failed AC ⇒ 判**非** READY（走未验证路径）
- [ ] **AC-3（exit code 矩阵）**：① 默认模式 + 无 registry 无 cache ⇒ exit 0 + warning；② 严格模式（`RDDF_REQUIRE_VERIFIER_CONTRACT=yes`）+ 无 fresh cache ⇒ exit != 0；③ 严格模式 + fresh 完整 cache ⇒ exit 0 且无 warning；④ 默认模式 + fresh 完整 cache ⇒ exit 0 且无 warning
- [ ] **AC-4（契约同步 + 回归）**：`align-gate-at-archive` spec delta 落地 + `archive-gate-verification` 的 ADDED requirement（verifier contract 回退判据）落地；`test_align_gate_at_archive.py` / `test_archive_alignment_gate.bats` 同步更新；点名既有测试全绿；`STRICT_CHANGE_GATE=yes` + skipped 仍失败（gate exit != 0）；`rdd-quick` closeout 回归绿
- [ ] **AC-5（worktree 双路径）**：cache 只在 canonical state root、`tasks_root` 为 worktree 时，contract 回退仍命中（与 AC 门查找顺序一致）
- [ ] **AC-6（门）**：`python3 -m pytest tests/unit/ -q` 绿 + `./test.sh --gates` 绿

## Capabilities

- **MUST**：归档对齐门的 skipped 提示必须给出「被跳过的检查名 + 缺失的输入文件」，不得合并误报「missing design.md / tasks.md」。
- **MUST**：verifier contract 回退判据 = `codebase_commit == openspec/<change> 分支 tip` 且 `validate_cache_for_archive` 完整性通过 且 无 failed AC（**不新造第四套**判据；复用 `_lib/verifier/cache.py`；与 AC 门同一 cache 根查找顺序）。
- **MUST**：失败路径保留机器可读 token `verification missing:`（`archive.sh:751` 的 legacy fallback 子串判定依赖它）。
- **MUST**：`RDDF_REQUIRE_VERIFIER_CONTRACT=yes` 时无 fresh 完整 cache 仍阻断。
- **MUST NOT**：不得新增 `iteration.json::verification` 的第二写入口（single writer 仍是 `rddf rdd-verify` CLI）。
- **MUST NOT**：不得把 `verification is None` 静默视为 `ready=True`（无 cache/不完整/过期 ⇒ 仍警告或阻断）。
- **MUST NOT**：不改 `change_alignment` 检查判据、不改 AC 归档门阻断语义、不改 `iteration.json` schema。

## Impact

- 触及：`_lib/cli/archive_alignment_cmd.py`、`_lib/verifier/archive_gate.py`、`_lib/archive.sh`（若需微调）、`tests/unit/`、`tests/integration/`、`openspec/specs/align-gate-at-archive/spec.md`（经 change spec delta）。
- 不受影响：`change_alignment` 判据、AC 归档门阻断、iteration schema、dashboard/monitor/guide、治理面。
- 风险：中 —— ① 文案改动会打断既有断言（已列 A-6 契约同步与 A-7 稳定 token）；② 回退读 cache 引入的 root 查找顺序必须与 AC 门一致（AC-5 钉住）；③ `rdd-quick` closeout 走同一函数（AC-4 回归）。
- 关联：与 `fix-proposal-why-length-warning` 同批归档实测，无代码依赖、可并行。
- 回滚：`archive_alignment_cmd.py` + `verifier/archive_gate.py`（+ `archive.sh` 若改）revert；spec delta 随 change 回滚。
