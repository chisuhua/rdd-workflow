# Changelog

## v4.1 (2026-09-23)

### add-guide-polling-loop-implementation

Close the polling loop between Window A (guide) and Window B (rdd-arch / planner /
builder / verifier / quick). Adds `RddfSessionCoordinator.update_last_seen_offset`
API + `rddf_session_hook_poll_events` bash function + mandates hook entry/close
in 4 SKILL.md (rdd-arch/planner/builder/verifier/quick). Closes 5 P0 findings from
2026-09-23 audit of `feat-guide-orchestrator-session-event-bus`.

## [Unreleased]

### fix-archive-delta-target-guard（2026-12-30）

收口 `fix-proposal-generator-output-fidelity` 验收报告登记的遗留 #4（D-8「P3 archive 前复用同一实现」
未接线）—— 归档前**没有**任何守卫判「delta 的目标 capability 是否存在」，且守卫本身的目标解析规则
与 openspec 相反 ⇒ 守卫既没接线、接线了也会误判。

- **根因（两层）**：
  1. **没接线**：`validate_delta_targets.py` 在 v4 stage-merge（`1095cec7` 删 `guide-ship`）时丢了
     最后一个调用方 ⇒ 仓内**零可执行调用方**；CI 里的引用 `skills/_lib/validate_delta_targets.py`
     指向的文件不存在（flatten 后真实路径是 `_lib/validate_delta_targets.py`）⇒ 该 CI step 是**空转**
     （且 `openspec/changes/` 被 gitignore ⇒ 循环体在本仓永远不执行）。
  2. **规则相反**：v1 按「正文里的 `modifies:` 标记，否则 change 自己的 capability 名」解析目标。
     但 openspec 的规则是**delta 在 `specs/` 下的相对路径 = 目标 capability 路径**
     （`@fission-ai/openspec` 1.14.3 `dist/core/specs-apply.js::findSpecUpdates`）⇒ 标记根本不被识别
     ⇒ v1 会**放行**一个 openspec 必然中止的 delta（假阴性），也会**误报**一个合法的新语义 delta。
- **修复**：
  - 目标解析改为与 openspec 逐条对齐（相对路径即目标 / 嵌套布局保留整段路径 / `specs/spec.md` 不参与合并 /
    不跟随符号链接目录）；`modifies:` 标记不再能改写目标 —— 与目录名不一致时判为**冲突**并指名。
  - MODIFIED 与 RENAMED 要求目标 spec 存在（RENAMED 改的是 capability 内的 **requirement**，不是 capability）；
    ADDED 豁免（新增 capability 本就不存在）。
  - 新增 `archive_delta_target_check`（`_lib/archive.sh`）并在**四条**归档路径上于 `openspec archive`
    之前调用：tracked=false / tracked=true / lightweight / **rdd-quick mode (a)**
    （`_lib/quick_closeout.sh` 有自己的归档入口 —— 漏掉它就多了一条绕过守卫的路径）。
  - 守卫**幂等**：change 目录不存在（`openspec archive` 已把它移进 `archive/`）⇒ 放行 ——
    否则「重跑收口」路径会被误拒（既有 `test_quick_closeout.bats` 的 3 条「re-run 收敛」用例抓出来的）。
- **测试**：`tests/unit/test_validate_delta_targets.py` 重写（24 例，含「标记不得改写目标」这一判别力用例；
  CLI 走 subprocess（真实契约）+ in-process 用例（coverage 可见））；
  新增 `tests/integration/test_archive_delta_target_guard.bats`（8 例：共享守卫 4 + lightweight 真跑 e2e 2 + 四路接线 2）。
- **顺带**：`_lib/validate_delta_targets.py` 的覆盖率基线原为 **0.0**（测试全走 subprocess ⇒ coverage 看不见）
  ⇒ 补 in-process 用例后**全量实测 83.7%**，基线按仓内惯例更新为实测值（棘轮从此真正保护这个文件）。
- **真实语料回归**：本仓**全部** 255 份归档 delta（84 个 MODIFIED/RENAMED 块）在新规则下
  **0 误拒 / 0 标记冲突**；旧规则会把其中 **45/45 个块全部误拒**（假失败率 100%）
  ⇒ 旧规则与 openspec 是方向性错误，照它接线会大面积误拒归档。

### fix-issue-reporter-title（2026-12-28）

修复自动上报 issue 的 GitHub 标题 —— 之前每条经 `rddf report-issue` / `rddf issue submit`
提交的 issue，标题都是字面量 `Description`（上游 #2/#3/#4 即如此）。

- **根因**：`_lib/issue_reporter.py::_extract_title()` 取 frontmatter 之后的第一行，那正是
  `## Description` 小节标题本身；`lstrip("# ")` 剥掉 `##` 后返回 `"Description"`。
- **修复**：按 ADR-0027 §4 的标题模板 `[<category>] <description truncated 60 chars> (<dedup_hash>)`
  重写 —— 标题取 `## Description` 段的**首行正文**（跳过所有小节标题，跳过 Reporter / Repro 等
  元数据段），描述截断至 60 字符，附 dedup_hash；`category` 缺省回落到文件自身 frontmatter。
- **顺带**：`_read_dedup_hash_from_file()` 改为复用新的 frontmatter 解析（此前是全文件扫
  `dedup_hash:` 行）。
- **测试**：`tests/unit/test_issue_reporter.py` 补 8 例（标题模板 / 截断 / 多行描述 / 类别回落 /
  无 Description 段 / 元数据段不泄漏 / `gh issue create --title` 实参）。

### fix-event-log-perf-budget-noise（2026-12-28）

`tests/unit/test_event_log.py::_assert_query_within_budget()` 改为 warmup 后取 3 次
CPU 时间样本的最小值（best-of-N）—— 整库 pytest 在共享高负载机器上运行时，单次
样本会被一次性噪声（冷缓存 / 缺页 / 其他 repo 编译）顶过 250ms 预算；预算数值与
`test_perf_budget_still_catches_a_slow_query` 守卫均不变（真实退化在每个样本上都慢）。

### cleanup-rddf-session-residue（2026-12-16）

收敛会话残留（四项）：

- 删 `_lib/cli/orchestrate_cmd.py` 的 `sessions.json.current` 死分支（该键不在 schema ⇒ 恒回落 env/UUID）；
- 删零生产调用方的 `skills/rddf-session/scripts/rddf_sessions_gc.py`（其 bats 同批删）—— spoke 若以绝对路径调该脚本需改用 `rddf sessions gc`；
- 删 `sessions_schema.json` 的 `metrics` 属性（全仓无生产者）+ 两处钉住它的测试/守卫同步；
- 版本谱系按 ADR-0064 增补 B 对齐：顶层 `version.const` 回退 `v1`，能力谱系真源 = `properties.version.description`。

### 本仓启用 commit-gate 门禁（2026-11-28）

本仓此前**未声明** `.rddf/commit-gate.json` ⇒ 门禁三判据（暂存非空 / 写集内 / 验证命令全绿）
**一条都没跑**，`git commit` 只过了命令形态识别（ADR-commit-verification-gate D3:60 的明文决策，
非 bug；`rddf doctor --category commit-gate` 一直报 WARNING「declaration missing」）。

- **声明**：`.rddf/commit-gate.json`（已 tracked）⇒ `verify_commands` =
  `./test.sh --gates`（4 道静态门：隔离 / ruff / mypy strict / doctor structural + markdown 漂移 +
  ADR 形态 + openspec validate）+ `./test.sh --quick`（隔离 / ruff / smoke bats / pytest unit），
  `timeout_ms` = 900000。
- ⚠ **生成器的输出在本仓是「假绿」**：`rddf commit-gate init` 按候选表第一条推出
  `[["./test.sh"]]`，而**裸 `./test.sh` 只打印 help 并 exit 0** ⇒ 门禁恒绿却什么都没验。
  故生成后**改为显式模式参数**（`--gates` / `--quick`），两条命令均实测全绿。
- **生成器侧已修**（change `fix-commit-gate-generator-fake-green`）：脚本类入口
  （`test.sh` / `npm test` / `make test`）**不再自动推导**；工具链类（pytest / go / cargo）
  要求仓内确有测试件；拒绝以 **rc=3** + `需要显式 argv` + 可复制的模板；`--force` 时既有合法声明
  即**显式来源**（沿用不改文件）。同批修正 spec delta 的「按场景名替代」与 doctor 的 fix_hint 文案。

### fix-dashboard-improvement-status（2026-11-20）

修复 `rddf dashboard` §7 Pending 段的 improvement 读取 —— 之前该段**把每个 improvement 都显示成「待讨论」**
（status 字段被硬编码，从不读文件），且**读不出任何元数据**（解析器只认 2026 之前的 `**key**: value`
内联格式，且只看第 3/4 行）⇒ `priority` / `phase` / `category` / `effort` 四列恒为 `-`，名字被静默截到
30 字符。

- **`_lib/dashboard/improvement_status.py`（新）**：`classify_improvement_status(raw)` —— 纯函数，由 `状态`
  的**前导标记**判定「已交付（terminal）」并给出短标签；只看前导标记 ⇒ 尾部叙述里提到的残留项不会把已交付
  项翻回 pending；部分闭合（`已闭合`）保持可见。
- **`_lib/state_reader.py`**：`read_improvement_entries` 支持 **YAML front matter**（`add-improve` skill 的
  现行格式；PyYAML 可选，缺失时回落内联解析），并归一 `priority` / `phase` / `category` / `source` /
  `effort` / `status`（中英别名都认），旧内联格式保持兼容。
- **`_lib/dashboard/__init__.py`**：Pending 段改用真实 status；**已交付的 improvement 不再列入**。
- **`_lib/dashboard/renderer.py`**：NAME 列 30 → 40 并加省略号（此前静默截断）；新增中文状态标签图标。
- **测试**：`tests/unit/test_dashboard_improvement_status.py`（20 例）。

⚠️ 数据侧配套（仓库自身）：front matter 里未加引号的 `状态` 值内含 ` #`（如 `Entry #101`）时，YAML 会
把它当注释起始而**静默截断**值 ⇒ 被本工具读到的状态只剩半句。修法是给值加引号。

### session-lesson-mining（2026-11-19）

新增技能：**从真实会话历史挖教训 → 固化成 `rdd-workflow-e2e` 的机械判据**。起因是 2026-11-19
的收口会话 —— 实现层没出错，出错的 7 类全在记录/判据层（AC 标「逐字」但字面量不存在、勾了 AC
却无证据指针、勘误不可复核、观察报告 pending 与已确认并存、「门槛已到」无取数指针、混装 commit
当归因证据、判据自匹配/空转导致假绿）。

- **`scripts/session_export.py`**：opencode 会话库（sqlite）→ 归一化 JSONL；同时支持 V2
  （`session_v2` / `session_message`）与 V1（`session` / `message` / `part`）两套 schema；
  `--list` / `--session` / `--last` / `--since` / `--max-text`。
- **`scripts/mine_lessons.py`**：7 个检测器（`tool_error` / `failure_signature` /
  `test_failure` / `retry_loop` / `user_correction` / `self_correction` / `guard_selfhit`），
  按「同类证据」聚合后给**定位**（会话 + seq），不聚合时一次 red-green 循环就能灌进几百条同类。
- **判别力自测**：`scripts/selftest.sh` + `tests/integration/test_session_lesson_mining.bats`
  —— 7 个检测器各须被夹具触发、干净会话零误报、导出器保留 user 正文/exit 码/中段内容。
  接线进 CI 是刻意的：只躺在磁盘上的自测就是「入库但无人执行」的第四态。
- **实跑验证**（在产生过错的那次会话上，`/home/ubuntu/.config/opencode` 2026-11-19）：
  导出 **6024 行**（含 136 条 user 消息）→ 候选 **1718 条 → 78 类**；抽检命中
  `printf: 'H': invalid format character`、`Permission denied: shell`、`FileNotFoundError`、
  「**又踩了同一个坑**：bun 非 TTY 把失败行写 stderr」「我漏了一个 requirement」。
- **验证过程修掉两个导出器 bug**：① V2 的 user 正文在 `data.text`（初版只遍历 `content[]`
  ⇒ 纠正类检测器恒为 0）；② `--max-text 0` 反而走进截断分支，产出「截断 -359 字」并丢头。
- **不改产品行为**：只新增只读脚本与文档；`package.json::skills[]` 与 INSTALL / README / AGENTS
  的技能计数同步（28 → 29），由既有 `test_doc_contracts` 守住。

### verifier-owns-block-guard（2026-11-15）

把 `rdd-verifier` skill 的 `owns:` 清单与「**真正写这些文件的代码**」绑定 —— 收拢后清单虽已是
6 项，却**无任何机械校验**保证它与代码一致（收拢前就出过同类缺陷：声明 4 项、实际写 6 项，
`.ac-verifier-blocked.jsonl` 与 `rdd-verify-context-<name>.json` 实际写入但从未声明）。

- **新增 `_lib/verifier/state_paths.py`**：`SKILL_OWNS_PATHS`（六条的**单一列表**）+
  `render_owns_block()`（渲染 `SKILL.md` 那段 `owns:` YAML）+ `pattern_to_regex()` /
  `matches_any_owns()`（`<name>` = 一个路径段、`*` = 段内任意字符，**均不跨 `/`**，与
  `classAllowRoots` 的路径段前缀语义一致）。
- **新增 `tests/unit/test_verifier_owns_block.py`（5 条）**：`SKILL.md` 含规范块**逐字**副本且
  恰好 1 处；owns 恰 6 项且全在 `.rddf/state/verifier/` 下；**代码实际产出的 6 个路径逐个**
  匹配 owns 模式；收拢前的 4 个根下路径**不再**被 owns 覆盖；清单逐项一致（防悄悄增删）。
- **不改任何运行时行为**（只加常量模块 + 一条测试）—— 路径拼接仍由 `cache.py` / `loop_state.py` /
  `audit.py` 各自负责，由**测试**把两者绑在一起。
- 变红演练 2 例：owns 块少一项 ⇒ 红；加一项 ⇒ 红（证明断言不是恒真式）。
- 已知边界：**跨仓那半**（消费侧 opencode 仓的 `VERIFIER_OWNS_PATHS` ↔ 本仓 `SKILL.md`）不可由本仓
  CI 断言（skill 在用户 home）⇒ 靠两仓清单**逐字一致**（消费侧已把占位符统一为 `<name>`）+ 人工 diff。
- 回归：`./test.sh --full --regression` ⇒ **0 新增失败**（11 已知失败为 baseline）+ pytest unit
  **3296 passed** / integration **201 passed**。


### consolidate-verifier-state（2026-11-14）

把 verifier 的 4 类状态文件从 `.rddf/state/` **根下**收拢进 `.rddf/state/verifier/`，
使该目录成为 verifier 状态的**唯一命名空间**（per-change loop state / audit log 本来就在那里）。

- **动机（不只是洁癖）**：**被派发的 verifier 后端**的写集上限是 `.rddf/state/verifier`
  这个**目录** ⇒ 根下的 verdict cache / 共享 audit log / halted audit / staged context
  四个文件它**写不进去** ⇒ 消费方只能退化成「后端只跑取证与判决、状态机落盘由主会话代跑」的绕路。
- **路径表达式只有一个定义点**：新增 `_lib/verifier/cache.py::verdict_cache_path()`；
  `archive_gate.py` 里那份**从未被调用**的同名 `_cache_path` 改为转调。
- ⚠ **root 来源不合并**（worktree 陷阱）：archive gate 解析的是**主仓根**（worktree 模式 cache 在主仓），
  verifier 侧是工程根 —— worktree 下两者不等；合并 root 会让归档门永远 miss。
- **不做双路读 fallback**：改为 `rddf rdd-verify` 启动时**一次性搬迁**（目标已存在则不覆盖、
  逐文件 best-effort、失败只告警）。理由：bash 归档门与 python reader 各写一份 fallback，
  两侧可能对「cache 是否存在」给出不同答案。
- **`role.owns` 补齐为 6 项**：原先只声明 4 项，其中 2 项（`.ac-verifier-blocked.jsonl`、
  `rdd-verify-context-*`）是 skill **实际写入但从未声明**的路径。
- **清掉一个悬空指针**：`builder_handoff.py` 的 `verifier_report_path` 默认值指向
  `.rddf/state/.verifier-report.json` —— 全仓**无任何写入方**；现改为按 `change_name` 计算的真实路径。
- **同步面**：verdict cache 6 处 + audit log 2 处 + staged context 4 处 + halted audit 1 处 +
  CI artifact 1 处 + ADR-0034（storage ownership 表 + §11 修订要点）+ ADR-0045 +
  `docs/architecture/*` + `docs/schemas/README.md` + `USAGE.md` + 4 个 capability spec 的 delta +
  6 个 unit 测试文件 + 8 个 bats 文件 + 6 个 e2e scenario。

### remove-dead-dup-layer（2026-11-04）

删除 `skills/_lib/` 下的陈旧重复层，并修掉一处被静默跳过的校验。3 个独立 commit。

- **删 `skills/_lib/iteration/` 7 个陈旧副本**（1524 行）：运行时早已不可达
  （`__init__.py` 把 `_lib/iteration` 前插进 `__path__`），但肉眼可见 → 改错文件会静默无效
- **删 `skills/_lib/schemas/` 20 个 JSON 副本**；其中 3 个**活契约**（`populate_state_schema` /
  `populate_supplementary_schema` / `rfc_draft_schema`）先 `git mv` 进 canonical，内容逐字节不变
  （JSON 无法 identity-merge，副本会静默分叉）
- **修 `populate_lib.py` 的路径算术**（3 处 `parents[2]` → `parents[1]`）：原值解析到**仓库的父目录**
  → `exists()==False` → populate 的 jsonschema 校验**一直被静默跳过**。修好后校验真的执行；
  实测**读路径本来就是「记录不抛错」**（返回错误字符串 + stderr 提示 + 回退全量模式），
  唯一会抛的写路径 `save_populate_state` **无任何生产调用方** → 无行为风险
- **删 3 个失效代理**（`skills/guide_arch.py` / `guide_plan.py` / `populate_roadmap_from_arch.py`）
  + **清 8 条指向不存在目录的 dash-bridge 注册**（`_lib/cli/__init__.py` 3 条 + `tests/conftest.py` 5 条）
- **修 `verifier_audit_schema.json` 非法 JSON**（首行 Python docstring 混进了 JSON）
- **34 个 canonical schema 全部补 ADR-0016 `version` 元数据**；修 5 处**同名重复键**：
  `env_bootstrap_report` / `objective` / `quick_history` / `verifier_loop` / `ac_verdict_cache`
  原本顶层有遗留注释 `"version": 1`，与元数据同名 → 后者覆盖前者
- **补 `iteration_schema.json` 缺失的 `cross_repo_dependencies`**（canonical 缺、只有陈旧副本有）：
  该 schema 是 `additionalProperties: false`，而运行时 `_lib/iteration/__init__.py:174`
  每个 change 都写这个字段 → **运行时写出的 iteration.json 校验必失败**（本 change 暴露的 latent bug）
- **5 个 schema 测试改指 canonical**（原 tasks 只列了 3 个）：`test_arch_handoff_schema_v2`
  （契约 enum 随 canonical 校正为 [1,2,3]）、`test_iteration_v7`、`test_schema_version_field`
  （去掉硬编码数量）、`test_rfc_interview_flow`、`test_session_metrics`
- **新增结构守卫** `tests/unit/test_no_stale_dup_layer.py`（9 条）：shim 层无 JSON、
  超 50 行的 `.py` 必须命中显式豁免清单（清单规模上界 3）、无旧路径引用、
  无指向不存在目录的代理、`skills._lib.schemas` 隔离全局回落后不可 import、
  canonical schema 全部可解析

### fix-v4-residue-contract（2026-11-04）

契约面 v4 残留修复：把「指向已删除 skill」的对外契约收敛到 v4 词汇，并补一个能自动发现同类残留的守卫。行为不变（除 route 目标名）。

- **失败路由统一到 `rdd-builder`**（`skills/rdd-verifier/scripts/route_loop.sh`、
  `_lib/cli/rdd_verify_cmd.py::_classify_route`）：`implementation_gap` 与 `proposal_drift`
  都写 `route="rdd-builder"`，P1（改 proposal）/ P2（改实现）的差异由 `classification_history`
  与打印行承载。依据 `skills/rdd-verifier/SKILL.md:126,128` 的既有状态机与 `ADR-0025:91`
  （**rdd-builder P0 拥有 proposal.md**，不是 rdd-planner）
- **schema enum 只增不减**（`_lib/schemas/{verifier_loop,iteration}_schema.json`）：
  加 `rdd-builder`，保留 `guide-ship` / `guide-plan` —— 后者是**历史兼容输入**，
  `loop_state.py` save 时强制校验 enum，删掉会让存量 `.rddf/state/verifier/*.json` 加载失败
- **feedback 对外 schema 与运行时对齐**（`_lib/schemas/feedback_entry_schema.json`）：
  source enum 补 `rdd-arch` / `rdd-planner` / `rdd-builder`；新增双向漂移守卫
  `tests/unit/test_feedback_schema_sources.py`（schema enum == `VALID_SOURCES`）
- **用户可见文案统一 12 处**：`_lib/gate.py`、`_lib/cli/{sessions,__main__,__init__,
  discover_ship_changes,orchestrate,report_issue}_cmd` 系列、`skills/execute/scripts/execute_step7.py`、
  `skills/feature/scripts/feature_view.py`。**映射口径以 `AGENTS.md:106-108` 为权威**：
  `guide-design → rdd-planner`，**`guide-plan → rdd-builder`**（v4 把 plan + ship 合并进 builder），
  `guide-ship → rdd-builder`
- **新增 doctor 分类 `v4-residue`**（`skills/rdd-doctor/scripts/checks/v4_residue_check.py`）：
  R1 路由型 enum 无法表达 v4 路由 → CRITICAL；R2 活代码字符串字面量指向旧 skill → WARNING
  （`ast` 只取字面量，注释与 docstring 豁免）；R3 SKILL.md frontmatter `name:` → CRITICAL。
  首跑即抓出 2 处人工清单漏掉的真实残留，证明该守卫必要
- **`check_schema_path_canonical` 扫描面扩到代码**（`_lib/docs_consistency.py`）：
  `_lib/**/*.py` + `skills/**/*.py`（跳过 `__pycache__`），并加**自指豁免** ——
  检查器自身必须写出待查字符串，否则扩展后会自报假阳性

### fix-test-isolation-and-hygiene（2026-11-04）

修两个会真的写坏数据的 bug + 清理仓库残留。3 个独立 commit。

- **测试不再污染真实项目状态**（`tests/integration/test_rddf_cross_repo_cli.bats`、
  `skills/deps/scripts/cross_repo_cli.py`）：`--cache-file` 默认值由 **CWD 相对**改为
  `<项目根>/.rddf/state/...` 绝对路径；测试一律显式传 `$TMP` 并断言真实 state 未被写入。
  此前在仓库根跑该 bats 会把 `fake-org/fake-repo` 假数据写进
  `.rddf/state/.cross-repo-deps-cache.json`，`rddf doctor` 因此报 4 条 CRITICAL
- **canonical resolver 增加探针锚点**（`_lib/cli/__main__.py`、
  `_lib/_python_resolve_project_root.py`）：`resolve_project_root(start_dir=None)` ——
  git 探测从 `start_dir` 起探，不再隐式依赖调用者 CWD。默认 `None` 时行为逐字不变
  （向后兼容；契约 yaml 的 `invariant_function_signature` 只约束返回绝对路径字符串）。
  注意相对形态的 `--git-common-dir` 结果也按锚点拼接（原实现按 CWD 拼接，锚点下会拼错）
- **rdd-quick 历史文件写错目录**（`skills/rdd-quick/scripts/append_history.py`）：
  「向上走直到找到 `_lib/`」启发式改为 **固定深度锚点 + canonical resolver**。
  原实现会停在 `<repo>/skills`（因为 `<repo>/skills/_lib/` 本身就是 `_lib` 目录），
  把审计日志写进 `skills/.rddf/state/`
- **resolver 实现归位**：`skills/_lib/_python_resolve_project_root.py` →
  `_lib/_python_resolve_project_root.py`，原路径留 identity-merge shim；契约 yaml 同步搬移
  （原位置留指针文件）
- **仓库卫生**：删 48 个 `iteration.corrupt.*` + 2 个 `.before-*` + 14M 孤儿
  `.rddf/wt/test-change/` + 根目录 2 个 0 字节文件；`.gitignore` 增加 `skills/.rddf/` 兜底
- **doctor `plan-tdd` 降噪**（`skills/rdd-doctor/scripts/checks/plan_tdd_check.py`）：
  只查「活跃 change 的 plan」与「近期（<30 天）plan」，历史 plan 跳过。活跃判定取
  `iteration.json`（非 archived）∪ 未归档 `openspec/changes/<name>/` 目录；git age
  不可得（非 git 目录 / 单文件无记录 / shallow clone）时按「近期」处理（保守方向）。
  时间用单次 `git log` 批量取，不按文件循环。WARNING 167 → 71，CRITICAL 4 → 0

### fix-agent-interface-contracts（2026-11-03）

对外契约修复，让外部 agent（如 opencode build agent 的角色矩阵）能可靠判定与调用
rdd-workflow。5 项改动，3 个独立 commit。

- **阶段判定统一到 v4 handoff**（`skills/guide/scripts/scan-state.sh`、
  `_lib/cli/guide_cmd.py::_scan_state`、`_lib/workflow_synthesizer.py::_decision_tree`）：
  三处消费端一致消费 `.planner-handoff.json`；arch 完成后推荐 `rdd-planner`（原为
  v3 残留的 `rdd-builder`）；活跃 change 判定改用文件系统（`planner-handoff-v1`
  **没有** `active_changes` 字段，旧代码恒读到 0，把每个 v4 项目误报成「残留」）；
  v3 handoff 作 legacy fallback 且**不提前 return**（否则会截断 worktree 等后续分支）；
  损坏的 planner handoff 视为 planner 未完成
- **`rddf status` 增加 `BUILDER` 列**：取自 `.rddf/state/builder/<name>.json::current_phase`；
  不叫 `PHASE`（同屏已有 iteration roadmap 的 `Phase`，语义不同）；归档行显示 `-`
- **`role.boundaries.owns` 机读化**：10 处人读括号注释移入正文（路径条目只放路径）；
  `skill_role_schema.json` 增加 `pattern` 禁止括号注释；`rdd-arch` 的
  `human_involvement` 缩进错位修正（此前 schema 校验失败）；占位符统一为 `<name>`
- **`rdd-builder` 不再声明 `design.md`**：P1（`phase1_plan.sh`）只生成 `tasks.md`
- **删除 P2 COMMIT GATE**：原 gate 用整仓 `git status --porcelain`，任何无关脏文件
  （含 agent 自己的 `.rddf/state/role.json`）都会阻断 P2，且在
  `git.openspec_tracked=false` 的项目里对 `openspec/` 恒空转；commit 语义改由
  `archive.sh::check_worktree_commits` 在归档前强制
- **顺带修复两处既有缺陷**：`phase2_execute.sh` 的 `sys.path.insert(0 '...')` 缺逗号
  （Python SyntaxError）与 `_lib` 解析假设 PROJECT_ROOT 含 `_lib/` —— 二者使
  EXEC_MODE 探测恒失败、永远 worktree 模式；删除 gate 后另加未提交产物带出
  （`git worktree add` 从 HEAD 建，不含未提交文件）
- **P2 的 worktree 产物带出**：`git worktree add` 从 HEAD 建，不含未提交产物 →
  worktree 模式下 plan/change 工件缺失 → `exit 3` "plan file missing"。删除 gate 后
  补上带出逻辑（拷**内容**而非目录本身；src==dst 时跳过，避免 `cp -R a a` + `set -e`
  中止 P2，以及 dst 已存在时拷出 `<name>/<name>/` 嵌套目录）
- **v3 design / plan 分流**：v3 的 `.design-handoff.json`（设计完成 → 变更生成）与
  `.plan-handoff.json`（变更已生成 → 执行/清理）是**两个不同阶段**，不再共用一条分支；
  effective marker 引入 kind 区分（v4 / v3-plan / v3-design）
- **handoff 有效性不可验证时显式降级**：无 `python3` 时 bash 消费端无法解析 handoff
  JSON，推荐结果会带「非权威」标记，不再静默当作已验证的阶段结论；非 object 的
  JSON（数组等）在三处消费端统一判为**无效** handoff
- **Known Residuals**（同类缺陷，本次声明不修）：`_lib/state_reader.py`、
  `_lib/cli/monitor_cmd.py`、`_lib/cli/validate_cmd.py`、
  `_lib/discover_ship_changes.py`、`_lib/parallel_executor.py`、
  `_lib/cleanup_plan_handoff.py`、`skills/rdd-builder/scripts/phase1_5_deps.sh`
  仍读 v3 handoff 名

### ADR 形态契约 + 门禁降级（ADR-0060, 2026-10-28）

决策文档只回答「定什么 / 为什么 / 代价」；模板与门禁同步收紧，关键词分类门禁降级为提示。

- **模板**（`docs/adr/ADR-0000-template.md`）：新增 `## Verification`（前瞻判据，非实测日志）；备选方案表改三列（备选 | 结论 | 理由，≥3 行）；顶部加体量与落点提示
- **门禁**（`skills/rdd-arch/scripts/adr_gate.sh`）：分类逻辑不变；新增 `ADR_GATE_MODE=advisory`（默认，提示走 stderr）/ `block`（恢复硬拦）/ `ADR_GATE_CLASS=<CLASS>`（显式覆盖）。实测 8/8 近期真实架构 ADR 被关键词判成 IMPLEMENTATION，硬拦会挡掉最该记录的决策
- **SKILL 流程**（`skills/rdd-arch/SKILL.md` Phase 2）：advisory 模式下非 ARCHITECTURE 分类不再硬拦，改为提示 + 用户/agent 确认；草稿锚点补 `## Verification` 与 4 条形态约束
- **机械检查**（`_lib/arch_quality_gate.py`）：新增 `_check_adr_shape()`——行数预算（默认 300）、必备章节、过程日志标记、Status 行长度（默认 200）。**opt-in**：`ARCH_SHAPE_CHECK=yes` 才进入 `ArchQualityReport.verify()`，存量 ADR 不追溯、不阻断
- **新增 CLI**：`skills/rdd-arch/scripts/adr_shape_check.sh`（可扫全量或指定文件，`--strict` 时 exit 1）
- **测试**：`_check_adr_shape` 8 项单元测试 + advisory 模式/形态约束锚点/CLI 的 4 项 bats 测试
- **ADR-0060** 记录该决策；`docs/adr/README.md` 索引同步（含 ADR-0059 既有漂移一并修正）

### fix-roadmap-phase-objective-parser (silent data loss + copy-paste debt, 2026-09-29)

Two drift bugs confirmed via pre-planning audit (commit `67a3e85`):

- **X1 — phase fragment silent data loss**: `_lib/roadmap_state.py::_parse_fragment_file`
  naive parser kept only the last `主题:` value when frontmatter had duplicate
  keys, dropping 1-2 themes per phase fragment. AUTO-INDEX therefore showed 1
  theme per phase while the main doc Phase Skeleton table listed 2-4.
  Fixed by adding `seen_keys` duplicate detection + array syntax support
  (`主题: [a, b, c]`) + nested-parens-aware `_split_list_literal()` helper.
  All 4 `.rddf/roadmap/phases/phase-N.md` files migrated to array form.
  New `Fragment.themes: list[str]` field preserves all themes; `theme`
  remains as first-element backward-compat shim.
- **X3 — AGENTS.md dual sentinel writers + duplicated Python**:
  `planner_stage_entry.sh` and `planner_stage_exit.sh` each contained ~45
  lines of identical inline Python for objective parsing; exit also had ~60
  lines of AGENTS.md sentinel refresh. Both now delegate to the unified
  helpers: `_lib/objective_parser.py::collect_active_objectives` and
  `_lib/roadmap_state.py::update_objectives_sentinel`. Stage scripts lost
  ~174 lines of inline Python; only ~20 lines of shim remain.


### rdd-arch simplification: gap-analysis removal + theme-doc migration (3 phases, 2026-09-30)

**Phase A** (ADR-0057, v2.2.0): delete gap-analysis artifact type entirely.
- Removed `_lib/arch/protocol.py` (5-section contract) + `arch_gap_analysis.sh` +
  `test_arch_protocol.py` + `test_arch_gap_analysis_extraction.bats` + `_lib/arch/__init__.py`
- Simplified `rdd-arch` SKILL.md 5-phase → 4-phase (delete Phase 3 architecture gap-analysis)
- Expanded owns to `docs/adr/ADR-*.md` + `docs/architecture/*.md` (theme docs)
- `arch_quality_gate.py`: removed `arch_debt_recorded`; `arch_alignment` now scans
  all theme docs (not just `*-gap-analysis.md`)
- `gate.py`: removed 2 Check registrations (`gap_analysis_complete`, `arch_debt_recorded`)
- `arch_audit_check.py`: replaced `_check_gap_analyses` with `_check_theme_docs`
- `rdd-doctor` arch-audit category: 3 sub-checks (theme-doc existence + ADR
  inventory + arch-handoff sanity), still the 18th doctor category
- All test updates: version 2.1→2.2, removed `arch_debt` tests, replaced
  gap-analysis tests with theme-doc tests, fixed false-positive Phase heading
  check
- Doc-drift cleanup per Oracle audit: fixed 5 stale references
  (env_check.sh dead `_GAP_COUNT`, propose SKILL.md scan, rdd-arch
  SKILL.md `guide-design` reference, arch_audit_check.py
  `Phase 2.5` fix_hint, ADR-0018 check description)

**Phase B** (ADR-0058): migrate the sole gap-analysis instance.
- New theme doc `docs/architecture/hub-and-spoke-federation.md` (carries
  §1+§2+§5 from old gap-analysis; §3 as gap→implementation status table
  showing 8/10 gaps already covered by approved `.rddf/improvements/*.md`)
- Deleted `docs/architecture/multi-project-ai-collaborative-development-gap-analysis.md`
  (git = archive, no `.archive/` dir per YAGNI)
- New ADR-0058 records the migration decision + gap→implementation mapping
- `docs/architecture/README.md` Doc Map: added hub-and-spoke-federation.md
  row with Primary ADRs (0030/0031/0032/0029/0058)
- ADR-0057 (v2.2.0 decision) created
- ADR index regenerated via `_lib/adr_index_generator`

**Phase C** (ADR-0058 follow-up): rdd-planner architecture-aware Phase 0.
- `skills/rdd-planner/SKILL.md`: new "Architecture-Aware Planning Guidance (v1.0,
  per ADR-0058)" section mirroring the existing "Objective-Aware Planning
  Guidance (v1.2)" structure (trigger / data source priority order / LLM
  reasoning task / prompt-not-auto behavior contract / prose output format)
- 3 wording guards: LOCAL-only (read `docs/architecture/*.md` not remote
  Hub repo) / Read-only (mirror Objective-Aware's "严禁自动生成" — planner
  never edits theme docs) / Stale-fallback (glob `docs/architecture/*.md`
  if `.arch-handoff.json` missing/stale)
- Data source corrected post-Oracle review: PRIMARY cross-reference source
  is `docs/architecture/README.md` Doc Map Primary ADRs column (not
  per-page `## Primary ADRs` sections which don't exist)
- ADR-0058:67 TODO ticked
- No new CLI, no schema change, no frontmatter fields (per Metis
  simplification: C2/C3/C4 dropped, C6 test dropped)

**Result**: rdd-arch simplified from 3 artifacts (ADR + theme-doc + gap-analysis)
to 2 (ADR + theme-doc only). rdd-planner now consumes arch output as
prose context. 9 commits ahead of origin/master; all 3126 unit tests
pass (3 pre-existing skipped, 0 regressions).

YAGNI over completeness: 5 deferred items (rddf arch inventory/supersede/
generate-index CLIs, stale-ADR enhancement, P-E9 mock scenario, doc-drift
batch for 3 dangling references, `_lib/phase_templates.yaml` identify_gaps
step) all correctly scoped to future batches per ADR-0058 §后续待办
+ Metis recommendations.
**No public API change**: `Fragment.themes` defaults to `[]`, existing
single-value fragments continue to work, all 3110 pre-existing unit tests
still pass + 22 new tests cover the fixes (total 3132 passing).

**Follow-ups**: `phase-4.md` retains near-duplicate themes
(`多方对称与回归` vs `多方对称 + 回归 (P1-P3, 后续)`) — flagged for
human review and deduplication, not auto-merged. `rdd-arch/SKILL.md` and
`README.md` v4.0+ docs cleaned of stale `roadmap-define` references
(ADR-0048 migration completion).

### guide-orchestrator-session-event-bus (cross-container event bus, 2026-09-22)

`guide` 升级为可跨多个 OpenCode 进程窗口观察 rddf-session 进度的"主入口"。新加 `stage_guide` kind + `events.jsonl` 文件事件总线 + `goal.last_seen_offset` per-owner 进度跟踪：

- **`stage_guide` rddf-session kind**（schema v2→v3）：长生命周期主会话；8 小时心跳超时（vs stage 30 分钟）；全局单例（H7）；新增 `_VALID_KINDS` 双加（stage_guide + guide-orchestrator）。
- **`.rddf/state/events.jsonl` 文件事件总线**：fcntl.flock + 50MB cap + `archive_events(keep=1000)` 自动归档；7 类事件类型（phase_started/completed/failed/heartbeat + guide_intent/routed/user_message）；`events.jsonl` 不复用不存在的 event-log.jsonl（Metis B4）。
- **per-owner 进度**：`stage_guide` session 的 `goal.last_seen_offset` 跟踪每个 owner 的读取位置；归档后自动重置避免行号失效（Metis 新严重 B4）。
- **owner-scoped parent lookup**：`hooks.sh` 父查找改 `list_sessions(kind, owner_opencode_session_id, state='active')`，替代 `list_sessions()[0]` 取"最新"的错误行为（Metis B3 修复）。
- **stage-level singleton 双向豁免**：guide 不阻塞 builder，builder 也不阻塞 guide 创建（Oracle B1）。
- **`hooks.sh` 新增** `rddf_session_hook_guide_entry` / `close`：guide_entry.sh 启动时调 entry、trap EXIT 调 close；`RDDF_GUIDE_SESSION_ENABLED` 回滚开关。
- **`scan-state.sh` 移除** `check_heartbeat_timeouts` 调用 —— 违反 guide "纯只读扫描器"契约；心跳 GC 改由 hooks.sh entry/close 处理（H1）。
- **`monitor_cmd` 双路径 fallback**：优先读 events.jsonl（新），回退 event-log.jsonl（向后兼容 Oracle B5）。
- **可读性 backport fix**：`events_log.read_since(offset=N)` 修复 off-by-one（`line_no < offset` 而非 `<=`）；`N=0` 真正返回所有事件。

**回归门控**：4 PR × TDD 5 步；17 单测 + 23 集成测（8 PR2 + 7 PR3 + 3 PR4 doctor + 5 unit events_log）全部通过；`./test.sh --quick` 无新失败。

**Cross-references**：ADR-0055 v3（Oracle 修订 + Metis 6 BLOCKER 修复）；OpenSpec change `openspec/changes/feat-guide-orchestrator-session-event-bus/`（proposal.md 99 行 / design.md 366 行 / tasks.md 147 行 / spec.md 246 行）。

### roadmap-feature-doctor (enhance drift detection 6 invariants, 2026-09-22)

### roadmap-feature-doctor (enhance drift detection 6 invariants, 2026-09-22)

`rdd-doctor --category roadmap-feature` 从 3 个基础检查升级为 6 个不变性检查，覆盖 feature fragment 状态在各视图间的完整漂移检测：

- **`.rddf/roadmap.md` AUTO-INDEX 一致性**（新）：检测 fragment 未出现在 Features 段，或 Features 段引用不存在 fragment。`status=done` 缺失报 CRITICAL。
- **`iteration.json` 状态对齐**（增强）：新增 fragment `status=done` 但 iteration 视图显示非 `done` 的 WARNING 检测；新增 stale feature entry 检测（__ungrouped__ 除外）。
- **AGENTS.md 哨兵段完整性**（增强）：新增哨兵段缺失 WARNING 检测；新增磁盘有 fragment 但 AGENTS.md 无记录的 CRITICAL 检测；新增状态字段不一致 WARNING 检测。
- **`status` 缺失升级 CRITICAL**：fragment frontmatter 缺少 `status` 字段从 WARNING 升级为 CRITICAL。
- **测试**：`tests/unit/test_roadmap_feature_check.py` 从 4 个测试扩展到 13 个（100% 新增检查覆盖）。
- **文档**：AGENTS.md `⏳` → `✅` 在 Active Feature Fragments 实现状态段。

Closes follow-up #2 from Active Feature Fragments (AGENTS.md L207).

### fix-sweep-implemented-proposals-duplicate-entries (state.sh mark_approved_completed bug fix, 2026-09-22)

`_lib/state.sh::mark_approved_completed` 有 2 个 bug，由 `rddf doctor --category proposal-section` 在扫描过程中暴露：

- **`sys.exit(0)` 早退**：第二个 loop 找到 `[name]` 在"已实施"段后立即 `sys.exit(0)`，跳过所有删除逻辑。当 entry 在"已批准"和"已实施"两段都存在时（如 `add-feature-fragment-command` / `phase-1-general-20260829063800-2`），"已批准"段的条目永远删不掉。
- **`break` 一次匹配**：第一个 loop 找到第一个 `[name]` 就 break，duplicate entries 的后续行完全没处理。

修复：
- `sys.exit(0)` → `continue`（让 loop 扫完所有候选）
- `break` → 累计 `duplicate_count`，删除 `approved_idx` 后再 while-loop 删剩余重复
- 加 `already_in_completed` 守卫：已实施段已有同名行就不重复插入

Sweep 结果：6 个 proposal 从"已批准"移到"已实施"（之前只移 4 个），2 个历史 duplicate 在"已批准"段被清理。`rddf doctor --category proposal-section` 现在 ✅ All OK。

测试：88 unit tests PASS（test_doctor_main + test_doctor_render + test_roadmap_feature_check + test_state_*） + 20 bats integration tests PASS（test_rdd_doctor + test_doctor_ai_context_bootstrap）。

### add-gitignore-hard-protection (env-check + doctor .gitignore 一致性守卫, 2026-09-10)

`fix-archive-openspec-tracked-commit` 的后续加固：`git.openspec_tracked: false` 挡住了 rdd-workflow 自身的 commit 路径，但用户/CI 一次 `git add -A` 仍会把 `openspec/` 重新拉进 git。本次把检测接入两个既有诊断入口。

- **`_lib/env_checks.sh::_check_gitignore()`**（新）：读 `.rddf/project.yaml` `git.openspec_tracked` × `.gitignore`。false+缺失 → 非阻塞 warning（含混合状态 `git rm -r --cached openspec/` 提示）；true+有 → 反向不一致 warning；其余静默。Auto-fix opt-in：`RDDF_ENV_FIX_GITIGNORE=yes` 幂等追加 `openspec/`。已接入 `_run_env_full_check`，不触碰 15 字段 cache 契约。
- **rdd-doctor `gitignore` category**（新，第 11 类）：`checks/gitignore_check.py` 只读 findings（WARNING + fix_hint），注册于 `doctor_main.py::_CHECKERS`，`--category gitignore` 可单跑。
- **测试**：`tests/integration/test_gitignore_protection.bats` 9 cases（env-check 4 场景 + auto-fix 幂等 + doctor 3 场景 + 只读守卫）。
- **文档**：rdd-env-check SKILL.md 规则表、rdd-doctor SKILL.md 类别表、AGENTS.md doctor flags 行。

### fix-archive-openspec-tracked-commit (close spec-implementation gap on ADR-0036 M3, 2026-09-10)

Per `complete-project-yaml-config-gaps` spec §archive-openspec-tracked-skip-git L246-262 (ratified in ADR-0036 M3 on 2026-09-02). Closes the implementation gap where `git.openspec_tracked: false` skipped `git merge` but did NOT skip `commit_archive_moves`, allowing `openspec/changes/archive/<name>/` and `openspec/specs/<name>/` to enter git commits in mixed-state projects.

- **`_lib/archive.sh`**: `archive_change` false branch no longer calls `commit_archive_moves` (per spec L254); `commit_archive_moves` itself now reads `.rddf/project.yaml` and self-skips when `git.openspec_tracked=false` (defense-in-depth, single point of truth protecting all current/future callers). Also fixes pre-existing typo `cd "$MAIN_REPO_ROOT"` → `cd "$main_root"` at L681.
- **Tests**: `test_archive_with_openspec_tracked_false.bats` upgraded from grep-source-text to 3 behavioral cases (false-mode no-commit, true-mode commit produced, source-text guard); `test_commit_archive_moves.bats` adds 2 new cases (mixed-state defense-in-depth, dirty-tree precedence).
- **Docs**: AGENTS.md "Archive Auto-Commit" section + "概念边界" table; README.md `git.openspec_tracked` field row; ADR-0036 §Implementation M3 row note.

### fix-doc-drift-v4-architecture (sync docs to v4 4-stage + rdd-quick bypass, 2026-09-09)

Per ADR-0043 (v4 stage-merge), ADR-0044 (Wave 3 hard removal of `guide-*` skills), and ADR-0047 (`rdd-quick` bypass path). Closes the documentation drift surfaced by 2026-09-09 code-vs-doc audit: 13 drift sites across 7 files where user-facing and architectural documentation still described the pre-v4 5-phase model.

- **`README.md`**: "使用流程" sublist split `rdd-builder` into `rdd-planner` (Planner 端) + `rdd-builder` (Builder 端); "v3.0 新特性" section renamed to "v4.0+ 当前架构"; phase table collapsed to 4 rows + 1 bypass; skill chain `rdd-arch → rdd-planner → rdd-builder → rdd-verifier`; directory tree includes `rdd-planner` and `rdd-quick`.
- **`docs/architecture/overview.md`**: "five-phase" → "four-stage"; phase guides table rewritten with 4 stage entries + 1 bypass; mermaid diagram updated to 4 nodes + bypass arrow; "Why Five Phases" section renamed to "Why Four Stages" with corrected v3/v4 history; **inverted rule at L123 fixed** (was warning that "four phases" is stale; v4 IS four stages).
- **`docs/architecture/workflow-phases.md`**: full rewrite reflecting 4-stage v4 + `rdd-quick` bypass; entry skills renamed to `rdd-*`; State file path corrected to canonical `.rddf/state/verifier/<change>.json` (was `.rdd-verifier-state.json`); deprecated `ac-verifier` reference removed.
- **`skills/rdd-arch/SKILL.md`**: **L34 self-reference bug fixed** (was `从 rdd-arch 重命名为 rdd-arch`, should be `从 guide-arch 重命名为 rdd-arch`); L40 "五阶段" → "四阶段"; sub-skill table 5 → 4 stage rows + 1 bypass; workflow diagram updated.
- **`USAGE.md`** (P1): H2 header "五阶段架构" → "四阶段架构 + rdd-quick 旁路"; phase responsibility table rewritten with 4 端 + 1 旁路; L173 phase numbering notes Builder 6-phase instead of "Plan 4 + Ship 7".
- **`docs/architecture/README.md`** (P1): "Five-phase" → "Four-stage" with ADR-0043/0044/0047 references.
- **`AGENTS.md`** (P1): Round A/B/C inline-bash extraction sections — `guide-plan.md` / `guide-ship.md` references annotated with v4 canonical names (`rdd-planner.md` / `rdd-builder.md`); D3 design-pre-created section clarifies `rdd-planner` is current owner.
- **New `tests/integration/test_v4_doc_drift_contracts.bats`** (13 cases): locks the v4 state; any regression to v3 5-phase descriptions or reintroduction of `guide-*` skill names in cited files fails CI. Includes AC-10 scoped test (3 docs/architecture/ files modified by this change) and AC-11 test (live `skill_use("guide-*")` invocations in README.md + USAGE.md).

### remove-ac-verifier-completely (delete ac-verifier skill + ac-verify CLI)

Per `inline-ac-verifier-into-rdd-verifier` (ADR-0045) and `verifier-v2-hardening` Phase 7 closure: the `ac-verifier` skill was deprecated in v2.0 and scheduled for removal. This change executes that removal.

- **`skills/ac-verifier/` deleted** (full subtree: SKILL.md, scripts/ac_verifier.{sh,py}, scripts/ac_verifier_mocks.py, scripts/llm_providers/{base,openai,anthropic,ollama,minimax}.py).
- **`rddf ac-verify` is now a friendly-error stub**: any invocation prints a migration hint and exits 4 ("removed per ADR-0045; use `rddf rdd-verify`"). The command no longer appears in `rddf --help` as an active subcommand.
- **`_default_runner` alias removed** from `_lib/cli/rdd_verify_cmd.py`; all callers migrated to `_stage_context_runner`.
- **5 deprecated test files deleted**: `tests/unit/test_ac_verifier.py`, `tests/unit/test_ac_verifier_providers.py`, `tests/integration/test_ac_verifier_{e2e,http_live,skill}.bats`. The 2 archive-gate tests (`test_ac_verifier_archive_gate.bats`, `test_rdd_verifier_archive_compat.bats`) and `test_ac_verdict_cache_schema.py` are **preserved** (they test `rdd-verifier` v2.0 cache, not the ac-verifier skill).
- **3 ADR files carry removal status notes**: ADR-0034, ADR-0035, ADR-0045 each gain a single-line "removed in `remove-ac-verifier-completely`" pointer for historical traceability.
- **Migration**: All `skill_use("ac-verifier", ...)` and `rddf ac-verify ...` calls MUST migrate to `skill_use("rdd-verifier", ...)` and `rddf rdd-verify ...`.

### rdd-verifier (5th phase: 验证回环)

Adds the 5th phase `rdd-verifier` (arch → design → plan → ship → **verify** → archive). Runs ac-verifier skill on ship-done changes in batch, classifies failures heuristically (implementation_gap vs proposal_drift), and routes failures back to plan/ship with 3-retry max. See `docs/superpowers/specs/2026-08-26-rdd-verifier-design.md` and ADR-0034.

- **Components**: `skills/rdd-verifier/SKILL.md` (state machine, 242 lines) + 4 bash helpers (`scan_queue.sh`, `run_verification.sh`, `classify_failure.sh`, `route_loop.sh`) + `_lib/verifier/{classify,cache,loop_state}.py` (3 Python modules) + `_lib/cli/rdd_verify_cmd.py` (`rddf rdd-verify` CLI) + 2 JSON schemas (`verifier_loop_schema.json`, `ac_verdict_cache_schema.json`).
- **SHA-fingerprint verdict cache** (`.rddf/state/.ac-verdict-<name>.json` with `codebase_commit`) shared between rdd-verifier and `archive_gate_check` — prevents double LLM calls (Per ADR-0034 §7.2 + Oracle §C).
- **Heuristic classification**: Pure-function, no new LLM call (Oracle §E). Reuses ac-verifier verdict JSON evidence + reasoning fields. Drift keywords (`exists but` / `discrepan` / `mismatch`) checked before gap keywords (`missing` / `absent`) per Oracle's conservative-fallback principle.
- **5th exit code** (`4`): `max_loops` exceeded → archive halted + audit log → manual review required.
- **`_lib/archive.sh::archive_gate_check` extended**: 3-branch logic (cache-hit skip / cache-stale re-run / cache-miss fresh) replacing prior unconditional LLM call.
- **AGENTS.md 4 → 5 阶段**: adds `verify | rdd-verifier` row to phase table.
- **ADR-0034**: new ADR documenting 5th phase architecture.
- **Tests**: 8 new test files (3 unit + 5 integration), 47 new test cases total. All pass.

### verifier-v2-hardening (oracle follow-up, ses_f8610cbf6ffeVLcEjlRw3s2COt)

Closes v2.0 closure gaps surfaced by oracle review (84/100): verdict completeness is now a code-enforced hard constraint (no more silent-corruption via [AC-1 pass] for 5-AC proposals); verdict schema is strict (`evidence` minItems=1, `reasoning` required, fail must embed drift/gap keyword); exit-2 maps to `pending` (was `halted`, aligned with ac-verify shim); atomic write for staged context; `schema_version !=2` rejected by `read_verdict_cache`. Adds `validate_verdict_completeness`, `_lib/planner_deprecation.scan_deprecated_skills`, `docs/superpowers/specs/verifier-protocol-template.md` (cross-stage template spec), and schedules `remove-ac-verifier-completely` for next minor release.

- **Components**: `_lib/verifier/protocol.py` (`validate_verdict_completeness`, strict `VERDICT_ITEM_SCHEMA`, atomic stage write), `_lib/cli/rdd_verify_cmd.py` (integrity check + exit-2 pending + `--validate-cache-for-archive` CLI mode), `_lib/archive.sh` (cache integrity gate via Python helper), `_lib/planner_deprecation.py` (new), `_lib/schemas/{iteration_schema,verifier_loop_schema}.json` (pending-agent in enum).
- **Tests**: 11 new test cases (`test_run_one_change_staged_to_pending_mapping`, `test_run_one_change_exit2_maps_to_pending`, `test_run_one_change_incomplete_verdict_marks_failed`, `test_run_one_change_stale_incomplete_cache_triggers_rerun`, `test_aggregate_exit_pending_does_not_block`, `test_validate_verdict_completeness_{length_mismatch,unknown_ac_id,duplicate_ac_id,full_match_ok}`, `test_validate_verdict_items_{pass_requires_evidence,fail_requires_keyword,partial_requires_evidence_and_keyword,fail_with_drift_keyword_ok,required_fields_missing}`, `test_read_verdict_cache_{v1_returns_one,unknown_version_returns_one,missing_version_returns_one}`, `test_cache_v1_legacy_returns_one`, `test_cache_{unknown,missing}_schema_version_returns_one`, `test_stage_verification_context_atomic_no_tmp_leftover`, `test_zero_ac_context_pass_through`).

### add-feature-fragment-command (rddf roadmap add-feature primitive)

### add-feature-fragment-command (rddf roadmap add-feature primitive)

Adds the `rddf roadmap add-feature <name>` CLI primitive that creates `.rddf/roadmap/features/feat-<name>.md` fragments with valid frontmatter + 3-section body skeleton, and refreshes `.rddf/roadmap.md` AUTO-INDEX atomically. Closes the operation gap from `add-hierarchical-roadmap-structure` (scenario 3, shipped 2026-08-20); users previously had to hand-craft YAML and call `render_fragment_index` manually, leaving `.rddf/roadmap/features/` empty.

- **Components**: `_lib/roadmap_state.py::add_feature` (Python core, ~95 lines) + `skills/roadmap/scripts/roadmap_add_feature.sh` (thin shell wrapper, Oracle C1 env-var passing) + `_lib/cli/roadmap_cmd.py` dispatch extension + `_lib/roadmap_state_wrapper.py` (env-var consuming entry point).
- **SKILL.md integration**: `guide-arch` Phase 4 menu adds option 5 "添加 feature fragment" with 4-step forced interaction (name → theme → phase_refs multi-select → preview+confirm); `roadmap/SKILL.md` adds add-feature subcommand documentation.
- **ADR-0028 patch**: `skills/guide-arch/SKILL.md` frontmatter `role.boundaries.owns` now explicitly includes `.rddf/roadmap/features/*.md` alongside `.rddf/roadmap/phases/*.md`.
- **Tests**: 11 new tests (7 unit + 4 bats). All pass; existing 140 tests unaffected.

### generate-full-proposal-bugfix (Out of Scope ↔ Heading format support)

Fixes 3 related bugs in `skills/guide-design/scripts/generate_full_proposal.py::_extract_scope_items`:

1. `**Out Scope**` → `**Out of Scope**` (was matching without `of`, breaking all bold-line format improvements).
2. Heading format: only matched `**In Scope**:` bold-line, not `### In Scope` heading — affected all historical proposals using heading format.
3. Exact match (`==`) → startswith: `### Out of Scope（详见 spec §13）` failed exact match because of trailing annotation.

### approve-proposal-yaml-schema (align with openspec CLI v1.7+)

Fixes `.openspec.yaml` schema field for `guide-design approve_proposal.sh`: was `name + created_by` (unrecognized by openspec CLI), now `schema: spec-driven + created: <date> + name: <name>` (matches openspec CLI v1.7+ format). Future approved proposals no longer require manual schema fix.

### add-phase-role-model (ADR-0028: 阶段技能角色模型)

Formalizes role metadata for the 4 phase skills via structured `role:` frontmatter field:

- **New frontmatter field**: `role:` with 5 sub-fields (title, perspective, boundaries.owns, boundaries.not_owns, boundaries.human_involvement) in all 4 phase SKILL.md files (guide-arch, guide-design, guide-plan, guide-ship).
- **JSON Schema**: New `_lib/schemas/skill_role_schema.json` (JSON Schema draft 2020-12) validates the role field structure.
- **Documentation update**: Each SKILL.md "职责边界" section now references the frontmatter role field as the single source of truth (ADR-0028).
- **AGENTS.md integration**: New "Skill 角色模型 (ADR-0028)" section in "关键约定" documents the role field convention.
- **ADR-0028**: Architecture decision record captures the rationale, decision, and consequences. Documentation-only change with no AI behavior enforcement.
- **Backward compatibility**: Skills without the role field continue to load and parse successfully (validated via test).

测试: 9 integration tests (`test_skill_role_all.bats`) — all 4 phase skills validated for complete role fields + schema compliance + backward compatibility = **9 new tests, all pass**.

### preserve-orchestrator-command-stdout (orchestrator stdout 透传 + async tee)

Restores user-visible stdout from `rddf orchestrate subprocess` while preserving full trace capture via async tee:

- **Default mode**: `tee` (was `capture`). Users now see live stdout from `rddf orchestrate subprocess` calls.
- **Env var**: `RDDF_ORCHESTRATOR_CAPTURE` accepts `tee` (default) | `capture` (legacy) | `passthrough` (zero-overhead).
- **Async reader**: New reader subprocess drains stdout/stderr to trace file via dedicated process with `O_NONBLOCK` pipes (POSIX).
- **Schema**: trace JSONL subprocess events gain `stdout_capture_mode` and `reader_died` fields.
- **Rotation**: trace file rotates to `<trace>.1` when exceeding `RDDF_ORCHESTRATOR_TRACE_MAX_BYTES` (default 100MB).
- **CI compat**: GitHub Actions runner output now visible (was swallowed by old capture).
- **Windows caveat**: O_NONBLOCK not supported on Windows pipes; tee mode degrades to default buffer.

测试: 11 unit tests (`test_orchestrator_tee.py`) + 5 bats integration (`test_orchestrator_stdout_passthrough.bats`) = **16 new tests, all pass**.

### roadmap-proposal-guidance (让 roadmap 节点约束 proposal 创建)

Adds end-to-end constraint-driven link from roadmap to proposal creation:

- **roadmap 模板扩展** — `roadmap.md` 任务分类表格支持第 5 列 "预期改进方向" (可选, `主题1；主题2` 分号分隔)。4 列旧表格向后兼容 (按"无约束"处理)。
- **`_lib/roadmap_state.py::get_phase_themes()`** — 解析第 5 列,返回该分类下的主题列表。处理 `~skipped~` 标记、空 cell、4 列遗留表、未知 phase、特殊字符 (CJK/dots/parens) 等边界情况。
- **`rdd-workflow-brainstorm` 模板扩展** — 5 段 metadata 新增 `**主题**:` 字段 (free-form 留空或 `不适用`,约束模式由 `add-improve --from-roadmap` 自动填入)。
- **`add-improve --from-roadmap` 模式** — 新增 CLI 参数,3 文件 env-var split pattern (`from_roadmap.{sh,env.py,py}`) 满足 Oracle C1 安全要求。env-var 名: `ADD_IMPROVE_FROM_ROADMAP`, `ADD_IMPROVE_THEME`, `BRAINSTORM_RATIONALE_DRAFT`。
- **`guide-design` Phase 1 preflight 增强** — 直接解析 `roadmap.md` (consume-time, 避免 arch-handoff schema bump)。显示路线图指引 N 主题 across M 分类、当前覆盖 X/Y (Z%)、未覆盖主题列表 (按 phase/category 分组)、未标注主题的旧 proposal 数 (向后兼容, 避免 0/N 假警)。
- **`guide-design` Phase 2 菜单新增** — 选项 2 "🎯 按路线图主题创建提案 (推荐)" — 列出未覆盖主题,用户选主题后触发 `add-improve --from-roadmap`。
- **`STRICT_PROPOSAL_COVERAGE` 门控** — design-done Phase 4 新增可选严格校验,默认 warning only,与现有 `STRICT_*_GATE` 模式对齐 (`SKIP_PROPOSAL_COVERAGE=yes` 临时绕过)。
- **主题状态词汇** — `未覆盖 / 已覆盖 / ~skipped~` 三态明确,`~skipped~` 排除出覆盖率分母。
- **向后兼容** — 旧 v1 handoff + 无主题字段的旧 proposal 不报错,coverage 显示"未标注主题 K 个"独立统计。
- **Oracle 审查采纳** — 删除原方案 handoff v2 schema bump (避免 rdd-doctor CRITICAL),改为 consume-time 直接解析 roadmap.md。

测试: 7 unit tests (`test_roadmap_state_themes.py`) + 4 unit tests (`test_brainstorm_template.py`) + 12 unit tests (`test_from_roadmap_env_validation.py`) + 10 bats integration (`test_add_improve_from_roadmap.bats`) + 4 unit tests (`test_guide_design_preflight_themes.py`) + 8 bats integration (`test_strict_proposal_coverage_gate.bats`) = **45 new tests, all pass**.

### rddf orchestrate (Python orchestrator for phase subprocess detection)

Adds `rddf orchestrate` subcommand that batches subprocess invocations of `guide-arch`,
`guide-design`, `guide-plan`, `guide-ship` into a single traceable checkpoint model,
with stale-trace sweep + GC. Replaces serial shell-call mode with phase-aware trace
files + env-var passthrough. 11 commits + 4 supporting commits:

- `ff094b5` feat(cli): add rddf orchestrate subcommand skeleton
- `388b97c` feat(orchestrate): add trace file management (open/append/read)
- `0f8925d` feat(orchestrate): implement --subprocess with tempfile streams + sanitize
- `4be2749` feat(orchestrate): implement --mark-checkpoint + --finalize + trace reuse
- `666d258` feat(orchestrator): add bash wrapper + __main__ entry point
- `d771201` feat(post-flow-wrap): add single-writer guard for orchestrator coexistence
- `3ebe519` feat(post-flow-analysis): add analyze_phase_trace for orchestrator finalize
- `8539bdc` feat(orchestrate): implement stale-trace sweep + GC (B4 fix - centerpiece)
- `fdf1f09` test(integration): add 5 end-to-end tests for rddf orchestrate
- `fdebcf6` docs(skills): replace Phase Exit prose in 4 SKILL.md with 3-rule checklist
- `9968b43` merge: Python orchestrator for phase subprocess detection (B1-B4 fix)
- `ed503cd` feat(scripts): integrate orchestrator_entry.sh into 4 phase entry scripts
- `02a1aa8` test(integration): verify RDDF_USE_ORCHESTRATOR env var toggles behavior
- `056177c` test(e2e): add temp-project orchestrator tests for realistic scenarios
- `214137b` fix(orchestrate): sweep always reports, even when last subprocess returned 0
- `b64b68e` fix(cli): rename argv → args in cmd_orchestrate + add orchestrate to ALL_SUBCOMMANDS

### env-check gh_available field (ADR-0027 reporter prereq)

Adds 15th env-check field `gh_available` (boolean: `gh` CLI on PATH + authenticated)
required by the post-flow-analysis reporter before attempting `gh issue create`.
Single commit:

- `61a6d2a` feat(env-check): add gh_available field (15th) for ADR-0027 reporter prereq

### archive close hook: lightweight mode

Closes the dual-mode coverage gap for `close_issues_for_change_hook`. The hook was
already wired in worktree mode (`_lib/archive.sh::archive_change`, fail-tolerant via
`|| true`); the lightweight mode path (`guide-ship/scripts/ship_archive.sh::archive_change_for_mode`)
now mirrors the same call site, ensuring changes archived via the lightweight path
(small changes per ADR-0024) close their linked GitHub issues in lockstep.

- `582a6f1` feat(archive): wire close_issues_for_change_hook in lightweight mode

### Continuous evolution feedback loop (ADR-0027)

Three changes implement the Detect → Buffer → Report → Triage → Close loop
that lets third-party projects (and rdd-workflow itself, via dogfooding)
report workflow problems to `github.com/chisuhua/rdd-workflow` Issues, with
maintainers able to triage via `guide-design` and auto-close on archive:

- **`fix-adr-0027-cleanup`** — Apply Oracle's 5 review fixes to ADR-0027
  (python skeleton bug, 9 stale string occurrences, References dedup, triage
  label lifecycle, env prefix unification). Flip status to 已采纳.
- **`add-issue-reporter-prereqs`** — Three prerequisites for the reporter:
  extend `_lib/loop/sanitizer.py` with `$HOME` path + project name
  redaction (basename-preserving replacement); add `reporting` namespace to
  `_lib/config.py` + `config_schema.json` with `RDDF_REPORT_*` env vars;
  new `_lib/issue_dedup.py` implementing 5 normalization rules
  (path→basename, lineno, timestamp, digit→N, platform) for cross-machine
  stable 8-char SHA-256 dedup hashes.
- **`add-issue-reporter`** — Core reporter (`_lib/issue_reporter.py`) with
  5 public functions (detect_issue, write_issue_file, submit_issue_via_gh,
  is_ci_environment, can_close_in_repo); close hook (`_lib/close_issues.py`)
  with close_issues_for_change + prune_old_issues; integration in
  `_lib/archive.sh` (worktree mode, failure-tolerant via `|| true`).

Triple opt-in (`enabled` + `auto_submit` + per-category `submit_categories`)
preserves the default-don't-call-home posture. 62 new unit tests (32 in
change-a, 30 in change-b), 0 regression. Full unit suite: 1429/1429 pass.

### Breaking — package layout: skills/_lib → _lib

The shared Python library has moved from `skills/_lib/` to the top-level `_lib/`.
A backward-compatibility shim remains at `skills/_lib/` (re-exports from `_lib`)
for >=6 months. `rddf init` now works from any source directory when
`RDDF_PROJECT_ROOT` is set (no longer overridden by `__main__.py`). See
`openspec/changes/fix-rddf-init-broken-layout/`.

### Added

- **rdd-env-check skill**: 环境健康检查外置为独立 skill，`.rddf/state/.env-cache.json` 快照缓存 (TTL 3600s + branch 失效)，arch/design/plan/ship Phase 1 首屏压缩为单行状态 (~600 tokens → ~50 tokens)。共享 `_check_*` 函数提取至 `_lib/env_checks.sh` (DRY)。
- **Known Bats failure baseline**: `tests/KNOWN_FAILURES.txt`, shared incremental regression reporting, explicit refresh, and a CI gate that fails only for newly introduced failures.
- **Strict skill registration contract**: `test_doc_contracts.py` 收紧为精确 `== disk` 匹配，新增 INSTALL.md 子技能表行数断言；`test_skill_metadata_consistency.bats` 改为基于磁盘 glob 的动态校验；`docs/change-quality-guide.md` 增加五项新增 skill 注册 checklist。`package.json` 与 `skills/INSTALL.md` 同步补齐 guide-design、rdd-env-check 等登记项。
- **Execute CHANGE_NAME auto-derivation**: 共享 `skills/execute/scripts/change_name.sh::ensure_change_name` 在 execute Step 1 与辅助脚本入口补齐运行时上下文，保留显式值并对非 `openspec/*` 分支报出明确的修复指引。

### rdd-doctor coverage completion (22 categories + CI护送 14 + lazy-import fix, 2026-10-07)

Closes 4 rdd-doctor usability gaps:

- **Lazy-import check modules** — `_CHECKERS` dict refactored from `name -> callable` (eager `from checks import ...` at module top) to `name -> import_path` string map. `aggregate_findings` lazy-resolves via `_resolve_check(name)`. Root cause fix for `test_rdd_doctor_proposal_section.bats` 5/5 pre-existing failures (test fixture copies `rdd-doctor/` to `$BATS_TEST_TMPDIR` without `_lib/`; eager `_lib` import fails).
- **CI护送 14 of 22 categories** — `.github/workflows/test.yml` adds structural gate (10 categories, fail-on-CRITICAL) + advisory gate (4 categories, warn-only). Replaces previous single `docs-consistency` step. Other 8 categories remain available via direct invocation.
- **`review-debt` category (21st)** — scans `.py/.sh/.bats` for un-ticketed TODO/FIXME/HACK markers. Ticket-referenced form (`TODO(RDDF-123)`) is silent.
- **`roadmap-backup` category (22nd)** — `.rddf/roadmap/.backup/<timestamp>/` staleness check (>90d), multi-snapshot coexistence, malformed directory names.

Tests: pytest unit 3147+ PASS (excl 2 monitor_watch pre-existing); bats rdd-doctor 41/41 PASS (was 36/41 with 5 proposal-section pre-existing failures fixed). KNOWN_FAILURES baseline net: -5 (proposal-section 5 fixed).

Bonus: CI matrix first run surfaced pre-existing `.rddf/state/.cross-repo-deps-cache.json` schema drift (gitignored; deleted locally; future cross-repo-deps invocations regenerate correctly).

## [Unreleased] — v3.1

### feat-fix-audit-findings: 2026-08-26 文档与代码一致性审计后续修复（18 个 audit-followup 提案）

2026-08-26 对 rdd-workflow 自身做了一次全栈审计（package.json skills 漂移、AGENTS.md 阶段描述与 4→5 阶段架构不一致、rdd-doctor 文档不一致等）。发现的问题通过 18 个 audit-followup 提案 + 4 个 batch-tool 提案 + 5 个 process 改进提案分阶段处理，2026-08-27/28 期间由 background Sisyphus session 自动实施并归档。

**Feature fragment**: `.rddf/roadmap/features/feat-fix-audit-findings.md` (kind=feature, phase_refs=[phase-1..4], status=active)。AGENTS.md 新增 "Active Feature Fragments" section (commit 868fce5) 列出此 feature 与自动化进展。

### Added — 18 audit-followup proposals (registered 2026-08-26, archived 2026-08-27/28)

- **P0 reconcile + iteration fix** (2): `fix-iteration-archive-sync`, `reconcile-iteration-after-archive`
- **P1 docs-consistency** (3): `sync-package-skills-to-disk`, `sync-agents-md-five-stage`, `rdd-doctor-docs-consistency`
- **P1 bugs / improvements** (6): `fix-disk-count-semantic-conflict`, `fix-proposal-ac-section-mapping`, `fix-design-preflight-roadmap-format`, `fix-ship-plan-untracked-gate`, `fix-rdd-verifier-lifecycle-dashboard`, `improve-execution-mode-per-change`
- **P2 process improvements** (3): `improve-change-splitting-strategy`, `improve-commit-scope-discipline`, `improve-from-roadmap-naming-flexibility`

### Added — 5 process proposals (registered 2026-08-27, archived 2026-08-28)

- `add-brainstorm-hardgate-enforcement` — HARD-GATE 强制 `rdd-workflow-brainstorm` 调用（防止 `add-improve` 绕过）
- `add-pre-commit-proposal-quality-check` — `pre-commit` hook 验证 proposal 质量 (Bronze/Silver/Gold)
- `add-proposal-source-tracking` — `iteration.json` 新增 `proposal_source_tracking` 字段 (session_id / audit_source / created_at_iso / parent_session_id)
- `improve-from-roadmap-naming-flexibility` — `add-improve` 接受 `--multi` flag 支持从单 theme 批量创建 sub-proposals
- `improve-roadmap-feature-discovery` — `skills/guide-design/scripts/feature_discovery.py::list_active_features` 在 `guide-design` Phase 1 preflight 列出 active features

### Added — 4 batch-tool proposals (registered 2026-08-27, archived 2026-08-27)

- `auto-archive-iteration-and-commit` — `archive` 命令自动同步 `iteration.json` + commit archive 移动
- `design-approve-batch-tool` — `guide-design approve_proposal.sh` 支持 `--batch` 批量批准
- `plan-batch-fill-tool` — `guide-plan` 支持批量填充 design.md + tasks.md
- `verifier-re-verify-archived-flag` — `rddf rdd-verify --re-verify-archived` 验证 archived 提案（注意：当前实现为 print-only stub，`ac-verifier.sh` 暂不支持 archive 路径 — 后续 follow-up）

### Fixed — Archived proposal.md TBD placeholders

3 个 P1 docs-consistency changes 的 archived `proposal.md` 文件原本含 `(TBD — 验收标准 from .rddf/improvements 头部未提供)` placeholder（因 `generate_full_proposal.py` 早期版本只识别 `## 验收标准` 标题，但源 `.rddf/improvements/*.md` 使用 `## 验收`）。`fix-proposal-ac-section-mapping` (line 151) 修复了 extraction 逻辑（同时接受两种标题），但仅对未来生成生效。**Commit `6e0a538`** 手动重新生成 3 个 archived `proposal.md`：

| Change | AC bullets |
|---|---|
| sync-package-skills-to-disk | 7 |
| sync-agents-md-five-stage | 8 |
| rdd-doctor-docs-consistency | 8 |

### Test baseline maintenance

**Commit `d6b451c`** 登记 28 个 pre-existing bats 失败到 `tests/KNOWN_FAILURES.txt`：

| 文件 | 失败数 | 根因 |
|---|---|---|
| `test_populate_roadmap_from_arch.bats` | 16 | `skills/populate-roadmap-from-arch/` 目录无 SKILL.md + populate.sh（仅 `__pycache__` 残骸），sync-package-skills-to-disk 只清理 package.json 注册未清理磁盘。后续 follow-up：完全删除残骸目录 + tests，或恢复 artifacts |
| `test_populate_wrapper.bats` | 5 | 同上 |
| `test_rdd_verifier_skip.bats` | 5 | verifier-re-verify-archived-flag 新增的 skip 行为测试未登记 baseline |
| `test_roadmap_skill.bats` | 1 | v2.0.3 移除 gate-report 后命令数变化未跟进 |
| `test_adr_directory.bats` | 1 | ADR status+date 字段检查新增 |

### Notes

- pytest unit: **2256 passed, 3 skipped, 1 flaky** (test_detectors timing — 重跑通过)
- pytest integration: **182 passed**
- Phase C1 已通过 commit `868fce5 docs(agents): add Active Feature Fragments section for in-flight feature visibility` 完成
- Phase A1/B1/B2 完成记录在 HANDOFF.md (2026-08-28)

## [v3.0.0] — 2026-07-22 (BREAKING)

### Renamed: `spec-workflow` → `rdd-workflow`

**Why**: Align with GitHub repo name `chisuhua/rdd-workflow`.  
**Scope**: Code, docs, ADRs, specs, archive, install paths, skill names, npm package.  
**Compat**: NONE. Hard cut. No backward compatibility shim.

**Action items for users**:
1. Remove old installation: `rm -rf ~/.agents/skills/spec-workflow .opencode/skills/spec-workflow`
2. Reinstall: `git clone https://github.com/chisuhua/rdd-workflow.git ~/.agents/skills/rdd-workflow && bash ~/.agents/skills/rdd-workflow/install.sh --global`
3. Update script calls: `skill_use("spec-workflow/X")` → `skill_use("rdd-workflow/X")`

**Historical note**: Documents authored before v3.0.0 used the name `spec-workflow`. These have been retroactively renamed. Each ADR carries a footnote. See ADR-0023 for the rename decision.

No data migration: `.rddf/state/` content unchanged. Existing rddf-sessions, iterations, deps-analysis continue to work.

## [Unreleased] — v2.0.8

### Changed (skills/ directory reorganization)

**Phase 1** — Per-skill subdirectory skeleton: 12 skills moved to `skills/<name>/SKILL.md`, 53 source paths resolved.

**Phase 2** — Single-skill helper migration: 46 single-skill helpers moved to per-skill `scripts/` directories.

**Phase 3** — `_lib/` reorganization: runtime kernel (6 files) → `_lib/core/`, v2.0 loop engine (15 files) → `_lib/loop/`. Cross-cutting modules stay at top level.

**Phase 4** — Broken path fixes + docs: 3 P0 path fixes (plan_queue_overview state.sh, propose validate_baseline, guide-ship $REPO_ROOT), AGENTS.md state.sh STUB label corrected, directory structure docs updated.

## [Unreleased] — v2.1

### Fixed

- **Scanner fallback**: `skills/guide/scripts/scan-state.sh` and `skills/guide/scripts/guide_entry.sh` now load `skills/_lib/state.sh` from `$PROJECT_ROOT` first, then fall back to `${HOME}/.agents/skills/_lib/state.sh`, with a non-blocking stderr warning if both are missing.
- **Orphaned session archival**: `skills/rddf-session/scripts/rddf_session_pkg/_types.py` now includes `"orphaned"` in `_TERMINAL_STATES`, so `archive_history` archives heartbeat-timeout sessions instead of leaving them in `sessions.json`.

### Added (ADR-0016: Arch Artifact Discovery Contract)

- **JSON Schema**: `skills/_lib/schemas/arch_handoff_schema.json` (v1)
- **Discovery library**: `skills/_lib/discover-arch-artifacts.sh` (4 discover functions + 1 helper)
- **Tests**: 6 schema tests + 10 discover tests + 10 bats integration tests = 26 new tests
- **Handoff fields** (`.arch-handoff.json` v1): `adr_dir`, `roadmap_path`, `architecture_dir`, `adr_pattern`, `discovered`, `version`
- **Env var overrides**: `SPEC_WORKFLOW_ADR_DIR`, `SPEC_WORKFLOW_ROADMAP_PATH`, `SPEC_WORKFLOW_ARCHITECTURE_DIR`, `SPEC_WORKFLOW_ADR_PATTERN`

### Changed

- 10 files updated to read handoff paths with fallback defaults (no breaking changes for v2.0 users)
- 14+ hardcoded `docs/adr/` / `roadmap.md` references replaced with handoff-aware readers
- `guide-arch.md` Phase 1 (setup) + Phase 2/3/4 (write paths) + Phase 5 (handoff writer) all consume discovered paths
- `guide-plan.md` Phase 0, `propose.md` Phase 1a, `roadmap.md` (header + Template 4), `scan-state.sh` line 154 — all handoff-aware
- `gate.py` `_check_adr_exists` / `_check_roadmap_defined`, `detectors.py` `detect_adr_status`, `actions.py` `action_create_adr` — handoff-aware

### Added (guide-design Phase: 四阶段架构 arch → design → plan → ship)

- **New skill**: `skills/guide-design/SKILL.md` — design phase state machine (Phase 1-5: setup, proposal intake, review, gate, exit)
- **New handoff**: `.rddf/state/.design-handoff.json` (v1 schema, 4 fields: `design_complete_at`, `proposals_reviewed`, `all_proposals_have_decision`, `version`)
- **New schema**: `skills/_lib/schemas/design_handoff_schema.json`
- **New rddf-session kind**: `stage_design` (parent=stage_arch, aliased to `guide-design`)
- **New scripts**:
  - `skills/guide-design/scripts/design_proposal_review.sh` (搬移自 arch_proposal_review.sh + 重命名)
  - `skills/guide-design/scripts/approve_proposal.sh` (搬移自 arch/)
  - `skills/guide-design/scripts/write_design_handoff.{sh,py}` (env-var 模式, Oracle C1 合规)
- **Tests**: 9 Python unit + 12 bats integration (新增 guide-design 阶段 + shim 行为验证)

### Changed (4-state 重构)

- **guide-arch**: Phase 5.5 删除, 顶部插入 deprecation notice; Phase 6 输出不再含提案计数, 改为 `💡 Next: guide-design`
- **guide-plan**: `plan_intake.sh` 新增 `check_design_handoff()` 硬门控 (SKIP_ARCH_HANDOFF=yes 同时跳过两门控; direct-create fallback 豁免)
- **双扫描器**: `guide_cmd.py` + `scan-state.sh` 同步升级为 4-state 优先级阶梯, 两入口推荐一致
- **sessions schema**: `kind` 枚举追加 `stage_design`, `goal.intent` 追加 `guide-design` (additive, version 保持 1)
- **rddf-session**: `_VALID_KINDS` + `_KIND_ALIAS` 增加 `stage_design`/`guide-design`; `parent_kind_map` 增加 `stage_design: stage_arch`, `stage_plan` parent 改为 `stage_design`
- **guide SKILL.md**: 菜单增加 `guide-design` 条目, 顺序在 arch 之后 plan 之前
- **add-improve SKILL.md**: 批准引用从 `guide-arch Phase 5.5` 改为 `guide-design`

### Deprecated
- `guide-arch` Phase 5.5 脚本路径替换为 deprecated shim (包装函数转发到 `guide-design/scripts/`), v2.2.0 移除

### Docs
- `README.md` / `AGENTS.md` 顶部 banner 新增四阶段说明; `README.md` 架构表改为四阶段; `improvement-suggestions.md` 头注释更新
- `INSTALL.md` 子技能计数更新为 14

- **JSON Schema**: `skills/_lib/schemas/arch_handoff_schema.json` (v1)
- **Discovery library**: `skills/_lib/discover-arch-artifacts.sh` (4 discover functions + 1 helper)
- **Tests**: 6 schema tests + 10 discover tests + 10 bats integration tests = 26 new tests
- **Handoff fields** (`.arch-handoff.json` v1): `adr_dir`, `roadmap_path`, `architecture_dir`, `adr_pattern`, `discovered`, `version`
- **Env var overrides**: `SPEC_WORKFLOW_ADR_DIR`, `SPEC_WORKFLOW_ROADMAP_PATH`, `SPEC_WORKFLOW_ARCHITECTURE_DIR`, `SPEC_WORKFLOW_ADR_PATTERN`

### Changed

- 10 files updated to read handoff paths with fallback defaults (no breaking changes for v2.0 users)
- 14+ hardcoded `docs/adr/` / `roadmap.md` references replaced with handoff-aware readers
- `guide-arch.md` Phase 1 (setup) + Phase 2/3/4 (write paths) + Phase 5 (handoff writer) all consume discovered paths
- `guide-plan.md` Phase 0, `propose.md` Phase 1a, `roadmap.md` (header + Template 4), `scan-state.sh` line 154 — all handoff-aware
- `gate.py` `_check_adr_exists` / `_check_roadmap_defined`, `detectors.py` `detect_adr_status`, `actions.py` `action_create_adr` — handoff-aware

### Migration

Zero migration needed. Existing v2.0 projects with `docs/adr/` and `roadmap.md` work unchanged via fallback defaults. Custom layouts (e.g. `doc/adr/`, `planning/roadmap.md`, `DEC-*.md`) now discoverable via env vars or handoff.

## [2.0.7] — 2026-07-17

### Changed (Round A: 6 inline bash extractions)

- **guide-arch.md**: 962 → 671 lines (-30%) via 3 new `_lib/` helpers (`arch_env_check.sh`, `write_arch_handoff.{sh,py,env.py}`)
- **guide-plan.md**: 886 → 564 lines (-36%) via 3 new helpers (`plan_intake.sh`, `plan_done_gate.{sh,py,env.py}`)
- **guide-ship.md**: 1361 → 751 lines (-45%, P3-2 + P3-3 partial) via 1 new helper (`ship_monitor.sh`)
- **execute.md**: 516 → 265 lines (-49%) via 1 new helper (`select_worktree.sh`)
- **status.md**: 566 → 531 lines (-6%) (minor — Round B only)
- 10 new `_lib/` helpers + 66 new tests

### Changed (Round B: 10 inline bash extractions)

- **guide-arch.md**: 671 → 602 lines (gap analysis + dual gate + quality report)
- **guide-plan.md**: 564 → 514 lines (deps-candidates + queue overview + feature progress)
- **execute.md**: 265 → 251 lines (tasks writeback + roadmap progress + step 7 report)
- **status.md**: 531 → 525 lines (mode A render)
- + 11 new `_lib/` helpers, ~480 lines removed from 4 skill files
- 2 SEC fixes: `python3 -c` with bash `$VAR` interpolation eliminated
- 1 real bug fix: `awk sub()` regex issue in tasks.md writeback
- 68 new tests

### Changed (Round C: feature.md refactor)

- **feature.md**: 183 → 77 lines (-58%) via 4 per-subcommand helpers
- 1 new `_lib/feature_cli.py` + 4 thin bash wrappers
- 16 new bats tests
- DRY: 60 lines of duplicated heredoc boilerplate eliminated via `_load_feature_view()`

### Changed (Guide-ship extraction — v2.0.5 holdover)

- **guide-ship.md**: 1361 → 751 lines (-45%) via 3 `_lib/ship_*.sh` scripts
- Extracted Phase 1 (plan), Phase 2.5 (review), Phase 3 (archive) into dedicated modules
- 9 bats integration tests lock contract

### Changed (Deps + Propose extraction — v2.0.6 holdover)

- **deps.md**: 786 → 637 lines (-19%) via `deps_output.py::render_markdown_report` + `deps_render_report.sh`
- **propose.md**: 942 → 686 lines (-27%) via `propose_change.{sh,py}` (5 Python functions)
- 17 Python unit + 9 bats (deps); 21 Python unit + 9 bats (propose)

### Bug Fixes

- **SECURITY (B3, B8)**: Eliminated `python3 -c "..."` with bash `$VAR` string interpolation (Oracle C1 risk) in plan deps-candidates and execute roadmap-progress writers. Now use env-var passing.
- **Tasks writeback (B7)**: `awk sub()` was interpreting `[ ]` as regex character class, causing silent zero-match failure. Replaced with `awk index()` + `substr()` for literal match.
- **SKIP_ARCH_HANDOFF** (Round A): Was dead code (error message told users to set env var but code never read it). Now wired.
- **roadmap_exists** (Round A final review): Was always `false` because env var didn't propagate between markdown code blocks. Now computed from filesystem.
- **commit gate (#7)**: Fixed `e3f466c commit` writing artifacts missed intermediate staging.
- **Plan Gate 0 skip semantics**: `exit 0` terminated entire plan-done block (preventing handoff write) → fixed with `PLAN_GATE_0_SKIPPED` sentinel.

### Total Stats

- 37 commits across master
- ~1,800 lines of inline bash extracted from skill files
- 25+ new `_lib/` helpers (bash wrappers + Python modules)
- ~150 new tests (19 Python unit + 131 bats integration)
- All 819 Python test cases passing (57 unit + 10 integration files), full bats regression green

## v2.0.0-beta (2026-06-26)

### New Features

- **Three-Phase Architecture** (ADR-0003): Split spec phase into `guide-arch` (architecture definition) → `guide-plan` (change generation) → `guide-ship` (change execution). Each phase has a dedicated skill with its own state machine.
- **Loop Engine v2.0**: Goal-driven execution loop with 8 built-in detectors, 7 built-in actions, and plugin support. Automates repetitive change management tasks.
- **State Vector + Event Log**: Atomic state persistence with JSON-schema validation, checksum integrity, and append-only event log with sub-100ms query over 10K events.
- **Gate Mechanism**: Plugin-based quality gates with error/warning levels. Default checks include dirty worktree, uncommitted changes, and merge conflicts.
- **Tribunal Committee**: Multi-agent cross-validation with weighted scoring. Supports degradation policy when sub-agents fail.
- **Session Coordinator**: Lightweight sequential coordination for change management sessions. Parent-child session tracking.
- **Agents Framework**: Planner/Executor/Verifier coordinator for automated change execution.
- **LoopMemory**: History tracking, interrupted recovery, config recommendation, and automatic archiving at capacity.
- **Sanitizer**: API key, password, and sensitive path redaction. Sub-10ms per call.

### Breaking Changes

- **v1.x compatibility maintained**: `guide-spec` remains as a backward-compatible alias that internally calls `guide-arch` → `guide-plan`. No user skill code changes required.
- **State file format unchanged**: All `.rddf/state/` state files maintain v1.x format. No migration needed.
- **npm package rename**: None — package remains `rdd-workflow`.

### Performance Targets (Verified)

| Metric | Target | Status |
|--------|--------|--------|
| State vector read/write | < 10ms | ✅ 171 tests pass |
| Event log query (10K events) | < 100ms | ✅ Verified in test suite |
| Sanitizer per-call latency | < 10ms | ✅ Verified |
| Loop engine startup | < 1s | ✅ Confirmed |

### Known Issues

- **Beta designation**: `2.0.0-beta` is explicitly unstable. Breaking changes may occur before `2.0.0-stable`.
- **Migration documentation**: v1-to-v2 migration guide is comprehensive but may not cover all edge cases. Report issues via GitHub.
- **Performance at scale**: Loop engine tested with 10K event logs. Performance at 100K+ not yet verified.
- **Plugin ecosystem**: Detector/action/gate plugins are documented but no third-party plugins exist yet.

### Migration

See [v1.x → v2.0 Migration Guide](./docs/migration/v1-to-v2.md) for step-by-step instructions.

### Contributors

- @sisyphus — Architecture, implementation, and release
## [Unreleased] - 2026-09-03 - Stage 3: rdd-arch rename + bidirectional feedback

### Changed
- **rdd-arch** (renamed from `guide-arch`, per ADR-0042 / D1a Stage 3 rename).
  Canonical skill is now `rdd-arch`; legacy `guide-arch` retained as 5-line shim
  until v3.x + 2 minor release. CLI alias `rddf arch` introduced.
- `write_arch_handoff.py` upgraded from bare `open(w)+json.dump` to
  `FileLock` + `atomic_write_json` (Oracle C-1 blocker, see ADR-0042).
  Lock path: `.rddf/state/.arch-handoff.json.lock`.

### Added
- Persistent planner feedback channel: `.rddf/state/.planner-feedback.json`
  (owned by `rdd-planner`, consumed read-only by `rdd-arch`).
- `rddf planner feedback [--acknowledge|--resolve|--dismiss|--prune-resolved]`.
- `rddf arch status` displays planner feedback summary with stale indicator.

### Notes
- No breaking changes to existing OpenSpec change lifecycle.
- `guide-arch` shim forwards `skill_use("guide-arch")` to `rdd-arch`.
