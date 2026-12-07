# RDD Workflow

> ⚠️ **v4.0+ (2026-09-04): 工作流采用四阶段架构 (rdd-arch → rdd-planner → rdd-builder → rdd-verifier)**
>
> 提案管理（创建、审查、批准/拒绝/延迟）已从 `rdd-arch` Phase 5.5 迁移到独立的 `rdd-builder` 阶段。
> AC 验证从 archive 内嵌 ac-verifier 升级为独立的 `rdd-verifier` 阶段（per ADR-0034），并在 v2.0 内联为自包含 LLM 验证协议（per ADR-0045，执行 agent 自身即 LLM，无需 `AC_LLM_*` 配置）。
> 存量项目请先运行 `skill_use("rdd-builder")` 审查提案，再运行 `skill_use("rdd-verifier")` 补做验证。

[![npm version](https://img.shields.io/npm/v/rdd-workflow.svg)](https://www.npmjs.com/package/rdd-workflow)

## Install

```bash
# Latest stable (v4.0+)
npm install rdd-workflow@latest

# v4 specific (recommended for new projects)
npm install rdd-workflow@4
```

OpenSpec 工作流技能包 - manage changes via propose → plan → execute → status → archive lifecycle.

## 安装

### 全局安装（跨项目可用，推荐）

```bash
git clone https://github.com/chisuhua/rdd-workflow.git ~/.agents/skills/rdd-workflow
bash ~/.agents/skills/rdd-workflow/install.sh --global
```

安装后：
- **27 个子技能** symlink 到 `~/.agents/skills/` → OpenCode 在任何项目下自动发现
- **Python 依赖** 自动安装（`pip install --user -r requirements.txt`）
- **`_lib` Python 路径** 写入 `.pth` 文件 → 任何项目 `from _lib.xxx import yyy`（`from skills._lib.xxx import yyy` 仍通过向后兼容 shim 工作）
- **`rddf` CLI** 创建到 `~/.local/bin/rddf` → 终端直接 `rddf status`（改进提案状态 + active change 概览，均从磁盘推导）

> 全局安装后**不需要**在每个项目执行 `skill_use("INSTALL")`。技能即时生效。

### 项目安装（单项目隔离）

#### 通过 npx skills

```bash
npx skills add chisuhua/rdd-workflow -g -y
```

安装后只显示 `INSTALL` 技能。执行 `INSTALL` 后，子技能才会出现在项目中。

#### 手动安装

```bash
git clone https://github.com/chisuhua/rdd-workflow.git
bash install.sh /path/to/project
```

## 使用流程

1. **安装到项目**：执行 `skill_use("INSTALL")` 将技能复制到项目目录
2. **使用子技能**：
   - `rddf guide` - 推荐器入口(扫描状态,建议调 arch、planner、builder 或 verifier)
   - `skill_use("rdd-arch")` - Arch 端状态机(setup → adr → roadmap → arch-done)
   - `skill_use("rdd-planner")` - Planner 端状态机(proposal authoring → review → approve/reject/defer → design-done, per ADR-0038/0042)
   - `skill_use("rdd-builder")` - Builder 端状态机(6-phase 内部 P0→P3: approval → plan → deps → execute → review → archive, per ADR-0043 stage-merge)
   - `skill_use("rdd-verifier")` - Verifier 端(批量 AC 验证 + 启发式分类 + bounded retry, per ADR-0034 + ADR-0045 自包含 LLM 验证)
   - `skill_use("rdd-env-bootstrap")` - **环境编排器**(per ADR-0053)：4-phase 工作流 (detect → diagnose → suggest → guided-fix), 填补 Layer 0→3 部署后的"一键编排 + 引导式修复"层。对应 CLI: `rddf env-bootstrap [--check-only|--auto-fix|--yes|--target|--report]`
   - `skill_use("rdd-quick")` - **快速执行路径**(per ADR-0047)：绕过 openspec change 与 worktree，就地执行小改动并 Oracle 验证
   - `skill_use("feature")` - feature 管理(summary/graph/status/order)
   - `skill_use("propose")` - 子技能(被 rdd-builder 调用)
   - `skill_use("rdd-workflow-writing-plans")` - 实施计划生成器(被 rdd-builder 调用,v2.0 自包含 TDD 5 步结构)

## 项目级配置 (`.rddf/project.yaml`)

rdd-workflow 支持 `.rddf/project.yaml` 作为**项目级配置源**（per [ADR-0036](docs/adr/ADR-0036-rddf-project-yaml-config.md)），覆盖默认行为同时保持向后兼容（缺失 = 现状）。

**示例（ChipForge 异构项目）**：

```yaml
# .rddf/project.yaml
adr:
  pattern: "^ADR-(\\d{3})-.*\\.md$"   # 3 位 ADR 编号
  glob: "ADR-???.md"

git:
  openspec_tracked: false            # 归档跳过 git merge/commit（不代劳合并；未合入则拒绝归档）

verification:
  provider: hook                      # 外部 hook 替代 LLM 验证
```

**优先级链**：`runtime > project.yaml > loop.yaml > env vars > .rddf.json > defaults`

**支持的字段**：

| 字段 | 作用 |
|------|------|
| `adr.pattern` | ADR 编号正则（默认 4 位） |
| `git.openspec_tracked` | false → 归档不产生 git commit、不代劳 `git merge`（未合入则拒绝归档，ADR-0061）；**不影响**执行模式（worktree vs lightweight 由改动规模/风险决定） |
| `verification.provider` | `hook` 调 `tools/verify_change.sh` 替代 LLM |

详见 [ADR-0036](docs/adr/ADR-0036-rddf-project-yaml-config.md) 与 [proposal #10](https://github.com/chisuhua/rdd-workflow/issues/10)。

## v4.0+ 当前架构

### 四阶段架构 (rdd-arch → rdd-planner → rdd-builder → rdd-verifier) + rdd-quick 旁路

| 阶段 | 技能 | 职责 | 人工介入 |
|------|------|------|---------|
| **Arch** | `rdd-arch` | 架构定义（ADR + 差距分析；roadmap 已移交 rdd-planner per ADR-0048） | 高 |
| **Planner** | `rdd-planner` | 路线图 + 提案治理（proposal authoring、review、approve/reject/defer；per ADR-0038/0042） | 中 |
| **Builder** | `rdd-builder` | 审批 + 执行 + 归档（6-phase 内部状态机 P0→P3 整合 approval+plan+execute+archive per ADR-0043 stage-merge） | 中→低 |
| **Verifier** | `rdd-verifier` | 验证回环（批量 AC 验证 + 启发式分类 + 失败回 builder，per ADR-0034；v2.0 自包含 LLM 验证 per ADR-0045） | 低 |
| **Quick** (旁路) | `rdd-quick` | 小改动的快速执行（绕过 openspec change + worktree，就地 TDD 5 步 + Oracle 验证，per ADR-0047） | 中 |

> **v4.0+ 架构（2026-09-04 起）**: 三阶段（v2.0）和 5-stage（v3.0）历史模型已合并为四阶段（per ADR-0043/0044）。`rdd-arch` 完全脱离 roadmap，`rdd-planner` 独占 roadmap，`rdd-builder` P0 可触发 `rdd-quick` 旁路（per ADR-0048）。AC 验证保留为独立 `rdd-verifier` 阶段（per ADR-0034 + ADR-0045 自包含 LLM 验证）。`rdd-quick` 是 2026-09-07 新增的小改动旁路（per ADR-0047）。
> **v3.0+ 历史**（已废弃于 v4.0+）: 5-stage 架构（`arch → design → plan → ship → verify`）在 v4.0+ 已合并为四阶段；Wave 3 hard removal（ADR-0044）已删除 `guide-design`/`guide-plan`/`guide-ship` 三个 skill。
> **v2.1 历史**（已废弃于 v3.0+）: 提案管理原在 `rdd-arch` Phase 5.5，已迁移到 `rdd-planner` 阶段（per ADR-0025）。
> `guide-spec` 别名已在 v2.0 移除。请直接使用 v4 四阶段流程：`rdd-arch` → `rdd-planner` → `rdd-builder` → `rdd-verifier`（或 `rdd-quick` 旁路）。

### 执行契约 (v2.0.7+)

`tasks.md` 是 OpenSpec 的范围与完成清单;`.rddf/plans/<change>.md` 是 **唯一** 可执行实现契约,由**执行该 change 的 agent** 按 plan 实施并把进度回写到 `tasks.md`(`phase2_execute.sh` 负责工作区准备与进度快照)。

详细契约见 [`docs/superpowers/specs/2026-08-05-guide-ship-execution-contract.md`](docs/superpowers/specs/2026-08-05-guide-ship-execution-contract.md)。要点:

- `rdd-builder` Phase 1 通过 `rddf discover-ship-changes` 统一发现候选,单 change 自动选择;多 change 显示菜单。
- `rdd-builder` 的 P2(`phase2_execute.sh`) 负责选定工作区(worktree 或 lightweight 分支)并写入 `builder_handoff`;**执行主体是 agent 本身**,不再有独立的 plan 执行器子技能。
- `SKIP_PROMETHEUS_PLANNING=yes` 必须配 `QUICK_FINISH_DETECTED=yes` 才能跳过 plan 生成(否则 fail closed)。
- `archive_gate_check` 在 worktree 和 lightweight 两种模式都生效;lightweight 模式 0 新提交是硬阻断;`archive_change` 路径调用 `check_worktree_commits` 作为 worktree merge 前置 gate。

> ⚠️ 本小节其余条目待重写（backlog：`setup_execution_workspace` 已无实现、`SKIP_PROMETHEUS_PLANNING` / `QUICK_FINISH_DETECTED` 属 v2 时代开关、上方链接 `docs/superpowers/specs/2026-08-05-guide-ship-execution-contract.md` 的目标不存在）。本 change（retire-execute-skill）只对齐 execute 相关分句，整节重写另立 change。

### 推荐器升级

`guide` 推荐器现在支持四阶段 + 旁路扫描：

```
💡 Recommended: skill_use("rdd-builder")
   Reason: 架构定义已完成 → 进入变更生成
```

### Feature 管理

- `skill_use("feature")` - 查看和管理 feature groups（summary、dependency graph、per-feature status、execution order）

### 测试基础设施

- **Python 单元测试**（`tests/unit/`）：覆盖状态向量、事件日志、门控机制、Loop 引擎等
- **Python 集成测试**（`tests/integration/`）：覆盖 Loop 流程、门控切换、阶段切换
- **测试框架**：pytest (Python) + bats (shell)
- **A 层 e2e smoke** (CI 必跑)：验证 phase 脚本非交互入口（`./test.sh --e2e-smoke`）
- **C 层 e2e agent** (nightly 必跑)：验证 prose UX 真跑通各 skill (`./test.sh --e2e-agent`)
- **外部 E2E 测试床**：[chisuhua/rdd-workflow-e2e](https://github.com/chisuhua/rdd-workflow-e2e) — 以第三方项目视角安装 `rdd-workflow`，验证 `arch → planner → builder → archive` 全工作流与 `rddf` 子命令面。Nightly cron 在最新 `master` 上自动跑（无需 GitHub App）。本地入口：`./test.sh --external-e2e`（auto-clone 到 `$RDD_E2E_DIR` 默认 `<user_data_dir>/rdd-workflow-e2e`，已存在则复用）。

#### 分层 e2e 策略

| 层 | 入口 | 触发 | 必须绿 | 覆盖 |
|----|------|------|--------|------|
| A (脚本调用) | `./test.sh --e2e-smoke` | PR/push | ✅ | phase 脚本 + scaffold + isolation 契约 |
| C (agent 模拟) | `./test.sh --e2e-agent` | nightly | ⚠️ skip-on-missing-credentials | prose UX 多 skill 多场景 |
| 外部 testbed | `./test.sh --external-e2e` | 手动 / nightly 第三方 cron | ✅ | 多 stage 全流程 + rddf CLI 面 |
| 外部 testbed | `rdd-workflow-e2e` nightly | 第三方 cron | ✅ | 多 stage 全流程 + rddf CLI 面 |

**A 层** (CI 必跑，`tests/e2e/script/`)：跳过 prose 解释层，直接调 `phase*.sh` 验证机械正确性、退出码、文件落盘。

**C 层** (nightly + 手动，`tests/e2e/agent/`)：真读 SKILL.md 走状态机，验证 prose UX 不漂移。三种模式：
- `validate` (CI 默认)：仅校验 scenarios/*.json schema + golden 字段
- `mock`：使用 scenario.mock_output 预录数据（CI 安全）
- `real` (需 `RDDF_AGENT_E2E=1` + `opencode`/`claude`/`codex` CLI)：真调 agent

**外部 testbed** (`chisuhua/rdd-workflow-e2e`)：第三方项目视角，多 stage 全流程集成。本仓 C 层独占 prose UX 覆盖，外部 testbed 独占全 stage 集成。详见 [docs/superpowers/specs/2026-09-08-e2e-test-plan-design.md](docs/superpowers/specs/2026-09-08-e2e-test-plan-design.md) 与协同契约（`docs/superpowers/specs/2026-09-08-rdd-workflow-e2e-coop-contract.md`）。

完整 e2e 计划：主策略 spec + 各 skill 的 scenario spec + Phase plan docs，均落 `docs/superpowers/`。

### 跨项目协同 (ADR-0030)

rdd-workflow 支持 Hub-and-Spoke 联邦架构。以下命令启用双向协同通道:

#### 上行:`rddf report-issue --category=rfc`

在 Hub 创建 `[RFC]` Issue,关联 RDD Cross-Repo Sync Project V2,记录到 `.rddf/state/.cross-repo-pending.json`。

```bash
RDDF_REPORT_GH_REPO=org/rdd-hub rddf report-issue \
  --category=rfc \
  --title "[RFC] 重构用户鉴权流程 (Auth V2)" \
  --stakeholders "org/repo-backend,org/repo-data" \
  --gate "Design-Gate" \
  --contract-impact "Breaking-Change"
```

#### 下行:`rddf sync-hub --contract <path>`

从 Hub `rdd-hub/contracts/` 拉取契约到本地 `openspec/specs/<name>/spec.md`。

```bash
RDDF_HUB_REPO=org/rdd-hub rddf sync-hub --contract auth-v2.yaml
```

#### 监听:`rddf watch-hub --once`

一次性轮询 Hub Issue 状态;由 cron/CI 以 ≤5 分钟间隔调度(不在 CLI 内维护长驻 daemon)。

```bash
RDDF_HUB_REPO=org/rdd-hub rddf watch-hub --once --owner=org/rdd-hub
```

#### 挂起状态文件

`.rddf/state/.cross-repo-pending.json` 记录所有本地等待 Hub 端审批的 RFC Issue。结构遵循 `_lib/schemas/cross_repo_pending_schema.json` v1(SSOT)。

#### 紧急跳过

`SKIP_HUB_CHECK=true` 环境变量可在 Hub 网络故障时跳过 design-done 门控的 Hub 检查(不推荐,仅 hotfix)。

**语义**: 默认 **OFF**(未设置即严格检查,design-done gate 会调用 `check_hub_pending` / `check_cross_repo_approvals`);仅在紧急 hotfix 时显式设为 `true`(**ON**)临时绕过。绕过会留 audit trail,事后用 `rdd-doctor --check orphan-gates` 巡检确认 gate 未被静默拆除。

##### 紧急跳过与 AC 验证门控 (`STRICT_AC_GATE` / `SKIP_RDD_VERIFIER`)

`STRICT_AC_GATE=yes` 在 archive 前把 AC 验证从 "仅 WARNING" 升级为硬阻断（per [ADR-0035](docs/adr/ADR-0035-verifier-archive-gate-boundary.md) §1）。默认 OFF；CI 流水线建议开启。

`SKIP_RDD_VERIFIER=yes` + `RDDF_VERIFIER_BYPASS_REASON=<reason>` 跳过 rdd-verifier 验证（必须给理由，否则 fail closed）。审计写入 `.rddf/state/.bypass-audit.jsonl`（per `bypass-audit-mechanism`）；`bash skills/rdd-doctor/scripts/doctor.sh --category bypass-audit` 月度统计。

### 跨项目审批(ADR-0031)

`category: cross-repo-federation` 的提案**不可** `--auto-accept`,必须:

```bash
bash skills/rdd-builder/scripts/approve_proposal.sh <proposal> \
  --manual --hub-issue "org/rdd-hub#N"
```

会 prompt 输入 GitHub 用户名,实时 fetch Hub Issue 状态确认 `approved` 才写入 audit log。`SKIP_HUB_CHECK=true` 仅紧急 hotfix 使用(留 audit trail)。

#### Spoke AI 接入指南

rdd-workflow 支持将 Hub-and-Spoke 协议注入到各种 AI 编程助手的配置文件中,使其能够参与联邦协作:

```bash
# 部署到所有支持的 AI 工具
bash skills/spoke-system-prompt-injection/scripts/deploy.sh --tools all

# 部署到特定工具
bash skills/spoke-system-prompt-injection/scripts/deploy.sh --tools cursor

# 检查注入状态
bash skills/spoke-system-prompt-injection/scripts/deploy.sh --status

# 卸载（从备份恢复）
bash skills/spoke-system-prompt-injection/scripts/deploy.sh --uninstall --tools all
```

支持的工具和配置文件:

| 工具 | 配置文件 |
|------|----------|
| Cursor | `.cursorrules` |
| Cline | `.clinerules` |
| Continue | `.continue/rules/cross-repo-hub.md` |
| GitHub Copilot | `.github/copilot-instructions.md` |
| Claude Code | `CLAUDE.md` |

也可以通过 `install.sh --spoke-init` 快速安装:

```bash
# 安装所有工具的协议
bash install.sh --spoke-init

# 安装特定工具
bash install.sh --spoke-init --tools cursor,cline
```

详情见 [`docs/spoke-system-prompt.md`](docs/spoke-system-prompt.md)。

#### CI 集成示例

将 `rddf contract-check` 嵌入 CI 流水线,确保 Hub 契约与 Spoke 实现保持一致。提供 GitHub Actions 与 GitLab CI 两套配置,任选其一。

**GitHub Actions** (`.github/workflows/contract-check.yml`):

```yaml
name: contract-check
on:
  push:
    branches: [main]
  pull_request:

jobs:
  contract-lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install -r requirements.txt
      - name: contract-check (push = warning)
        if: github.event_name == 'push'
        run: rddf contract-check --hub contracts/openapi.yaml --local impl/api.py
        env:
          SKIP_CONTRACT_GATE: "yes"
      - name: contract-check (PR = strict)
        if: github.event_name == 'pull_request'
        run: rddf contract-check --hub contracts/openapi.yaml --local impl/api.py
        env:
          STRICT_CONTRACT_GATE: "yes"
```

**GitLab CI** (`.gitlab-ci.yml` 片段):

```yaml
contract-lint:
  stage: test
  image: python:3.11
  before_script:
    - pip install -r requirements.txt
  script:
    - |
      if [ "$CI_PIPELINE_SOURCE" = "merge_request_event" ]; then
        export STRICT_CONTRACT_GATE=yes
      else
        export SKIP_CONTRACT_GATE=yes
      fi
      rddf contract-check --hub contracts/openapi.yaml --local impl/api.py
  rules:
    - if: $CI_PIPELINE_SOURCE == "push"
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
```

> PR / merge_request 阶段设 `STRICT_CONTRACT_GATE=yes` 触发严格阻断(breaking-change 退出码 1 即失败流水线);push 阶段设 `SKIP_CONTRACT_GATE=yes` 仅 warning,不阻断主线提交。如需 push 也阻断,把 `SKIP_CONTRACT_GATE` 替换为 `STRICT_CONTRACT_GATE`。

#### 跨仓库依赖示例

使用 `rddf deps cross-repo` 分析多个 Spoke 的跨仓库依赖,生成 Mermaid 图 + 推荐执行顺序。

```bash
rddf deps cross-repo --spokes org/foo,org/bar,org/baz
```

输出包含以下 section:依赖图(Mermaid)、每个 change 的 `cross_repo_dependencies` 列表、推荐执行顺序(按 wave 分组)、冲突检测。

```mermaid
graph TD
  subgraph org/foo
    foo-change-a["foo-change-a"]
  end
  subgraph org/bar
    bar-change-b["bar-change-b"]
  end
  foo-change-a --> bar-change-b
```

| change | status | parallel_group | blocker |
|--------|--------|---------------|---------|
| bar-change-b | proposed | 0 | — |
| foo-change-a | proposed | 1 | bar-change-b |

启用严格门控(任何 cross-repo blocker 都阻断 plan-done):

```bash
export STRICT_DEPS_GATE=yes
skill_use("rdd-builder")  # 触发 plan_done_gate
# 遇到跨仓库 blocker 时 plan-done 被阻断,stderr 输出 ❌ STRICT_DEPS_GATE
```

紧急跳过(完全 bypass cross-repo gate):

```bash
export SKIP_DEPS_GATE=yes  # plan-done 跳过 gate 5
```

依赖分析使用 24h TTL 缓存(`.rddf/state/.cross-repo-deps-cache.json`),同一 plan-done 流程内多次 gate 调用只计算一次。

> **Roadmap Incremental Update (v2.2+) 已废弃于 v4.0+**：原 `rdd-arch` Phase 6 自动调用 `roadmap_incremental_update.sh` 的机制已删除（per ADR-0048）。Roadmap 增量更新职责移交至 `rdd-planner` 维护 `.rddf/state/.populate-state.json`（per [rdd-arch SKILL.md](skills/rdd-arch/SKILL.md) §"变更说明"）。`populate-roadmap-from-arch` skill 已 v1.2 标记 deprecated（thin wrapper），新项目直接用 `skill_use("rdd-arch")`。

### Roadmap feature fragments (v2.2+)

Create a feature fragment spanning multiple phases via the `rddf roadmap add-feature` primitive:

```bash
rddf roadmap add-feature auth-v2 \
    --phase-refs phase-2,phase-3 \
    --theme "RBAC 权限模型"
```

This creates `.rddf/roadmap/features/feat-auth-v2.md` with valid frontmatter + 3-section body skeleton, and refreshes `.rddf/roadmap.md` AUTO-INDEX atomically. Closes the operation gap from `add-hierarchical-roadmap-structure` (scenario 3). Reachable from `rdd-arch` Phase 4 menu option 5. See `skills/roadmap/SKILL.md` for full CLI reference.

### Objective tracking (v2.2+, per ADR-0054)

Track complex cross-sprint targets via objective files in `.rddf/roadmap/objectives/*.md`. Distinct from feature fragments (which are derived views): objectives are planner-maintained source-of-truth for goals that span multiple sprints + features + openspec changes.

```bash
# Create new objective skeleton
rddf roadmap add-objective bypass-audit-hub-governance \
    --theme "统一 bypass audit + hub federation governance"

# List + show + revise + snapshot + archive
rddf roadmap list-objectives
rddf roadmap show-objective bypass-audit-hub-governance
rddf roadmap revise-objective onboard-new-skill \
    --kind sprint-review --content "..." --decision "..." --reason "..."
rddf roadmap snapshot-objective bypass-audit-hub-governance
rddf roadmap archive-objective bypass-audit-hub-governance
```

objective 子命令（`*-objective`）+ doctor categories（`objective-lifecycle` + `objective-structure`）. Only `rdd-planner` writes objective files (per ADR-0028 role boundary). Decision rule: feature fragment for derived cross-phase aggregation (free, auto, zero maintenance); objective for cross-sprint target narrative + sprint-review ledger (manual, planner revision). See `docs/adr/ADR-0054-objective-tracking.md` + AGENTS.md "Objective 工件" section.

## 目录结构

```
rdd-workflow/
├── package.json
├── README.md
├── USAGE.md
├── install.sh           # 手动安装脚本
└── skills/
    ├── INSTALL.md                       # 安装程序（第一入口）
    ├── add-skill-onboarding/SKILL.md    # 新增 skill 标准化 onboarding（命名→提案→attach→SKILL.md→注册同步→first-use 验证）
    ├── rdd-arch/SKILL.md              # Arch 阶段状态机(v2.0+; Stage 3 rename per ADR-0042)
    ├── rdd-planner/SKILL.md           # Planner 阶段状态机(v4.0+, 路线图 + 提案治理, per ADR-0038/0042)
    ├── rdd-builder/SKILL.md           # Builder 阶段状态机(v4.0+, 6-phase P0-P3 整合 approval+plan+execute+archive per ADR-0043)
    ├── rdd-verifier/SKILL.md          # Verifier 阶段状态机(v3.0+ 第4阶段, 批量 AC 验证 per ADR-0034; v2.0 内联自包含 LLM 验证 per ADR-0045)
    ├── rdd-quick/SKILL.md             # 快速执行旁路(v4.0+ per ADR-0047, 跳过 openspec change + worktree)
    ├── feature/SKILL.md                 # feature 管理 (v2.0+)
    ├── rddf-session/SKILL.md            # 跨 OpenCode session 恢复 (ADR-0017)
    ├── propose/SKILL.md                 # 子技能(被 rdd-builder 调用)
    ├── roadmap/SKILL.md                 # 子技能(被 rdd-arch 调用)
    ├── deps/SKILL.md                    # 子技能(被 rdd-builder 调用)
    ├── add-improve/SKILL.md             # 提案创建入口(被 rdd-builder 调用)
    ├── rdd-workflow-writing-plans/SKILL.md  # 实施计划生成器(v2.0 自包含)
    ├── rdd-workflow-brainstorm/SKILL.md # 提案头脑风暴 helper
    ├── rdd-env-check/SKILL.md           # 独立环境健康检查(各 phase 首屏)
    ├── rdd-env-bootstrap/SKILL.md       # 环境编排器 (4 phases: detect→diagnose→suggest→guided-fix, per ADR-0053)
    ├── rdd-doctor/SKILL.md              # 手动只读诊断(结构化文件)
    ├── rdd-hub-bootstrap/SKILL.md       # Hub 仓库引导式初始化
    ├── openspec-gate/SKILL.md           # staged 文件→active change 关联守卫
    ├── contract-check/SKILL.md          # Spoke vs Hub OpenAPI 一致性校验
    ├── cross-repo-protocol/SKILL.md     # MCP client for Hub-Spoke 联邦
    ├── spoke-system-prompt-injection/SKILL.md  # Hub-Spoke 协议注入 AI 助手
    ├── report-issue/SKILL.md            # Hub-Spoke 上行 [RFC] issue 命令
    ├── sync-hub/SKILL.md                # Hub-Spoke 下行 contract 拉取
    ├── watch-hub/SKILL.md               # Hub-Spoke 一次性轮询
    ├── rdd-boot-brief/SKILL.md          # 通用 session-bootstrap（跨项目 profile 适配）
    ├── session-lesson-mining/SKILL.md    # 从真实会话历史挖掘可机判教训
    ├── loop_engine.py                   # v2.0 Loop 引擎入口(向后兼容 shim)
    ├── <skill>/scripts/                 # per-skill 辅助脚本
    └── _lib/                            # 共享辅助函数库（sh + py + 子模块；构成以 disk 为准）
```

## 工作原理

### 全局安装模式（`--global`）

1. 每个子技能 symlink 到 `~/.agents/skills/<name>/` 
2. OpenCode 自动发现所有子技能（无需 `INSTALL` 步骤）
3. 技能代码即时同步源码变更
4. `_lib/` Python 模块通过 `.pth` 文件全局可导入
5. `rddf` CLI 通过 `~/.local/bin/rddf` 在任何目录可用

### 项目安装模式（`skill_use("INSTALL")`）

1. 全局安装后，只显示 `INSTALL` 技能
2. 执行 `INSTALL` 将子技能复制到项目的 `.opencode/skills/rdd-workflow/`
3. 子技能通过 `PROJECT_ROOT=$(git rev-parse --show-toplevel)` 自动检测项目根目录

### 第三方项目使用（全局安装模式）

全局安装后，在任何第三方项目（非 rdd-workflow 仓库）下可直接使用：

```bash
# 查看改进提案状态 + active change 概览（磁盘推导，不依赖 iteration.json）
rddf status

# Replay trace：从项目子目录恢复并查看
cd /path/to/third-party-project/subdir
rddf orchestrate show

# 本地 issue 缓冲：查看自动生成的 flow-bug issue
ls .rddf/issues/

# Issue 上报命令（手动，opt-in）
RDDF_REPORT_ENABLED=yes RDDF_REPORT_AUTO_SUBMIT=yes rddf report-issue --no-submit

# 指定上游仓库（默认：chisuhua/rdd-workflow）
RDDF_REPORT_GH_REPO=my-org/my-fork rddf report-issue --no-submit
```

**路径约定（全局安装模式）：**

| 路径 | 含义 |
|------|------|
| `.rddf/state/trace/` | 跟踪记录目录（位于第三方项目根） |
| `.rddf/issues/` | 本地 issue 缓冲（flow-bug/gate-failure/phase-crash） |
| `~/.agents/skills/` | 全局安装的工具根（与项目根分离） |

**L2 上报 opt-in（默认关闭）：**

```bash
# 启用 L2 GitHub issue 提交（三重 opt-in）
export RDDF_REPORT_ENABLED=yes
export RDDF_REPORT_AUTO_SUBMIT=yes
export RDDF_REPORT_SUBMIT_CATEGORIES=flow-bug,gate-failure,phase-crash
```

CI 环境自动禁用 L2 提交（检测到 `CI/GITHUB_ACTIONS/JENKINS_URL` 等标记）。

**上游目标仓库：**

- 默认：`chisuhua/rdd-workflow`
- 覆盖：`RDDF_REPORT_GH_REPO=owner/repo`
- 也可通过 `.rddf.json` 配置：`{"reporting": {"gh_repo": "owner/repo"}}`

## 其他 AI 助手安装

其他 AI 编程助手可以使用：

```bash
# 全局安装（所有项目可用，推荐）
bash ~/.agents/skills/rdd-workflow/install.sh --global

# 项目安装
bash ~/.agents/skills/rdd-workflow/install.sh /path/to/project

# 或直接复制
cp -r ~/.agents/skills/rdd-workflow/skills /path/to/project/.opencode/skills/rdd-workflow/
```

## 前置条件

### 必需

- `openspec` CLI v1.3.1+
- `git` 2.25+
- `cmake` 3.16+
- **bats-core 1.10+** (测试基础设施,可选用 `bats tests/`)

### 实施计划生成器(v2.0 自包含)

v2.0 重构后,实施计划生成器**完全自包含**于 rdd-workflow,**无任何外部 skill 依赖**:

- ✅ `rdd-workflow-writing-plans` — 内置 TDD 5 步结构 plan 生成器(fork 自 superpowers/writing-plans,适配 OpenSpec change 上下文)

**调用流程**(`rdd-builder` Phase 1):

```bash
cd "$WT_PATH"
skill_use("rdd-workflow-writing-plans")  # 直接调用内置 skill
# 生成 .rddf/plans/<CHANGE_NAME>.md
# 含 TDD 5 步结构: Write failing test → Verify fail → Implement → Verify pass → Commit
```

**架构简化**:
- **删除**: `prometheus-planning.md` (481 行间接层 + 检测链 + 路径桥接 + 混合 TDD)
    *(README 仅作为变更说明保留提及,代码本身已删除)*
- **替换**: `rdd-workflow-writing-plans.md` (~250 行,自包含)
- **零外部依赖**: 不需要 oh-my-opencode、不需要 superpowers 套件
    *(同上,变更说明保留提及)*
- **零路径桥接**: 单一路径 `.rddf/plans/<name>.md`(执行契约)
- **零运行时检测**: 任何 AI 编程助手(opencode / Claude Code / Cursor / Aider 等)都能用

**跳过后备** (不推荐,仅紧急时使用):
```bash
export SKIP_PROMETHEUS_PLANNING=yes  # 跳过计划生成,rdd-builder P1 阶段将无详细计划
```

**架构变更说明** (v1.0 → v2.0):
- **v1.1 (已废弃)**: 解决了 P0-6 缺陷:`prometheus-start-work` 不再是隐式黑盒依赖
- **v1.2 (已废弃)**: skills 隔离 + 路径独占 + 混合 TDD
- **v1.3 (已废弃)**: standalone 模式 + 跨 AI 工具路径探测
- **v2.0 (当前)**: 完全自包含 — 删除所有间接层,直接调用内置 skill

## Skill 版本语义

所有 skill 文件的前置元数据使用：
- `version: X.Y` (X = 主版本, Y = 次版本, semver 风格)
- `evolved-from: "..."` (历史来源,用于重构追溯)

历史版本(2026-06-04 之前)使用 `generatedBy: X.Y`,现已重命名为 `evolved-from`。
