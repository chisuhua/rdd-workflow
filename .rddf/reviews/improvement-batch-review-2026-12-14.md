# 改进提案批次审查（2026-12-14）—— `rddf status` 待办池 16 项

> 角色：planner（主会话 `general`，按 planner 内置流程执行；rdd-workflow 增强层已安装，固定审查者 = metis）
> 范围：`rddf status` Mode A「Improvement proposals」列出的 **16** 项待办
> 产出：本报告 + 13 份草稿的「metis 结论」/「planner 复核」段 + 3 份草稿的事实修订 + 台账修正 + 优先级排期（`roadmap_ref` + sprint）
> 日期：2026-12-14

---

## 1. 结论速览

| # | 提案 | 原优先级 | 判定 | 处理 | 排期 |
|---|---|---|---|---|---|
| 1 | `fix-doctor-state-schema-root` | P1 | **批准**（事实全部核实） | 已批准 | phase-4 · P1 |
| 2 | `fix-arch-audit-adr-pattern-hardcoded` | P1 | **批准 + 修订**（危害收窄 / 单一发现函数 / `latest` 断言 / AC-3 重写） | 已批准 | phase-4 · P1 |
| 3 | `fix-layout-class-mismatch-missing-entry` | P2 | **批准 + 修订**（门的数据源写死 / 新增「双报变单报」判据） | 已批准 | phase-4 · P2 |
| 4 | `fix-plan-tdd-archive-name-and-recency` | P2 | **批准 + 修订**（recency 收敛为 creation / 边界门替换长度门 / active 优先） | 已批准 | phase-4 · P2 |
| 5 | `add-review-debt-vocabulary-config` | P2 | **批准 + 修订**（**落点冲突已解**：`.rddf/config` → 顶层清单） | 已批准 | phase-4 · P2 |
| 6 | `add-ai-context-bootstrap-exclusion` | P2 | **批准 + 修订**（**落点改 `project.yaml` / 砍掉 `external`**） | 已批准 | phase-4 · P2 |
| 7 | `fix-doctor-review-debt-vendor-skip` | P2 | **批准 + 修订**（名字枚举定案 / 顺序契约 / 正向对照替换变异测试） | 已批准 | phase-4 · P2 |
| 8 | `fix-feature-view-active-fragment-no-change` | P2 | **批准 + 修订**（两处前缀副本同改 / 新增收敛路径判据） | 已批准 | phase-4 · P2 |
| 9 | `fix-doctor-baseline-freshness-spoke-script` | P3 | **批准 + 修订**（三选一收敛为 opt-in 单一开关） | 已批准 | phase-4 · P3 |
| 10 | `add-layout-user-check-handoff-dirs` | P3 | **批准 + 修订**（定案源码登记 / 三处同步 / anti-drift 测试） | 已批准 | phase-4 · P3 |
| 11 | `cleanup-rddf-session-residue` | P3 | **批准（条件）**（metis 已审；AC-4 需 architect 裁决；AC-2 须连带删 bats） | 已批准 | phase-1 · P3 |
| 12 | `sync-session-field-rename-propagation` | P2 | **批准（条件）**（metis 已审；AC-2 需 architect 裁决） | 已批准 | phase-1 · P2 |
| 13 | `fix-theme-doc-p0-source-contract-drift` | P3 | **批准 + 提级 P2**（metis 已审；漂移陈述与被强制契约相反且无门可查） | 已批准 | phase-1 · P2 |
| 14 | `fix-lint-deferred-findings` | P2 | **维持推迟 + 修订**（发现数已随 ruff 版本漂移，AC-1 不可复现） | 已推迟 | — |
| 15 | `fix-spec-backup-dir-unbounded-growth` | P3 | **维持推迟**（重估条件复核：未触发） | 已推迟 | — |
| 16 | `v5-roadmap-auto-refresh-hook` | P3 | **维持推迟**（v5 触发条件未到） | 已推迟 | — |

**合计**：13 项批准（8 项带修订、2 项带 architect 前置、1 项提级）、3 项维持推迟、0 项拒绝、0 项作废。
**另修 1 处机制缺陷**（排期步骤中发现，见 §5 L6）：`_lib/planner_sync.py` 只读英文 `priority` 键 ⇒ sprint 表的 Priority 列对全池（353/378 用中文 `优先级`）恒显 `P2`。

---

## 2. 审查方法

1. **逐份通读** 16 份草稿全文（不是只看 front matter）。
2. **事实核验**（不采信草稿自述）：对每条 `file:line` 引用回源码核对；metis 提出的 8 条**载荷性**结论（落点冲突 / `:78` 恒死 / gate 正确性 / `adr_pattern` 必填 / 精确字典测试 / 行尾注释语义 / `archived - active` / 前缀正则两份副本）**逐条独立复核**，其余标注为「未独立复核」。
3. **固定审查者 metis**（planner 阶段流程义务）：对 **10 份未审草稿**（2026-12-14 spoke 反馈批）做**批量 1 轮** gap 分析；3 份已审（`cleanup-rddf-session-residue` / `sync-session-field-rename-propagation` / `fix-theme-doc-p0-source-contract-drift`）已有 metis 结论段，不重复计轮。
4. **台账交叉核对**：逐行比对 `improvement-suggestions.md` / `improvement-approved.md` 与 `.rddf/improvements/*.md` 的 front matter。
5. **排期**：`rddf planner attach`（`roadmap_ref` 单一写方）+ `rddf planner advance-sprint` + `rddf planner sync --apply`。

---

## 3. 事实核验明细（planner 实测，2026-12-14）

| 提案 | 核验结论 |
|---|---|
| `fix-doctor-state-schema-root` | ✅ `state_schema_check.py:202` 确为 `resolve_real_lib_path(f"schemas/{schema_name}", project_root=project_root)`；`path_resolver.py:32-44` 语义 = `<project_root>/_lib/<relative>` ⇒ spoke 无 `_lib/` ⇒ except 分支报 `schema X not found` 并 `continue` ⇒ **state 文件从未被 schema 校验过**。⚠ **新增发现（metis M1-2，已独立复核）**：同文件 `:78` 的 `_check_schema_version_metadata` 调 `resolve_real_lib_path("schemas", ...)` 传的是**目录**，而 helper 末尾是 `real.is_file()`（`:46`）⇒ **恒抛异常 ⇒ 该子检查在任何仓（含本仓）都恒不执行**；且 `sessions_schema.json` 的 `version.const='v3'` 与检查期望的 `'v1'` 冲突 ⇒ 修好即新增 1 条语义争议告警（ADR-0016 口径）⇒ 判定为**不属本提案**并登记。 |
| `fix-arch-audit-adr-pattern-hardcoded` | ✅ `arch_audit_check.py:100` 确为 `sorted(adr_dir.glob("ADR-*.md"))`。⚠ **两处新增**（metis M2-3 / M2-4，已独立复核）：`:118` 的 `re.match(r"ADR-(\d{4})-")` 同样只认大写 ⇒ `latest` 恒为 `ADR-0000`；`arch_handoff_schema.json` 的 `required` **含 `adr_pattern`**（无版本限定）⇒ 草稿的「v1/v2 无该字段」是**构造不存在的工件**。⚠ **危害收窄**（metis M2-2，已独立复核）：`arch_done_gate.sh:45-46` 已用 `DISCOVERED_ADR_PATTERN` ⇒ **门控是对的，诊断是错的** ⇒ 原 Why「arch-done 信号看错」会把 builder 引向改 gate（越界）。 |
| `fix-layout-class-mismatch-missing-entry` | ✅ `layout_check.py:150-158` class-mismatch 分支**无存在性门**；对照 required-entry 分支 `:117-119` **有**。且 `RDFF_LAYOUT` 中 `state` 的 `required_when="always"`（另有 `layout.missing-required` 兜底）、`detectors`/`actions`/`issues` 的 `required_when="never"`（class-mismatch 是其唯一信号）⇒ **加门不丢信号**，是「双报变单报」。 |
| `fix-plan-tdd-archive-name-and-recency` | ✅ `plan_tdd_check.py:47` 日期前缀正则、`:152` 剥前缀、`:160` `stem in archived`、`:170` `timestamp >= cutoff` 全部属实。⚠ **两处新增**（metis M4-3 / M4-5，已独立复核）：stamps 来自 `:89 _git_last_commit_ts`（单次 `git log --name-only`，取每个 plan 的**最后**提交时间、用 `%ct`）；`:182` `archived = _archived_change_names(...) - active`（差集只按**全名**相减 ⇒ 前缀放宽后同族另一 change 仍 active 时会误判为历史）。`:167-170` 未入库 plan ⇒ **仍 in scope**（改判据不得破坏）。 |
| `add-review-debt-vocabulary-config` | ✅ `review_debt_check.py:47/48/51` 扫描面与两层跳过；`:55-62` `_VOCABULARY_FILES` 为源码内硬编码字典。⚠ **新增**（metis M5-1 / M5-3，已独立复核）：`.rddf/config/**` 被 `agent-role-alignment.md:57,111` 定为「rdd 不读不写不校验」且 `test_skill_role_declarations.py:65` 断言无 skill owns 它 ⇒ **原落点阻断**；`_lib/deferral_registration.py:115-120` 的 `load_exemptions` 只 `strip()`、跳过 `#` 开头行、**不剥行尾注释** ⇒ `path  # reason` 既不匹配该文件**又**会被报 stale。 |
| `add-ai-context-bootstrap-exclusion` | ✅ `ai_context_bootstrap_check.py` 两条分支 severity = **WARNING**，fix_hint **只有一条**路径。⚠ **新增**（metis M6-2，已独立复核）：`:6-7` 明写该 check 与 `rddf setup ai-context` **共用同一套检测逻辑** ⇒ 配置只影响诊断 = 写者/消费者口径分叉。 |
| `fix-doctor-review-debt-vendor-skip` | ✅ `_SKIP_TOP_DIRS` 无 `third_party`；vendor 路径在顶层 `third_party` 之下 ⇒ 顶层跳过即可覆盖。 |
| `fix-feature-view-active-fragment-no-change` | ✅ `roadmap_feature_check.py:185-192` severity=**CRITICAL**；`feature_view.py:23` 前缀正则**只认 `feature-`**；`store.py:558` 三级解析。⚠ **两处新增**（metis M8-2，已独立复核）：前缀正则有**两份副本**（`store.py:555` + `feature_view.py:23`，后者注释明写是 mirror）⇒ 只改一处 doctor 行为不变；fragment id 惯例是 `feat-*`（`roadmap_feature_check.py:116` 的索引正则）⇒ **产品自身的命名惯例与产品自身的派生正则不一致**。⚠ **新增（metis M8-4）**：doctor 读的是 `iteration.json` 里**已落盘**的 `feature_view` ⇒ 改代码**不会自动修好真实 spoke** ⇒ 缺「重算后收敛」的判据 = 改动对真实场景无效。 |
| `fix-doctor-baseline-freshness-spoke-script` | ✅ `baseline_freshness_check.py:77/85/98/116`；`tests/scripts/refresh_known_failures.sh` 确实**只存在于产品仓**（7792 B，可执行）。 |
| `add-layout-user-check-handoff-dirs` | ✅ `RDFF_LAYOUT` 全集登记 19 条，**无 checks / handoffs**；`layout_check.py:135-147` `layout.unregistered` severity = **INFO**，fix_hint 已写「a user-owned directory is allowed — this is advisory」。⚠ **两处新增**（metis M10-2，已独立复核）：`tests/unit/test_rddf_layout.py:84-98` 是**全量精确字典**断言（加两条必红）；`docs/architecture/rddf-layout.md:18-33` 是 manifest 的**第二份副本且已漂移**（16 行 vs 18 条，缺 `commit-gate.json` / `deferral-exemptions.txt`，无测试比对）。 |
| `cleanup-rddf-session-residue` | ✅ `orchestrate_cmd.py:123` 读 `data.get("current", {})`；`RddfSession` dataclass 在 `rddf_session_pkg/_types.py:107`（确无 `metrics`）；`RddfSession(**s)` 在 `_binding.py:31/54/82`；`rddf-session/SKILL.md:306` 写「v1」；`sessions_schema.json:3` `const=v3` + 自述「v3 = per-session metrics fields」；`rddf sessions gc` 走 `sessions_cmd.py:582 check_heartbeat_timeouts()`。⚠ **两点修正**：① 「零调用方」需限定 —— `tests/integration/test_rddf_sessions_gc.bats`（4 case）以其为唯一被测对象，且用**旧 schema 键**（`id`/`status`/`owner_opencode_session_id`）造 fixture（它与脚本**同时错**才使测试今天能绿）⇒ AC-2 的「全仓 0 命中」在删脚本时**不可达**；② 版本矛盾比原稿多一层 —— `sessions_schema.json:19` 的 `version.description` 自述 **v4**，与 `:3` 的 `const=v3` **同一文件内**矛盾。 |
| `sync-session-field-rename-propagation` | ✅ `state_vector_schema.json:120`、`rdd-env-bootstrap/SKILL.md:106`、`rddf_session.py:9`、`grep -rl execution_session_id docs/migration/` 空。⚠ **载体清单漏 2 处**（实测）：`rddf_session_hooks.sh` 的 **6 处真实调用点**（events 侧**写者**）+ `state_schema_check.py` 的口径描述 docstring。结论不变（state_vector 那个字段在本仓**既无读者也无写者**，仅 schema 声明）。 |
| `fix-theme-doc-p0-source-contract-drift` | ✅ 6 处漂移逐条命中（`workflow-phases.md:211/231/235/239/253`、`v4-pipeline-data-flow.md:626`）；`multi-session.md` / `overview.md` 确无 ADR-0049/0050 引用；`rdd-builder/SKILL.md:114` 已是修正后表述；`phase0_approval.sh` 输出 `AC count: N (from proposal.md ## 验收标准)`；`check_md_links.py --schema-labels` 已接 `test.sh:266` + `test.yml:115`；**ADR-0065 的「后续挂点登记」表（`:145`/`:147`）确含本项且状态「待立项」** ⇒ 草稿「本轮直接改 = 推翻已采纳 ADR 的挂点登记」的论证成立。 |
| `fix-lint-deferred-findings` | ⚠ **发现数已漂移**：当前工具链 ruff **0.15.22** → `skills/_lib/ --select I,S,UP` = **39**（I001 26 / S102 9 / S603 1 / UP035 1 / UP006 1 / UP007 1；27 可 `--fix`），非草稿记的 37（那是 ruff 0.17.5 的值）；`_lib/` 当前口径 = **82**（59 可 `--fix`），非草稿记的 84。⇒ AC-1「可复现」前提失效，已修订（§4）。 |
| `fix-spec-backup-dir-unbounded-growth` | ✅ 重估条件**未触发**：`.rddf/state/spec-backup/` 现 **7** 个 change 目录（阈值 ≥10）、合计 **84K**（阈值 MB 级）、无磁盘占满导致的归档失败。维持推迟。 |
| `v5-roadmap-auto-refresh-hook` | ✅ `update_objectives_sentinel` 的**唯一**调用方确为 `skills/rdd-planner/scripts/planner_stage_exit.sh:108-109`；`update_agent_md`（features 哨兵）由 `rddf roadmap --update-agent-md` / `--refresh-fragments` 手动触发。v5 触发条件未到。维持推迟。 |

---

## 4. 需修订之处（逐条，含改法与落点）

### 4.1 planner 复核（独立于 metis）发现的问题

| # | 提案 | 问题 | 改法 |
|---|---|---|---|
| P-1 | `fix-plan-tdd-archive-name-and-recency` | What Changes 第 3 条首句「只看**改动 plan 正文**的提交」与同句后半「以**创建提交**的时间为准」互相否定；且给的命令 `git log -1 --format=%at` 取的是**最后一次**提交 | 定案为 creation 时间；命令语义改写；「注释性编辑」措辞从 AC-3 移除 |
| P-2 | `add-ai-context-bootstrap-exclusion` | AC-3「逐条相同（含 fix_hint 的新增文案）」自相矛盾；Impact 先说写入路径「不在本提案」末尾又说「实施时顺带修」 | AC-3 拆两句（集合/严重度不变 + fix_hint 变更被显式接受）；写入路径设为**硬边界** |
| P-3 | `fix-doctor-state-schema-root` | What Changes「包根优先」vs Impact「项目根优先」方向相反 | 统一为「项目根存在该文件 ⇒ 用项目根；否则回落包根」 |
| P-4 | `fix-arch-audit-adr-pattern-hardcoded` | 回退候选清单未要求**复用** discovery 的既有实现 ⇒ 产生第二份副本 | 改为「一个发现函数 + 两个消费者」，不得在 check 内另写候选元组 |
| P-5 | `cleanup-rddf-session-residue` | 「零调用方」需限定（bats 是唯一消费者）；AC-2 的「全仓 0 命中」不可达 | AC-2 增加「同批删除该 bats」+「接线路线必须改读键」；架构依据与 metis 表补记 |
| P-6 | `sync-session-field-rename-propagation` | 载体清单漏 2 处 | 架构依据与 AC-1 的归类表扩为五类 |
| P-7 | `fix-lint-deferred-findings` | AC-1 的发现数已随 ruff 版本漂移 | 改为**版本锚定**判据（记录版本 + 该版本下的计数） |
| P-8 | `fix-theme-doc-p0-source-contract-drift` | 优先级 P3 与「6 处漂移 + 无门可查 + 读方是 agent」的实情不匹配（且 ADR 登记表快照为 P3） | 上调为 **P2**，并在草稿内**显式记录**与 ADR 登记表的差异（ADR 为登记日快照，不回改） |

### 4.2 metis（批量 1 轮）发现并已采纳的问题 —— 逐份落点

| 提案 | 采纳要点 | 落点 |
|---|---|---|
| `fix-doctor-state-schema-root` | `:78` 恒死是**同 category 的伴随缺陷**（不属本提案，登记 backlog）；AC-4 是「把 bug 保留下来」的恒真条款 ⇒ 改路径级判据；AC-3「去重」子句零判别力 ⇒ 改 `Path.resolve()` 等价性；Impact「本仓 `_lib` 是符号链接」**事实错误** | metis 结论表 M1-1~M1-7 + What Changes #1 + AC-3/AC-4/AC-5 + Impact |
| `fix-arch-audit-adr-pattern-hardcoded` | 危害收窄（门控对、诊断错）；`:118` 编号正则纳入；AC-3 的「v1/v2」是构造不存在的工件 ⇒ 改三条真实回退；混存仓期望值定案；单一发现函数 | metis 结论表 M2-1~M2-8 + Why + What Changes + AC-1~AC-5 |
| `fix-layout-class-mismatch-missing-entry` | 「双报变单报」进 AC；门的数据源写死为 `present`；本仓恒真的 AC-3 换成临时仓判别；3 条边界进 design | metis 结论表 M3-1~M3-5 + What Changes #1 + AC-3/AC-4/AC-5 |
| `fix-plan-tdd-archive-name-and-recency` | creation 取 min（不切 `%at`/`%ct`）；边界门替换长度门；`active` 优先 + 确定性输出；untracked / 非 git 仓的保守方向回归；「diff 触及非注释行」降为 Rejected；deferral 补登记目标 | metis 结论表 M4-1~M4-9 + What Changes #2/#3 + AC-2~AC-6 + Impact |
| `add-review-debt-vocabulary-config` | **落点阻断**（`.rddf/config` 不被 rdd 读）⇒ 改顶层清单 + 登记 `RDFF_LAYOUT`；行尾注释不剥离的既有语义；AC-2 改集合比对；AC-3 拆两条；与 #7 的顺序契约 | metis 结论表 M5-1~M5-8 + What Changes #1 + AC-1~AC-5 + Capabilities/Impact |
| `add-ai-context-bootstrap-exclusion` | **落点阻断** ⇒ 改 `project.yaml`；**砍掉 `external`** 只留 `disabled`；抑制范围写死为「有文件无块」这一条分支；写侧分叉登记 backlog；fail-closed AC | metis 结论表 M6-1~M6-6 + What Changes + AC-1~AC-6 + Capabilities/Impact |
| `fix-doctor-review-debt-vendor-skip` | 「含 `.git` 判定」否决（会静默吞掉把核心源码放 submodule 的仓）；顺序契约；变异测试 AC 换正向对照；「只对顶层生效」断言；同族噪声登记 | metis 结论表 M7-1~M7-6 + What Changes + AC-1~AC-5 + Impact |
| `fix-feature-view-active-fragment-no-change` | 路线收敛（否决播种与「文档钉死」）；前缀扩展须**两处副本同改** + 一致性断言；AC-1 可判别化；**新增收敛路径判据**（重算后归零） | metis 结论表 M8-1~M8-6 + What Changes + AC-1~AC-5 + Impact |
| `fix-doctor-baseline-freshness-spoke-script` | 三选一收敛为 opt-in 单一开关；②③ 降为 Rejected；「采纳」信号不用「文件存在」；未采纳给 INFO；补本仓不回归门 | metis 结论表 M9-1~M9-6 + What Changes + AC-1~AC-5 + Impact |
| `add-layout-user-check-handoff-dirs` | 定案源码登记（否决 allowlist）；**三处同步 + anti-drift 测试**；AC-2 改临时仓机判；补 `rddf layout --json` 契约断言；补全 8 字段；命名混淆说明 | metis 结论表 M10-1~M10-8 + What Changes + AC-1~AC-5 + Impact |

---

## 5. 台账与索引修正（本次一并修掉的存量漂移）

| # | 现象 | 处理 |
|---|---|---|
| L1 | `add-rddf-status-fallback-mode` 的 front matter 状态 = **作废**（终态），但 `improvement-suggestions.md` 仍有「待审查」行 ⇒ 幽灵待办 | 经 `sync_suggestions ... completed` **删除该行** |
| L2 | `fix-lint-deferred-findings` 与 `v5-roadmap-auto-refresh-hook` 在**两个台账里都没有**（文件在、状态为「已推迟」）⇒ `rddf status` 报它们待办却无处可查 | 补入 `improvement-suggestions.md`（状态「已推迟」） |
| L3 | 6 份草稿 front matter 状态写成 `pending`（**不在状态词表内**）⇒ `rddf status` 渲染出裸标签 `pending`，与台账的「待审查」不一致 | 统一为词表内取值（13 项批准 → `已批准`；3 项推迟 → `已推迟`） |
| L4 | 8 份草稿的 `roadmap_ref.project_id` 写成 `rdd-workflow`（**不是** roadmap Phase Skeleton 的 Theme 值 ⇒ `rddf planner attach` 会拒） | 统一改为规范 Theme 值「多方对称 + 回归 (P1-P3, 后续)」 |
| L5 | `fix-lint-deferred-findings` 的 AC-1 记「37 个发现」（ruff 0.17.5 的值），当前工具链 ruff 0.15.22 实测 **39** | 草稿改为**版本锚定**的判据（记录版本 + 该版本下的计数） |
| L6 | **排期步骤中发现的机制缺陷**：`_lib/planner_sync.py::discover_projects` 只读英文 `priority` 键 ⇒ 本仓 353/378 份用中文 `优先级` 的改进**全部**落到默认 `P2` ⇒ sprint 表的 Priority 列**恒显 P2**（排期视图无信息量） | **已修**：改为 `fm.get("priority") or fm.get("优先级") or "P2"`（别名顺序与 `_lib/state_reader.read_improvement_entries` 的 `_first_str(meta, "priority", "优先级")` 一致），并补 2 条单测（中文别名生效 / 英文键优先）；`tests/unit/test_planner_sync.py` 等 53 项单测通过 |

---

## 6. 优先级排期

**排期口径**：`rddf planner attach`（`roadmap_ref` 的**唯一**写方）把每份已批准草稿绑到 `roadmap.md ## Phase Skeleton` 的 Theme + phase；`rddf planner advance-sprint` 关闭 sprint-2026-11（写入 `.rddf/state/.planner-history.jsonl`）；`rddf planner sync --apply` 刷新 AUTO-SPRINT 段。

| 分组 | 提案 | project_id（Theme） | phase | 优先级 | 执行序 |
|---|---|---|---|---|---|
| A · spoke 判据误报（产品↔spoke 对称性） | `fix-doctor-state-schema-root` | 多方对称 + 回归 (P1-P3, 后续) | phase-4 | **P1** | 1 |
| | `fix-arch-audit-adr-pattern-hardcoded` | 同上 | phase-4 | **P1** | 2 |
| | `fix-layout-class-mismatch-missing-entry` | 同上 | phase-4 | P2 | 3 |
| | `fix-feature-view-active-fragment-no-change` | 同上 | phase-4 | P2 | 4 |
| | `fix-plan-tdd-archive-name-and-recency` | 同上 | phase-4 | P2 | 5 |
| | `add-review-debt-vocabulary-config` | 同上 | phase-4 | P2 | 6 |
| | `fix-doctor-review-debt-vendor-skip` | 同上 | phase-4 | P2 | 7 |
| | `add-ai-context-bootstrap-exclusion` | 同上 | phase-4 | P2 | 8 |
| | `fix-doctor-baseline-freshness-spoke-script` | 同上 | phase-4 | P3 | 9 |
| | `add-layout-user-check-handoff-dirs` | 同上 | phase-4 | P3 | 10 |
| B · 会话身份契约 | `sync-session-field-rename-propagation` | 完整多会话支持 | phase-1 | P2 | 11（**前置：architect 裁决 AC-2**） |
| | `cleanup-rddf-session-residue` | 完整多会话支持 | phase-1 | P3 | 12（**前置：architect 裁决，仅 AC-4**） |
| C · 主题文档 ↔ ADR 契约 | `fix-theme-doc-p0-source-contract-drift` | 2026-08-26 文档与代码一致性审计后续修复 | phase-1 | **P2**（由 P3 上调） | 13 |

**排期理由**

- **A 组统一挂在 phase-4 的「多方对称 + 回归」**：这 10 项的共同根因是「产品侧 doctor 的判据假定所有项目长得像产品仓」⇒ 与 spoke 的**对称性**问题同族，而 phase-4 的主题正是多方对称。组内按「**误报是否掩盖了真实校验**」排序：`fix-doctor-state-schema-root`（校验从未执行）> `fix-arch-audit-adr-pattern-hardcoded`（诊断与写者口径不一致）> 其余。
- **`fix-feature-view-active-fragment-no-change` 提到组内第 4**：它产出的是 **CRITICAL**，且是**不可收敛**的（诚实状态永远清不掉警）⇒ 噪音等级高于 P2 的 WARNING 类。
- **B 组挂 phase-1「完整多会话支持」**：与 ADR-0064（会话分层契约）同域；`cleanup-rddf-session-residue` 的 ①②③ 与 `sync-session-field-rename-propagation` 的文档面**可先落**，AC-4 / AC-2 需 architect 裁决。
- **C 组挂 phase-1「2026-08-26 文档与代码一致性审计后续修复」**：该主题本就是「文档与代码一致性」审计线；ADR-0065 的挂点表已把它登记为待立项。
- **未排期项**：3 项维持推迟（`fix-lint-deferred-findings` P2 / `fix-spec-backup-dir-unbounded-growth` P3 / `v5-roadmap-auto-refresh-hook` P3）—— 推迟是**有条件的**，条件已逐条复核（见 §3），条件未触发前不占排期。

**排期产出核对**：`rddf planner status` ⇒ `Sprint: sprint-2026-12` / `Active projects: 51`（含本轮 13 项，Priority 列已按 L6 修复后正确显示 P1/P2/P3）。

---

## 7. 遗留与后续（不在本次范围）

| 项 | 处置 |
|---|---|
| 2 项需 **architect** 裁决（`cleanup-rddf-session-residue` AC-4 的版本谱系、`sync-session-field-rename-propagation` AC-2 的 state_vector 字段语义） | 已在前置条件中显式登记；实施前需切 architect 出裁决（ADR-0064 增补段或新 ADR）。**本报告不代做架构决策。** |
| 7 个 backlog 登记（本轮 deferral 全部带登记目标） | `doctor-state-schema-version-metadata 恒死 + version.const 口径裁决` / `adr-catalog-adr-pattern-single-source` / `plan↔change 命名契约对齐` / `review-debt-vendor-scan-opt-in` / `review-debt-build-artifact-noise` / `ai-context-check-vs-setup-writer-divergence` / `layout-missing-required 同族开关` / `主题文档语义型漂移守护` / `planner-sprint-table-filter-delivered` |
| AUTO-SPRINT 表仍会列出**已交付**的历史条目 | 既有行为（`discover_projects` 不按状态过滤）⇒ **另案（backlog：planner-sprint-table-filter-delivered）** |
| `rddf-layout-manifest` 的 `roadmap_ref.project_id` 用的是 fragment 主题（非 Phase Skeleton 的规范 Theme） | 属已交付 change 的历史记录 ⇒ 不回改 |
| spoke 仓的实测数字（169 条 WARNING 等） | 本仓不可复核 ⇒ 保留草稿原值，标注「不可核验」 |
| metis 提出的「最小 spoke 仓共用 fixture」（一次覆盖 7 份的误报面） | 价值高但属**新工件**（跨 7 个 change 的共享 fixture）⇒ 不在本轮单独立项，登记为 backlog 待下一轮规划 |

---

## 8. 审查者与预算

- **metis**：planner 阶段固定审查者，本轮**批量 1 轮**，覆盖 10 份草稿（清单见 §9）。3 份已审草稿沿用既有 metis 结论段，不重复计轮。
- **metis 输出是材料、不是判定**：每条 finding 的处置写进各草稿的「metis 结论」段（planner 写集含 `.rddf/improvements/**`）；本报告 §4.2 逐份列出落点。
- **planner 自查**：全部 16 份草稿的 `file:line` 引用回源码核对；metis 的 8 条载荷性结论独立复核（§3 已标注）。
- **未调用 critic**：本轮无公开 API / 序列化格式 / 跨模块契约变更，无既有 ADR 冲突（仅 1 处优先级与 ADR 登记快照的差异，已显式登记）⇒ 不满足 critic 触发条件。
- **L6 机制修复的验证**：`tests/unit/test_planner_sync.py` + `test_planner_state.py` + `test_planner_attach.py` = **53 passed**；新增 2 条单测（中文别名生效 / 英文键优先）。
- **全量单测**：`python3 -m pytest tests/unit/ -q` ⇒ **4068 passed · 3 skipped · 0 failed**（220 s）。
- **doctor 复核**：`deferral-registration` 48 WARNING（**较开工前的 54 少 6 条** —— 本轮修掉了 4 条存量 + 2 条自引入；**未新增**）；`layout` 0 WARNING / 1 INFO（既有）；`roadmap-feature` ✅ OK。
- **语料 golden snapshot 刷新（本次改动触发的连带项）**：本轮改写了 4 份**被 git 跟踪**的 improvement 草稿 ⇒ `tests/unit/test_generate_full_proposal_corpus.py` 的形态标签断言随之失配（该测试自带提示「同 PR 必须刷新快照」）⇒ 已按其指定入口 `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py` 刷新（355 份跟踪语料；diff 恰为这 4 份的 labels + sha256 + 聚合计数 + `generated_at`，**无新增/删除条目**），刷新后该测试 **2 passed**。

## 9. metis 本轮覆盖清单（批量 1 轮）

1. `fix-doctor-state-schema-root`
2. `fix-arch-audit-adr-pattern-hardcoded`
3. `fix-layout-class-mismatch-missing-entry`
4. `fix-plan-tdd-archive-name-and-recency`
5. `add-review-debt-vocabulary-config`
6. `add-ai-context-bootstrap-exclusion`
7. `fix-doctor-review-debt-vendor-skip`
8. `fix-feature-view-active-fragment-no-change`
9. `fix-doctor-baseline-freshness-spoke-script`
10. `add-layout-user-check-handoff-dirs`
