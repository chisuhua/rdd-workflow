---
name: add-skill-onboarding
description: |
  新增 skill 的标准化 onboarding 入口 —— 6 阶段 ritual + 注册清单同步器。

  Invoke when BOTH:
    1. 需要新增一个 `skills/<name>/SKILL.md`（含 v0.x 实验 skill）
    2. 需要同步注册清单（`package.json::skills[]` + `skills/INSTALL.md`）并验证 first-use

  不适用：纯 bugfix / refactor（走 `rdd-quick` 旁路即可）、纯文档改动。

  Boundary ownership: see role.boundaries.owns / not_owns.
license: MIT
compatibility: requires rdd-workflow 项目结构（`skills/` + `package.json` + `.rddf/`）
metadata:
  author: rdd-workflow
  version: "1.0"
  evolved-from: "extension-points Adding a New Skill + change-quality-guide 注册 checklist + add-improve"
  user-invocable: true
role:
  title: "Add-skill onboarding (新增 skill 编排者)"
  perspective: "Think in terms of extension-point registration completeness: what must change on disk, in the manifest, in the install table, and how to prove the new skill is actually reachable."
  boundaries:
    owns:
      - "skills/add-skill-onboarding/**"
    not_owns:
      - "openspec/changes/<name>/proposal.md"
      - "docs/adr/ADR-*.md"
      - "install.sh"
    human_involvement: "medium"
---

# Add Skill Onboarding

> 📖 **术语澄清**: 本 skill 编排的是 **skill 新增流程**。improvement 由 `add-improve` 产出、
> openspec proposal 由 `rdd-builder` P0 产出（per ADR-0025）—— 本 skill 不越界创建它们。

## 为什么是 6 个阶段，而不是一份 checklist

新增一个 skill 需要同时改动 **7 处主清单 + 5 处派生计数**，其中 2 处**无自动守卫**（静默漂移）。
散文 checklist 不产生机械动作 ⇒ 本 skill 把「能机械化的部分」交给脚本，把「需要人判断的部分」
收敛成一份**动作清单**（验证器输出，带 severity 分级）。

写集边界（用户 2026-12-07 裁决「B2」）：脚本**只写** `package.json` + `skills/INSTALL.md`；
其余散文计数**只报告不改**。

## Phase 0 — 命名与唯一性（read-only）

1. 名称 kebab-case、描述性强（`rdd-arch` / `add-improve` / `add-skill-onboarding`）。
2. 双重去重：`ls skills/` 与 `package.json::skills[]`（两者都无同名才继续）。
3. **同名目录已存在 ⇒ 报红并中止** —— 本 skill 不覆盖任何既有 skill。

## Phase 1 — 提案（HARD-GATE，不可跳过）

```
skill_use("add-improve")
```

产出 `.rddf/improvements/<name>.md`（7 段），并由
`skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh` 校验通过。
**不得**在本阶段创建 `openspec/changes/**`。

## Phase 2 — attach 到 roadmap 主题

```
rddf planner attach <name> --project-id "<主题>" --phase <phase>
```

`--project-id` 的可接受值 = `.rddf/roadmap.md` 的 Phase Skeleton Theme 列 ∪
`.rddf/roadmap/{phases,features}/*.md` 的 `主题:` 行（`_lib/planner_attach.py`）；
`--theme` 是可选存储字段，与 `--project-id` 不是同一件事。

## Phase 3 — 写 SKILL.md 本体

frontmatter 必填：`name`（须等于目录名）/ `description` / `license` / `compatibility` /
`metadata.{author,version,user-invocable}` / `role:`（`title` + `perspective` +
`boundaries.{owns,not_owns,human_involvement}`；路径条目**不得含括号**）。

- `metadata.user-invocable: true` —— 面向用户的入口 skill；
- `role:` 段必填（ADR-0028 role-model），且须过 `_lib/schemas/skill_role_schema.json`；
- `rdd-*` 前缀才需 Stage 1 Hook 声明（其余前缀不适用）；
- 正文**不得**出现指向上级 `docs/` 目录的相对引用（Layer 1 自包含，`rddf doctor --category docs-consistency` 的 `skill-ext-docs-ref` 会拦截）——
  需要引用仓内文档时写仓根相对路径文本，或把材料放进 `scripts/` / `references/`。

## Phase 4 — 同步注册清单（写）

```
python3 skills/add-skill-onboarding/scripts/sync_skill_manifest.py --description "<中文一句话用途>"
```

写集只有两处：`package.json::skills[]`（字典序）与 `skills/INSTALL.md`（表行 + 4 个计数锚点）。

| 模式 | 行为 | 退出码 |
|------|------|--------|
| 默认 | 原子写 + 写后回读校验；**陈旧项只报不删** | 0 成功；2 配置异常 |
| `--check` | 只比对（集合 + 计数）；不写盘 | 有差异 ⇒ 1 |
| `--dry-run` | 打印 unified diff；不写盘 | 恒 0 |
| `--count` | 打印 canonical skill 数 | 0 |

计数锚点命中数与白名单不符（句式变更）⇒ **报错拒绝静默跳过**，需先更新白名单。

## Phase 5 — 验证 + 动作清单

```
bash skills/add-skill-onboarding/scripts/verify_onboarding.sh <name>
```

输出：frontmatter 合规 / 注册完整性 / first-use 冒烟 / **动作清单**。

- **first-use 冒烟**走三级 fallback（本地 `.opencode/skills` → 全局 `~/.agents/skills` →
  源码 `RDD_WORKFLOW_SRC`），且要求命中目录**确有 `SKILL.md`**（目录存在 ≠ skill 可用）；
  **仅命中第 3 级 ⇒ WARN**（意味「尚未重装全局」）。
- **动作清单**覆盖 `USAGE.md` / `README.md` / `AGENTS.md` / `overview.md` /
  `skills-and-handoff.md` 的散文计数，逐条给出 `file:line` + 期望值 + 「守卫会红 / 无守卫静默」分级。

按动作清单补齐后重跑全局安装：

```
bash install.sh --global
```

⇒ `~/.agents/skills/<name>/SKILL.md` 必须可读，且 symlink 数 == canonical 计数
（`install.sh` 用磁盘 glob 自动发现，**不需要**在 install.sh 里登记）。

## Phase 6 — 收口

`./test.sh --gates` + `./test.sh --full --regression` 必须绿。**不自动 commit**（planner 单门控）。

## 与既有件的分工（不要重复造）

| 关注点 | 归谁 |
|---|---|
| improvement 7 段 + HARD-GATE | `add-improve` + `rdd-workflow-brainstorm` |
| openspec proposal / change | `rdd-builder` P0（per ADR-0025） |
| 注册清单机械同步 | 本 skill 的 `sync_skill_manifest.py` |
| 散文计数（USAGE / README / AGENTS / overview / skills-and-handoff） | **人工**（本 skill 只输出动作清单） |
| 环境层 bootstrap（openspec CLI / git / AI 配置） | `rdd-env-bootstrap`（ADR-0053） |
| ADR 撰写 | `rdd-arch` |

## 脚本速查

| 脚本 | 用途 |
|---|---|
| `scripts/sync_skill_manifest.py` | 注册清单同步器（默认写 / `--check` / `--dry-run` / `--count`；`--description` 供追加表行） |
| `scripts/verify_onboarding.sh` | first-use 验证器（`--project-root` / `--no-tests`；退出码 0 绿 / 1 红 / 2 用法错） |
