---
优先级: P2
来源: 2026-11-29 change `fix-worktree-root-resolver-contract` 的全量回归门实测（`--full --regression` 报 9 条「新增失败」，其中 8 条为既有红、1 条即本项）
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已落地（2026-11-30 · 用户直接指令执行 · 未走 openspec change：把 `skills/rdd-planner/SKILL.md` 指向仓库 `docs/` 的相对链接改成「随 skill 安装的 `_lib/deferral_registration.py` + 信息性提及」；skill-layer1 判据 3/3 绿）
主题: rdd-planner 的 SKILL.md 引用仓库外部 docs/ ⇒ 违反 skill 层自包含，skill 单独安装到用户项目后链接失效
---

**优先级**: P2 | **来源**: 全量回归门实测 | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: rdd-planner 的 SKILL.md 引用仓库外部 docs/ ⇒ 违反 skill 层自包含，skill 单独安装到用户项目后链接失效

## 架构依据

skill 层被**单独安装**到用户项目（`install.sh` 把 `skills/<name>/` 拷进 `.opencode/skills/rdd-workflow/`），
因此 SKILL.md 不得引用**仓库内**的 `docs/`（用户项目里没有这些文件）。

既有判据：`tests/integration/test_skill_layer1_self_contained.bats::skill-layer1: no SKILL.md references ../docs/ or ../../docs/`
（扫 `skills/**/SKILL.md`，命中即红）。

**实测（2026-11-29，全量回归门；主仓 HEAD 同样失败 ⇒ 与本次 change 无关）**：

```
not ok 1 skill-layer1: no SKILL.md references ../docs/ or ../../docs/
# VIOLATION: /workspace/main/rdd-workflow/skills/rdd-planner/SKILL.md references external docs/
```

命中位置：`skills/rdd-planner/SKILL.md:60` ——
``[`docs/architecture/deferral-registration.md`](../../docs/architecture/deferral-registration.md)``

## 范围

**In Scope**：

- 把该引用改成 skill **自带**的说明（把 deferral-registration 的要点写进 SKILL.md，或去掉链接改为
  「见仓库 docs/architecture/deferral-registration.md（仅源码仓库可见）」）；
- 该 bats 文件全绿。

**Out of Scope**：

- 不改其它 skill 的 SKILL.md（当前只有 rdd-planner 命中）；
- 不放宽判据（判据本身是对的）。

## 验收标准

- [ ] **AC1（红→绿）** `bats tests/integration/test_skill_layer1_self_contained.bats` ⇒ 3/3 通过（现状 1 红）；
- [ ] **AC2（无残留）** `grep -rn '\.\./docs/\|\.\./\.\./docs/' skills/*/SKILL.md` 无命中；
- [ ] **AC3（门）** `./test.sh --full --regression` 不再报本项为新增失败（其余既有红见
      `fix-verifier-discovery-stale-assertions`）。

## Capabilities

- MUST: skill 层自包含 —— SKILL.md 不得引用仓库内 `docs/`（用户项目里不存在）。
- MUST NOT: 为让门绿而放宽判据或排除 rdd-planner。

## Impact

| 面 | 影响 |
|---|---|
| `skills/rdd-planner/SKILL.md:60` | 唯一命中点 |
| `tests/integration/test_skill_layer1_self_contained.bats` | 判据（不改） |

## 实施记录（2026-11-30 · 用户直接指令执行 · 未走 openspec change）

| AC | 判定 | 证据 |
|---|---|---|
| AC1（红→绿） | **pass** | `bats tests/integration/test_skill_layer1_self_contained.bats` ⇒ **3/3**（原 1 红） |
| AC2（无残留） | **pass** | `grep -rn '\.\./docs/\|\.\./\.\./docs/' skills/*/SKILL.md` ⇒ **无命中** |
| AC3（门） | **pass** | `./test.sh --full --regression` ⇒ 新增失败 **0**（本项不再出现在列表里） |

**改法**（In Scope 的第二个选项）：把 `skills/rdd-planner/SKILL.md` 的相对链接
`[`docs/architecture/deferral-registration.md`](../../docs/architecture/deferral-registration.md)`
改成「单一真源是 `_lib/deferral_registration.py`（**随 skill 一同安装**）+ 源码仓库另有一份展开说明
`docs/architecture/deferral-registration.md`，但该文件不在 skill 包内 ⇒ 只作信息性提及，不作为依赖」。

**为什么不复制清单进 SKILL.md**：同段落已写明「本文不复制清单（复制即漂移）」，
而真源 `_lib/deferral_registration.py` 随 skill 分发（`install.sh` 复制 `_lib/`）⇒
引用真源即自包含，无需内联。
