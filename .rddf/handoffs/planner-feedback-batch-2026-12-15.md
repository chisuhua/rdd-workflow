# 会话交接 — planner-feedback 批次（2026-12-15）

> 用途：新一轮会话的**上下文恢复**凭据。把本文 §4 的「提示词」整段贴给新会话即可。
> 写者：build agent（planner 角色，2026-12-15）

## 1. 状态快照

| 项 | 值 |
|---|---|
| 仓库 / 分支 | 仓库根（`git rev-parse --show-toplevel`）· `master` |
| HEAD | `dcd18ecb`（chore(planner): 归档 add-planner-feedback-schema-and-doctor） |
| 本批关键提交 | `89641526` 立项 3 份 · `5a2daac0` 迁移 5 份终态标记 · `204d4bc6` merge ① · `dcd18ecb` 归档 ① |
| sprint | `sprint-2026-12`；AUTO-SPRINT 表 55 行（**含已交付的历史行** —— 既有行为，backlog `planner-feedback-sprint-table-filter-delivered`） |
| 台账 | `improvement-approved.md` 已批准未实施 **17** 条 / 已实施 344 条；`improvement-suggestions.md` 仅剩 3 条已推迟 |
| pending | `rddf status` ⇒ **3**（全是已推迟：fix-lint-deferred-findings / fix-spec-backup-dir-unbounded-growth / v5-roadmap-auto-refresh-hook） |
| 残留 worktree / 分支 | **无**（① 的 worktree 与 `openspec/*` 分支已随归档清理） |
| 未提交改动 | **无**（工作区干净） |

### 本批 4 份提案的当前状态

| 提案 | 状态 | 落点 |
|---|---|---|
| `add-planner-feedback-schema-and-doctor` | ✅ **已归档**（2026-12-15） | 归档目录 `openspec/changes/archive/2026-12-15-add-planner-feedback-schema-and-doctor`；验收报告 `.rddf/reviews/add-planner-feedback-schema-and-doctor-verify.md`（AC 13/13 pass） |
| `add-planner-feedback-lifecycle-drive` | 🟡 立项完成，**未实施** | `openspec/changes/add-planner-feedback-lifecycle-drive/`（proposal / design / tasks / `.openspec.yaml`）· `.rddf/plans/add-planner-feedback-lifecycle-drive.md`（4 tasks） |
| `add-planner-feedback-kind-checks` | 🟡 立项完成，**未实施** | `openspec/changes/add-planner-feedback-kind-checks/`（同上）· `.rddf/plans/add-planner-feedback-kind-checks.md`（6 tasks） |
| `wire-builder-acfail-routing-to-planner-feedback` | 🟡 立项完成，**未实施** | `openspec/changes/wire-builder-acfail-routing-to-planner-feedback/`（同上）· `.rddf/plans/wire-builder-acfail-routing-to-planner-feedback.md`（6 tasks） |

三者状态一致：`current_phase=phase-1.5` · `approval_status=approved` · `plan_quality_status=valid` · `mode=worktree` · `execution_status=pending`。

## 2. 剩余任务清单

### A. 可直接开工（无阻塞）

| # | 任务 | 落点 | 备注 |
|---|---|---|---|
| A1 | **实现 ②** `add-planner-feedback-lifecycle-drive` | P2 建 worktree → 按 `.rddf/plans/add-planner-feedback-lifecycle-drive.md` 的 4 个 task 实施 → 验收 → P3 归档 | 新增 `_lib/planner_feedback_summary.sh`（arch 与 planner 两个 skill 共用）+ 两处一行调用 |
| A2 | **实现 ③** `add-planner-feedback-kind-checks` | 同上（6 tasks） | 依赖 A1 的可见面先落地（新增 6 条要先有可见面） |
| A3 | **实现 ④** `wire-builder-acfail-routing-to-planner-feedback` | 同上（6 tasks） | **依赖 ① 的保留规则**（条目要能存活过一次 recompute）；⚠ 见 §3 的跨 change 陷阱 |
| A4 | **存量清账**：221 条 `unmapped_proposal` | `rddf planner feedback --acknowledge/--resolve/--dismiss` 逐类处置 | **只能用 `dismiss`**（`resolve` 会在下一轮 compute 被复活成 `open`，`_lib/planner_feedback.py:558-562`）⇒ 清账是人工/agent 作业，自动代签 = 伪造状态面 |
| A5 | **补 capability spec** | 新建 capability（候选名 `planner-feedback-contract`） | 本批 4 个 change 都用 `skip_specs: true`（**无任何既有 capability spec 拥有 `.planner-feedback.json` 的契约面**）⇒ 契约面目前只由 schema 文件 + doctor category 承载 |

### B. 需要决策（不在本轮动手）

| # | 待决策 | 决策人 | 依据 |
|---|---|---|---|
| B1 | planner-feedback 是否可**阻断**阶段门 | architect（ADR 决策域） | `skills/rdd-arch/SKILL.md:156` 明写「仅 advisory，不阻断 arch-done 门控」；backlog `planner-feedback-gating-policy` |
| B2 | ADR-0043 §5 增补段（记录 `--accept-builder-source` 与 `VALID_KINDS` 增量的实装） | architect | ADR 已写决策，实现是补课；不补则文档与实现脱节 |
| B3 | **双根仓支持**（`STATE_ROOT != PROJECT_ROOT`） | 需先定 state_root 语义（ADR-0066） | `_lib/rdd_arch_status.py:20-21` 只认 `project_root/.rddf/state`；`_lib/builder_feedback_router.py:31` 写死 project_root；backlog `planner-feedback-state-root-dual-root` |
| B4 | **roadmap Status 词表**（非 active 取值） | architect / roadmap owner | `coverage_gap` 的 severity 因此定为 **info**；Status 恒 `active` ⇒ 「降级主题」无处可写；backlog `roadmap-theme-status-vocabulary` |
| B5 | **kind 词表单一真源**（4 处副本） | architect | planner `VALID_KINDS` / argparse `--kind choices` / `feedback_appender.VALID_KINDS`（**另一套命名空间**）/ schema enum；backlog `planner-feedback-kind-vocabulary-single-source` |
| B6 | ADR 状态解析口径（引用块风格） | architect | `adr_catalog._parse_frontmatter` 只认 YAML `---`，本仓 68 份 ADR 全用 `> **状态**:` ⇒ 状态全是「未知」；backlog `adr-catalog-adr-status-parse` |

### C. 范围外（已登记，不做）

`planner-feedback-into-state-category`（并入既有 `state` category）· `planner-feedback-in-handoff`（计数写进 `.planner-handoff.json`）· `planner-feedback-id-uniqueness`（`feedback_id` 重复）· `plan↔change 命名契约对齐` · `planner-feedback-sprint-table-filter-delivered`（AUTO-SPRINT 表列出已交付行）· `.rddf/handoffs/` 未登记进 `_lib/core/rddf_layout.py`（layout category 只报 **INFO** advisory，允许用户自建目录）。

### D. 上一批遗留（不在本批，但仍在 sprint）

13 项已批准的 spoke 对称性修复（`fix-doctor-state-schema-root` / `fix-arch-audit-adr-pattern-hardcoded` / `fix-layout-class-mismatch-missing-entry` / `fix-feature-view-active-fragment-no-change` / `fix-plan-tdd-archive-name-and-recency` / `add-review-debt-vocabulary-config` / `fix-doctor-review-debt-vendor-skip` / `add-ai-context-bootstrap-exclusion` / `fix-doctor-baseline-freshness-spoke-script` / `add-layout-user-check-handoff-dirs` / `sync-session-field-rename-propagation`（architect 前置）· `cleanup-rddf-session-residue`（architect 前置）· `fix-theme-doc-p0-source-contract-drift`）—— 执行序见 `.rddf/reviews/improvement-batch-review-2026-12-14.md`。

## 3. 跨 change 陷阱（新会话必读）

1. **④ 落地时必须同步扩展 schema 的 `kind.enum`**：① 建的 `_lib/schemas/planner_feedback_schema.json` 的 `kind.enum` 只有 4 种，且 ① 的 `test_enums_match_code_constants` 断言 **schema enum == `VALID_KINDS`**。④ 给 planner `VALID_KINDS` 加 `ac-fail` 后，**该断言会红**，除非 ④ 同批把 schema 的 enum 扩到 5 种（`test_required_set_equals_dataclass_required_fields` 不受影响 —— `kind` 是枚举字段不是 `FeedbackEntry` 字段）。
2. **worktree 里没有 `.rddf/state/`**（gitignored）⇒ 涉及真实 state 文件的断言（如 ① 的 AC-6「真实文件 0 findings」）在 worktree 里只能 **skip**；要拿真实证据需在**主仓**跑（本轮就是靠主仓实测才发现 `adr_fingerprint` 全是 null 的坑）。
3. **合入门顺序**：P3 归档前必须先 `git merge --no-ff openspec/<change>`（归档脚本只报不自动合）；本轮 ① 就是先 merge 再归档的。
4. **AC 归档门**要 `.rddf/state/verifier/.ac-verdict-<change>.json`（`codebase_commit` = **实现分支 tip**，不是 HEAD），且完整性校验要求 verdict 条目数 == proposal 的 AC 数（`ac_id` 形如 `AC-1`）。写两处：worktree（gate root）+ 主仓（state root）。
5. **`--recompute` 的损坏语义**：`compute_planner_feedback` **宽容**（不写盘），`recompute_planner_feedback` **fail-closed**（拒绝覆写损坏文件）—— 这是 ① 为满足既有测试 `test_compute_planner_feedback_handles_corrupted_feedback_file` 而做的取舍，④ 依赖它。
6. **④ 的 `current_change` 不能传 `ref_change` 自身**：`builder_feedback_router.py:19` 的比较在两者相同时**恒真** ⇒ AC-5 会真空；必须从 `openspec/changes/*/` 推导真实活跃 change。

## 4. 新会话提示词（整段贴过去）

```
你在**仓库根**（master 分支）接手一个已立项未实施的 OpenSpec change 批次。

## 先读这些（不要跳过）
1. `.rddf/handoffs/planner-feedback-batch-2026-12-15.md` —— 本交接凭据：状态快照 + 剩余任务清单 + 跨 change 陷阱
2. `.rddf/reviews/add-planner-feedback-schema-and-doctor-verify.md` —— 已归档那一份的验收报告（AC 判据 + 证据写法 + 两个实现期踩坑）
3. 三个待实施 change 的工件：
   - `openspec/changes/add-planner-feedback-lifecycle-drive/`（proposal.md / design.md / tasks.md / .openspec.yaml）
   - `openspec/changes/add-planner-feedback-kind-checks/`
   - `openspec/changes/wire-builder-acfail-routing-to-planner-feedback/`
   对应的实施计划在 `.rddf/plans/<同名>.md`（TDD 5 步，tasks 与 plan 一一对应）

## 你的任务（按此顺序）
① 实现 `add-planner-feedback-lifecycle-drive`：
   - `bash skills/rdd-builder/scripts/phase2_execute.sh add-planner-feedback-lifecycle-drive --auto-approve`（建 worktree）
   - 在 worktree 里按 `.rddf/plans/add-planner-feedback-lifecycle-drive.md` 的 4 个 task 实施（TDD 5 步：先写失败测试 → 跑 → 实现 → 跑 → 延后 commit）
   - 跑 `python3 -m pytest tests/unit/ -q`（基线 4091 passed / 4 skipped）与 `./test.sh --gates`（必须全绿）
   - 验收：逐条 AC 带工具证据 ⇒ 写 `.rddf/reviews/add-planner-feedback-lifecycle-drive-verify.md`
     + 用 `_lib/verifier/cache.py::verdict_cache` 写 `.rddf/state/verifier/.ac-verdict-<change>.json`
     （`codebase_commit` = `git rev-parse openspec/<change>` 的 tip；verdict 条目数 == proposal 的 AC 数）
   - P3：先 `git merge --no-ff openspec/<change>`（在主仓），再 `bash skills/rdd-builder/scripts/phase3_archive.sh <change> --auto-approve`
   - 归档后跑 `rddf migrate-improvement-status --apply`（写终态标记），并提交归档产物

② 依次实现 `add-planner-feedback-kind-checks`（6 tasks）与
   `wire-builder-acfail-routing-to-planner-feedback`（6 tasks），流程同上。
   ⚠ ④ 落地时**必须同步扩展** `_lib/schemas/planner_feedback_schema.json` 的 `kind.enum`
   （加 `ac-fail`），否则 ① 留下的 `test_enums_match_code_constants` 会红 —— 详见交接文档 §3.1。

## 硬约束
- 顺序依赖：③ 依赖 ② 的可见面；④ 依赖 ① 的保留规则（已就位）。所以 ②→③→④ 依次做。
- 每份 change 都要：worktree 内实施 + worktree 内提交（不在主仓提交实现）→ 主仓 merge → 归档 → 验收报告 + verdict cache。
- P2.5 是 HARD pause：归档前把验收结论给用户看，由用户拍板（不要用 --auto-approve 跳过）。
- 提交一次只放一条命令（`git add` 与 `git commit` 分两次调用）；本仓有 `.rddf/commit-gate.json` ⇒ 提交前两道验证门会自己跑（--gates + --quick）。
- 改 `.rddf/improvements/*.md` 后要刷新语料快照：`python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`（口径 = `git ls-files`，**先 git add 再刷新**）。
- 实施时若发现新事实（既有测试锁定旧行为、真实数据形态与 schema 不符等），**先回源码复核再改**，并在验收报告里写清「发现 → 处置」。
- 不要自作主张扩大范围；需要决策的问题（交接文档 §2.B 的 6 条）交给用户，不要自行拍板。

## 已知不要重做的事
- `.planner-feedback.json` 的 schema / doctor category / `_safe_summary` / 保留规则 / `--recompute` 单临界区：**① 已实现并归档**，不要重复实现。
- D1（planner `VALID_KINDS` 是否加 `ac-fail`）：**已裁决 = 加**（用户 2026-12-14 决定），别再问。
- 四个 change 的立项工件（proposal/design/tasks/plan）都已就位并提交，**不要重写**；需要改就按 §「实施阶段的新发现」停下路由。
```

## 5. 本轮遗留物（诚实登记）

| 项 | 说明 |
|---|---|
| `.rddf/handoffs/` 未登记进布局清单 | `_lib/core/rddf_layout.py::RDFF_LAYOUT` 是 `.rddf/` 的单一真源；新增目录未登记 ⇒ `rddf doctor --category layout` 会多 1 条 **INFO**（advisory，明确允许用户自建目录）。登记它需同步改 `RDFF_LAYOUT` + `tests/unit/test_rddf_layout.py`（**全量精确字典**断言）+ `docs/architecture/rddf-layout.md`（已漂移的第二份副本）⇒ 成本大于收益，故**本轮不做**，留给后续 |
| 三个 change 的 `.rddf/state/builder/*.json` 停在 phase-1.5 | 正常的「立项完成待实施」态，不是悬挂 |
| 17 条已批准未实施 | 13 条来自上一批（spoke 对称性修复），4 条来自本批（① 已归档）⇒ 实际待实施 **16** 条 |
