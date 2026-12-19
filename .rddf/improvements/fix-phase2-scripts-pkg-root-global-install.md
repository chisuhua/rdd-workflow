---
优先级: P1
来源: 2026-12-17 OpenCode 会话调用史复盘（knowledge-tranformer ses_d7dd3030）—— phase2_5_review/phase2_execute 在全局安装 symlink 布局下回落 pwd
阶段: phase-2
分类: bugfix
类型: fix
主题: 阶段步骤化执行
状态: "✅ **已完成并归档**（2026-12-17 归档） · 原记录：已批准（2026-12-17 · planner 审查通过 + 修订（metis 1 轮 10 条全采纳：9 个点位清单 / readlink -f 定案 / 三要素判别场景 / 失败语义写死 / 只认包根 tier）· metis 真审查 1 轮）"
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**优先级**: P1 | **来源**: 2026-12-17 OpenCode 会话调用史复盘（KT ses_d7dd3030） | **阶段**: phase-2 | **分类**: bugfix | **类型**: fix

**主题**: 阶段步骤化执行

## metis 结论（planner 阶段固定审查者 · 1 轮）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **范围文件清单必须枚举** | In Scope “必要时同类” 与 Out of Scope “不重构所有脚本” 自相矛盾；实测同族点位至少 9 处（见下） | **采纳**：In Scope 给出 9 个点位的精确清单（file:line）；Out of Scope 明写“其余 skill 的同类推导不在本次” |
| M-2 **解析策略未定且三种并存** | `_resolve_pkg_root`（首层 `../../..` 同样错）、`resolve_rdd_lib_dir`（返回 `_lib` 且无 `readlink -f`）、`doctor.sh:18` 的 `readlink -f`（唯一两种布局都成立） | **采纳**：定案唯一策略 = `readlink -f "${BASH_SOURCE[0]}"` → 上溯 `../../..` 得包根（`doctor.sh:18` 先例）；禁止新增 tier 列表；`$HOME/.agents/skills` 只能当 `_lib` 根、**不得**当 PKG_ROOT（缺 `skills/` ⇒ `from skills._lib` 会失败） |
| M-3 **state root ≠ pkg root 混为一谈** | `_rddf_state_root` 由 pkg 推导只为 `source _lib/worktree.sh`，真 state root 来自 `main_repo_root`；“或在无法定位时给出明确错误”的“或”不可验收 | **采纳**：失败语义写死为一条（见 M-5）；两个根在 AC 中分开断言（pkg root = 物理包根；state root = `main_repo_root`） |
| M-4 **双 AC 段自身违规** | 草稿同时有 `## Acceptance` 与 `## 验收标准`，按候选项序只取后者 ⇒ 核心 AC 被静默丢弃 | **采纳**：合并为单一 `## Acceptance` 段（本文件已修） |
| M-5 **失败语义需二选一写死** | 未定 rc / 文案 / token；现行各脚本退出码 2/3/5/7 有测试依赖 | **采纳**：定案 —— 解析失败保持**既有 fallback 行为不变** + stderr 一行固定 token `RDD_PKG_ROOT_UNRESOLVED`；**不新增/不改任何退出码**（2/3/5/7 含义不动） |
| M-6 **AC 场景缺三要素** | 现有 `test_phase25_shows_implementation_state.bats:39`、`test_phase_auto_approve.bats:44` 都显式设 `PROJECT_ROOT` ⇒ 短路，无判别力 | **采纳**：AC 写死三要素 ——（a）未设 `PROJECT_ROOT`（或未指向目标项目）（b）经 symlink 路径调用（`~/.agents/skills/...`）（c）目标项目无 `_lib/`；并写明修复前该用例必须 RED |
| M-7 `phase2_5_review.sh:46` PKG_ROOT 未点到 | 无兜底 → `sys.path.insert` 后 ImportError | **采纳**：单列 AC-2（python `from _lib.builder_handoff import ...` 成功，无 ImportError） |
| M-8 项目本地旧副本与全局 symlink 并存 | 注释称“脚本所属包优先”，但 tier 列表可能被旧副本抢先 | **采纳**：AC-4 断言脚本所属包优先（`readlink -f` 天然满足；tier 列表会被抢先） |
| M-9 `set -euo pipefail` 下 `pkg="$(cd ... && pwd)"` 失败值可能为空 | 修复时不要改成 `|| exit` | **采纳**：influence In Scope —— 保留 `[ -n "$pkg" ]` 健全判断，不把空值改成中止 |
| M-10 AI slop：逐脚本复制 tier 列表（已有 4 份） | 本次再加只会恶化 | **采纳**：Out of Scope 明写“不做全量 helper 收敛”；本次用一行 `readlink -f` 物理解析替代 tier 列表，反而**减少** tier 依赖 |

## 架构依据

`skills/rdd-builder/scripts/phase2_5_review.sh:14` 与 `phase2_execute.sh:20` 的 `_rddf_state_root()` 用
`pkg="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/../../.." ... && pwd)"` 推导包根，找不到
`$pkg/_lib/worktree.sh` 时**回落到 `pwd`**；`phase2_5_review.sh:46` 的 `PKG_ROOT` 直接取
`../../..`（无任何兜底）。

全局安装布局（`install.sh::install_global_symlinks`）：
`~/.agents/skills/<skill>` → `<pkg>/skills/<skill>`，`~/.agents/skills/_lib` → `<pkg>/_lib`。
bash `cd` 走**逻辑路径** ⇒ `~/.agents/skills/rdd-builder/scripts/../../..` 解析为 `~/.agents`
（该目录**不含** `_lib/worktree.sh`，`_lib` 在 `~/.agents/skills/_lib`）⇒ `_rddf_state_root` 回落到
`pwd`、`phase2_5_review.sh:46` 的 `PKG_ROOT=~/.agents` ⇒ `python3 sys.path.insert(0, PKG_ROOT)` 后
`from _lib.builder_handoff import ...` 失败。

**正确先例**：`skills/rdd-doctor/scripts/doctor.sh:18` 用 `readlink -f "${BASH_SOURCE[0]}"` 物理解析
symlink 后再上溯 `../../..` —— 在 dev checkout / 全局 symlink / 项目本地 `.opencode` 三种布局下都得到
真正的包根（`<pkg>` 含 `skills/` 与 `_lib/`）。

**同族点位（本次范围）**：

| 文件 | 行 | 现状 |
|---|---|---|
| `skills/rdd-builder/scripts/phase0_approval.sh` | `:18`（`:27` `REPO_ROOT`） | `_rddf_pkg` / `REPO_ROOT` 取 `../../..` 无 `readlink` |
| `skills/rdd-builder/scripts/phase1_plan.sh` | `:11`（`:71` `PKG_ROOT`） | 同上 |
| `skills/rdd-builder/scripts/phase1_5_deps.sh` | `:11`、`:51-70`（`_resolve_pkg_root` 首层） | 首层 `here` 同错 |
| `skills/rdd-builder/scripts/phase2_execute.sh` | `:20`、`:54-74`（`_resolve_pkg_root` 首层） | `_rddf_state_root` 回落 pwd |
| `skills/rdd-builder/scripts/phase2_5_review.sh` | `:14`、`:46` | `PKG_ROOT` 无兜底 |
| `skills/rdd-builder/scripts/phase3_archive.sh` | `:29`、`:61-74`（`_resolve_pkg_root` 首层） | 首层 `here` 同错（后续 tier 掩盖） |
| `skills/rdd-planner/scripts/planner_stage_entry.sh` | `:10` | `_rddf_pkg` 取 `../../..` |
| `skills/rdd-planner/scripts/planner_stage_exit.sh` | `:10`、`:106` | 同上 |

## 范围

### In Scope

- 上表 **9 个点位**统一改为 `readlink -f "${BASH_SOURCE[0]}"` 物理解析后上溯 `../../..` 得到包根；
  `_lib` 根用 `$PKG_ROOT/_lib`。禁止新增/保留第二套 tier 列表。
- `_rddf_state_root()` 在 pkg 解析成功时 `source "$PKG_ROOT/_lib/worktree.sh"` 并返回 `main_repo_root`；
  解析失败时保持既有 fallback（`pwd` / 既有行为）并写 stderr 一行 token `RDD_PKG_ROOT_UNRESOLVED`。
- `phase2_5_review.sh:46` 的 `PKG_ROOT` 改用同一策略（解析失败同样打 token）。
- 新增集成测试覆盖 symlink 布局（见 AC）。
- 不改既有退出码含义（0 / 2 / 3 / 5 / 7）。

### Out of Scope

- 不改 `skill_root.sh::resolve_rdd_lib_dir` 的 tier 顺序（`$HOME/.agents/_lib` 先于 `skills/_lib`）—— `另案（backlog：resolve-rdd-lib-dir-tier-audit）`。
- 不做“所有 skill 的包根解析统一到一个 helper”的清理性重构 —— `另案（backlog：pkg-root-helper-consolidation）`。
- 不改 `rdd-arch` / `rdd-doctor` / `rdd-quick` / `rdd-planner` 非 stage 脚本 / `deps` 等其他 skill 的同类推导。
- 不改变 phase2 / phase2.5 业务语义、handoff 格式、state 文件落点。
- 不把 `set -euo pipefail` 下的空解析值改成 `|| exit`（保留 `[ -n "$pkg" ]` 健全判断）。
- 不改 `_resolve_pkg_root` 的 tier 顺序（本次只把它首层 `here` 换成 `readlink -f` 结果；tier 列表的合并为 `另案（backlog：pkg-root-helper-consolidation）`）。

## Why

builder / planner 阶段脚本在全局安装场景下选错包根，会把状态写到错误位置或 python import 失败，
造成流程中断/状态丢失，破坏“第三方项目可直接使用全局安装”的基本契约。

## What Changes

- 9 个点位（见 In Scope 表）把 `dirname "${BASH_SOURCE[0]:-$0}"/../../..` 改为
  `dirname "$(readlink -f "${BASH_SOURCE[0]}")"/../../..`；失败保留 fallback + stderr token。
- `_rddf_state_root()` / `_resolve_pkg_root` 的首层用同一物理包根；二次 tier 仅作兜底。
- 新增集成回归测试（模拟 `~/.agents/skills` symlink 布局 + 目标项目无 `_lib/`）。

## Acceptance

- [ ] **AC-1（symlink 布局 · 三要素判别）** 构造模拟全局安装布局（`$HOME/.agents/skills/<skill>` → `<pkg>/skills/<skill>`，`$HOME/.agents/skills/_lib` → `<pkg>/_lib`），目标项目**无 `_lib/`**、`PROJECT_ROOT` **未设**、**经 symlink 路径调用** 脚本：`phase2_5_review.sh` 与 `phase2_execute.sh` 解析到的 pkg root = 真实包根物理路径（`readlink -f`），state root = `main_repo_root`（不是 `~/.agents` / `pwd`）。该用例在修复前必须 RED。
- [ ] **AC-2（phase2_5_review PKG_ROOT 无 ImportError）** 上述布局下 `phase2_5_review.sh` 的 python 块 `from _lib.builder_handoff import ...` 成功（无 ImportError），`PKG_ROOT` 指向真实包根。
- [ ] **AC-3（9 点位全覆盖）** 上表 9 个点位全部改用物理包根解析（测试/断言逐点位覆盖，或共享断言覆盖 · 不要求只改一条即通过）。
- [ ] **AC-4（脚本所属包优先 + 三布局不回归）** dev checkout / 项目本地 `.opencode/skills/rdd-workflow` / 全局 symlink 三种布局下均解析到**脚本所属包**（若本地存在旧副本与全局 symlink 并存，取脚本所属包，而非 tier 列表抢先）；现有 worktree / phase2 / phase2.5 测试不回归。
- [ ] **AC-5（失败语义固定）** 包根无法定位（合成：包根无 `_lib/worktree.sh`）时：保持既有 fallback 行为 + stderr 出现 token `RDD_PKG_ROOT_UNRESOLVED`；既有退出码 0/2/3/5/7 含义不变。
- [ ] **AC-6（门）** 新增测试通过（`bats <新增/相关文件>`）；相关既有 bats 通过；`./test.sh --gates` 全绿。

## Capabilities

- `builder-scripts`: builder/planner 阶段脚本在全局安装 symlink 布局下正确解析包根（物理包根）与状态根（canonical main repo）。

## Impact

- 正面：修复全局安装场景下阶段脚本状态落点错误 / python import 失败。
- 风险：`readlink -f` 在极端路径（不存在文件）返回空 —— 由 `[ -n "$pkg" ]` 与已有 fallback 兜住；AC-5 固定了失败语义。
- 兼容：仅增强解析与失败可诊断性；dev checkout / 项目本地安装行为不变。
- 回滚：点位级一行改动，可单点回退。
