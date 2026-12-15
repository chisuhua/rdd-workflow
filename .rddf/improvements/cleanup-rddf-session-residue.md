---

优先级: P3
来源: 2026-12-03 change `align-rddf-session-delegate-identity` 实施期登记的顺手项 + 归档后复核
阶段: phase-1
分类: core-impl
类型: bugfix

主题: 完整多会话支持
依赖: ADR-0064
roadmap_ref:
  project_id: 完整多会话支持
  phase: phase-1
状态: "✅ **已完成并归档**（2026-12-16 归档） · 原记录：已批准（2026-12-14 · planner 批次审查通过 + 修订（AC-2 连带 bats / AC-4 补 v3-v4 口径层）· metis 已审 · 2026-12-16 复核：前置已满足——ADR-0064 增补 B 已裁决（2026-12-15），AC-2/3/4/5 判据按复核结果重述）"

---

**优先级**: P3 | **来源**: 2026-12-03 实施期登记 + 归档后复核 | **阶段**: phase-1 | **分类**: core-impl | **类型**: bugfix

**主题**: 完整多会话支持

**delta**: 无（四项均有唯一出口且不改对外契约；若 ② 的裁决结果为「复活 gc」则需带 `orphan-session-archival` delta，见 AC-2 的条件式判据）

## metis 结论（planner 阶段固定审查者，批量 1 轮 · 覆盖本批 6 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| P3-5 隐藏意图 | 实质是「**schema ↔ dataclass ↔ 文档 ↔ 工具四方对齐**，消灭「不知道该信哪边」的状态」；但 ⑤ 是**功能缺失**不是清理，存在「清理稿变成 feature 稿」的性质跃迁 | **采纳**：⑤ 移出本稿（见范围 Out Scope + 后续挂点），本稿收敛为四项清理 |
| P3-5 slop | ⑤ 的「可发现性」当前**完全不可机判** | **采纳**：作为移出本稿的第二条理由 |
| P3-5 slop | ② 删除「已分发 skill 脚本」前未查 docs/CHANGELOG 外部引用与 `test_global_install_external_project.bats` 的 26-symlink 清单，属草率 | **采纳并补做实测**：本次已核 —— `grep -rn rddf_sessions_gc` 在 `skills/INSTALL.md`、`install.sh`、`tests/integration/test_global_install_external_project.bats`、`package.json`、`docs/**`、`skills/**` 全部**零命中**（脚本不在任何清单/文档里，symlink 计数按 skill 目录而非脚本）⇒ 删除的前置调查完成，写进 AC-2 |
| P3-5 歧义 | ③ 方向未裁决（dataclass 加 `metrics` vs schema 删属性），关键前置「metrics 有没有生产者」未查 | **采纳并补做实测**：全仓无写入方（`grep` 仅命中 `workflow_synthesizer.py:276` 的无关注释）⇒ 默认出口改为「schema 删属性」，加字段仅在出现生产者时启用（AC-3 条件式判据） |
| P3-5 歧义 | ① 死分支出口未定，未查 git 历史意图 | **采纳**：出口定案=**删死分支**（实测其行为恒回落，删除**不改变行为**；「复活 `current`」会改变 trace 文件分片行为，属引入新功能）⇒ AC-1 |
| P3-5 边界 | ③ 的 TypeError 是理论炸点还是现实炸点未区分 | **采纳**：正文写明「当前无生产者 ⇒ 现实炸点为 0，但 schema/代码不一致本身要消除」 |
| P3-5 边界 | ② 删除会破坏 `test_global_install_external_project.bats` 的 symlink 计数（若在清单内） | **采纳**：已实测不在清单内；AC-2 仍要求该 bats 绿作为回归门 |
| P3-5 歧义（**新发现**） | ④ 有更深一层漂移：schema 自述「v3 = per-session metrics fields」（`sessions_schema.json:3`），而 ADR-0064:101 说「v3 加 `stage_guide`」⇒ **两份真源对同一版本号的叙述矛盾**，把 ④ 当「SKILL.md 改个数字」处理会先撞上这个未裁决矛盾 | **采纳**：④ 的前置=先裁决谱系叙述（属 ADR-0064 决策域 ⇒ 需 architect），本稿只在裁决后统一表述（AC-4） |
| P3-5 缺 AC | 逐项缺机判出口 | **采纳**：AC-1~AC-4 逐项给出可 grep / 可跑的出口判据 |

## planner 复核（2026-12-14 · batch review）

| # | 复核发现 | 处置 |
|---|---|---|
| R1 · 事实修正 | ② 的「零调用方」**需要限定**：全仓 `grep -rn rddf_sessions_gc` **并非**零命中 —— `tests/integration/test_rddf_sessions_gc.bats`（4 个 case）以该脚本为唯一被测对象。metis 表里的「零命中」结论**限定在** `skills/INSTALL.md` / `install.sh` / `test_global_install_external_project.bats` / `package.json` / `docs/**` / `skills/**` 这几个路径上（该限定是对的），但「零调用方」这一表述在**生产代码**层面成立、在**测试**层面不成立 | **采纳并改写 AC-2**：删除路径必须**同批删除**该 bats（否则 4 个 case 全红）；「接线」路径必须同时把脚本读键从 `id`/`status`/`owner_opencode_session_id` 改成 schema 的 `session_id`/`state`/`execution_session_id` —— 该 bats 现在用**旧 schema 键**造 fixture（`'id'` / `'status'` / `'owner_opencode_session_id'`），它与脚本**同时错**才使测试今天能绿 |
| R2 · 新增事实（③ 的现实炸点） | ④ 的版本谱系矛盾比原稿记的**多一层**：`sessions_schema.json:3` 的 `version.const` = `v3`、description 自述「v3 = per-session metrics fields」；但同文件 `properties.version.description`（`:19`）自述「**v4** adds stage_builder/verify/quick kinds…」⇒ **同一个 schema 文件内部**就有 v3 / v4 两套叙述（原稿只记了「与 ADR-0064:101 矛盾」这一层） | **采纳**：AC-4 的裁决问题补上这一层 ⇒ architect 需要裁决的不只是「v3 是什么」，还有「const 是否要从 v3 升到 v4」 |
| R3 · 坐标微漂 | ① `orchestrate_cmd.py:123` 读 `data.get("current", {})` ✅；③ `RddfSession` dataclass 确在 `skills/rddf-session/scripts/rddf_session_pkg/_types.py:107`，确无 `metrics` 字段，且 `RddfSession(**s)` 出现在 `_binding.py:31/54/82` ✅；④ `skills/rddf-session/SKILL.md:306` 写「`_lib/schemas/sessions_schema.json` v1」✅ | 坐标核实无误，AC-1/AC-3/AC-4 的机判判据成立 |
| R4 · 坐标微漂 | 「`rddf sessions gc` 实际走 `coord.check_heartbeat_timeouts()`」✅ 成立，坐标为 `_lib/cli/sessions_cmd.py:582`（原稿写 :566） | 坐标修正，不影响结论 |

## 推进实施前复核（2026-12-16）

| # | 复核发现 | 处置 |
|---|---|---|
| V1 · 前置已满足 | ADR-0064 **增补 B**（commit `769225e5`，2026-12-15）已裁决 sessions 版本谱系；其 V-13 明示落地载体 = 本 improvement AC-4 ⇒ 「先裁决」的前置已解除，可实施 | AC-4 改写为直接引用增补 B / V-13 的判据 |
| V2 · ② 读键漂移 | `skills/rddf-session/scripts/rddf_sessions_gc.py` 自 `b7a8c776` 起调用 `normalize_sessions_document` 后读 `execution_session_id`（已归一化，不再读 `owner_opencode_session_id`）；仍读 `status` 与 `id` 两个 schema 已不存在的键（schema 是 `state` / `session_id`） | AC-2 的「现读三个不存在的键」改为「现读 `status` / `id` 两个不存在的键」 |
| V3 · ② 白名单不可达 | 删脚本后 `grep -rn rddf_sessions_gc` 仍会命中 `.rddf/` 历史记录（本 improvement / `improvement-approved.md` / plans / reviews）、根 `CHANGELOG.md`、本 change 的 `openspec/changes/<name>/proposal.md`；原白名单只列 `docs/CHANGELOG.md`（该文件不存在，当前无命中）⇒ 判据照字面不可达 | AC-2 白名单扩为 `.rddf/**` 历史记录 + 根 `CHANGELOG.md` + 本 change 自身工件 |
| V4 · ③ 守卫联动 | 默认出口（删 `metrics`）会破 `tests/unit/test_no_stale_dup_layer.py:148`（要求 `metrics` 存在于 canonical schema）与 `tests/unit/test_session_metrics.py`（4 条断言 `metrics` 存在 + `const == "v3"`）⇒ ADR-0064 增补 B 明示须同批改该守卫 | AC-3 补「同批更新两处测试」 |
| V5 · ④ 判据具体化 | 增补 B 给出逐字判据串 + 6 处被取代叙述载体（schema top-level `version.description` / `metrics.description` 误引 / `SKILL.md:306` / `docs/schemas/README.md:7` 与 `:124` / README「Version」列 sessions 行 / ADR-0055 指针已落）；另 `tests/unit/test_session_metrics.py` 的 const 断言改 `v1` | AC-4 按 V-13 + 载体清单重写 |
| V6 · ⑤ 自指登记 | `add-delegate-session-leak-visibility` 目前只出现在本 improvement 自身（自指），不构成「已登记不悬空」 | AC-5 改为要求独立入库载体（`improvement-suggestions.md` 行或独立 improvement 草稿） |

## 架构依据

本稿四项全部来自 change-1 实施期实测，且**当前均无功能影响**，属「会咬人的坑」而非事故：

| # | 事实 | 证据 |
|---|---|---|
| ① | `_lib/cli/orchestrate_cmd.py:118-124`（`_get_session_id`）读 `sessions.json` 的 `current` 键，而该键**不在** `sessions_schema.json` 的文档级 `properties`（只有 `version`/`updated_at`/`sessions`）⇒ 恒走 env/UUID 回落，分支为死代码 | `grep -n '"current"' _lib/cli/orchestrate_cmd.py` → 123 行；schema 顶层属性实测为 `['version','updated_at','sessions']` |
| ② | `skills/rddf-session/scripts/rddf_sessions_gc.py` **零调用方**：`rddf sessions gc` 实际走 `coord.check_heartbeat_timeouts()`（`_lib/cli/sessions_cmd.py:582`）；且该脚本读 `status`/`id` 键，schema 里是 `state`/`session_id` ⇒ 双重失效 | 全仓 grep 仅命中自身（+ `tests/integration/test_rddf_sessions_gc.bats` 是唯一消费者）；install/INSTALL/全局安装 bats/package.json 零引用 |
| ③ | `sessions_schema.json` 声明 `metrics` 属性（`description` 自述 ADR-0036 schema v3），但 `RddfSession` dataclass **无该字段** ⇒ 任何带 `metrics` 的记录经 `RddfSession(**s)` 直接 `TypeError`（`find_session`/`_binding` 均这样构造） | 全仓无 `metrics` 写入方 ⇒ 现实炸点为 0，但 schema 与代码各说各话 |
| ④ | `skills/rddf-session/SKILL.md` 称 schema 为「v1」，而 `_lib/schemas/sessions_schema.json:3` 的 `const` 实为 `v3`；且 schema 与 ADR-0064:101 对「v3 是什么」的叙述互相矛盾 | 两处原文对照（见上表证据行） |

## 范围

- **In Scope**
  - ①：删除 `_get_session_id` 的 `current` 死分支，保留 env → UUID 回落链；补一条测试锁住「回落行为不变」。
  - ②：删除 `skills/rddf-session/scripts/rddf_sessions_gc.py`（前置调查已完成，见 metis 表）；或按裁决改为「由 `sessions gc` 子命令复用」——**二者择一，不留半死状态**。
  - ③：schema 删除 `metrics` 属性（无生产者 ⇒ 代码追上）；若实施期发现新的生产者需求，改走 dataclass 加字段并补 round-trip 测试（条件式，见 AC-3）。
  - ④：在 architect 裁决谱系叙述后，统一 `SKILL.md` / schema description / ADR-0064 三处表述（一处真源 + 两处指针）。
- **Out Scope**
  - ⑤ delegate 记录 `kill -9` 泄漏的可发现性（gc / list 标识）——**性质是功能新增**，不在清理稿里做；已登记为后续挂点（建议名 `add-delegate-session-leak-visibility`），其原始出处是 ADR-0064「后果/代价」段与 change-1 proposal 的后续挂点表。
  - 不改 `sessions.json` 数据形态、不迁移存量记录。
  - 不改公开 API 签名。

## Why

- 这四项的共同根因是**同一事实存在多份不一致副本且无断言能发现**：死键、死脚本、无人认领的 schema 属性、三个互相矛盾的「v3」。留着不会立刻炸，但每一次都会让下一个人重新调查一遍（本 change 就为此花了实测轮次）。
- ④ 尤其危险：两份真源对版本语义各执一词时，任何「顺手对齐」都可能把错误固化。所以本稿把「先裁决」写为 AC 前置，而不是直接改数字。

## What Changes

- `_lib/cli/orchestrate_cmd.py`：删死分支 + 注释指向真实回落链。
- `skills/rddf-session/scripts/rddf_sessions_gc.py`：删除（或接线复用，二选一）。
- `_lib/schemas/sessions_schema.json`：移除 `metrics` 属性（或按裁决给 dataclass 加字段 + 往返测试）。
- `skills/rddf-session/SKILL.md` + schema description + ADR-0064 增补：版本谱系表述统一。
- 测试：`tests/unit/` 补回落行为、gc 出口、metrics 往返（若选加字段）三类断言。

## Acceptance

- [ ] **AC-1** ① 出口：`grep -n '"current"' _lib/cli/orchestrate_cmd.py` 为 0 命中；且存在一条测试断言「`RDDF_OPENCODE_SESSION_ID` 缺失时回落 UUID、存在时用 env」（行为与删除前一致）。
- [ ] **AC-2** ② 出口（二选一，均须可判）：删除 ⇒ `grep -rn rddf_sessions_gc` 全仓 0 命中（白名单：`.rddf/**` 历史记录——improvement / `improvement-approved.md` / plans / reviews；`CHANGELOG.md` 条目；本 change 自身的 `openspec/changes/cleanup-rddf-session-residue/**`）**且 `tests/integration/test_rddf_sessions_gc.bats` 同批删除**（该文件 4 个 case 全部以「脚本存在」为前提，单独留着必然红）**且** `bats tests/integration/test_global_install_external_project.bats` 绿；接线 ⇒ `rddf sessions gc` 的单测覆盖到脚本路径且不再是死码，且脚本读键改为 `session_id` / `state`（现读 `id` / `status` 两个**已不存在的键**；`execution_session_id` 经 `normalize_sessions_document` 已读对）。
- [ ] **AC-3** ③ 出口（条件式）：默认路径 ⇒ `grep -n '"metrics"' _lib/schemas/sessions_schema.json` 为 0 且 `rddf doctor --category state` 绿，且**同批更新**两处钉住 metrics 的测试（`tests/unit/test_no_stale_dup_layer.py:148` 的守卫 + `tests/unit/test_session_metrics.py` 的 metrics 断言，per ADR-0064 增补 B）；若改为加字段 ⇒ 必须有一条「带 `metrics` 的记录 `RddfSession(**s)` 不抛 + `to_dict()` 往返一致」的测试。
- [ ] **AC-4** ④ 出口：按 **ADR-0064 增补 B**（已裁决 2026-12-15；落地判据 V-13）落地 ——（a）`sessions_schema.json` 顶层 `version.const == "v1"`，顶层 `version.description` 指向能力谱系，`properties.version.description` 保持逐字判据串为真源；（b）`skills/rddf-session/SKILL.md`、schema description、ADR 三处指向同一表述串；（c）`docs/schemas/README.md:7` 与 `:124` 改为「改载荷结构时更新 `properties.version.description` 的能力谱系；顶层 `version.const` 恒 v1」口径，README「Version」列 sessions 行改为「v1–v4（能力谱系；载荷恒 1）」；（d）`tests/unit/test_session_metrics.py` 的 const 断言改为 `v1`；（e）回归：ADR-0040 / ADR-0055 头部修订指针行仍在位。
- [ ] **AC-5** ⑤ 已登记不悬空：后续挂点落在**独立入库载体**（`.rddf/improvement-suggestions.md` 表行或独立 improvement 草稿），不得只靠本 improvement 自指 —— 判据 = `grep -rln add-delegate-session-leak-visibility .rddf/ | grep -v cleanup-rddf-session-residue.md` 非空。
- [ ] **AC-6** `./test.sh --gates` 绿；`bash tests/scripts/report_regression.sh` 无新增失败；`rddf doctor --category state` / `layout` 绿。

## Capabilities

- 无新增对外能力；收敛四项不一致（工具面 / schema 面 / 文档面）。

## Impact

- **影响面**：`_lib/cli/orchestrate_cmd.py`、`skills/rddf-session/`（脚本删除或接线 + SKILL.md）、`_lib/schemas/sessions_schema.json`、`tests/unit/`（2–3 个新断言）、ADR-0064 增补（由 architect 写）。
- **依赖**：AC-4 前置为 architect 裁决 ⇒ 该项不可与其余三项并行盲改；若裁决迟迟不出，本稿可按 AC-1/2/3/5 先落，AC-4 单列（必须在 PR 中显式标记未闭环项，不得静默放行）。
- **后续挂点登记（不留悬空）**：`add-delegate-session-leak-visibility`（P3，功能：delegate 记录被 `kill -9` 后如何在 `sessions list` / gc 中被发现）。
- **风险**：删除已分发脚本对**外部 spoke 引用**不可控（本仓无引用，但 spoke 若以绝对路径调它即断）⇒ 需在 `docs/migration/` 或 CHANGELOG 记一行（与 `sync-session-field-rename-propagation` 的迁移文档同处落笔，避免两处叙事）。
- **回滚**：四项均为可独立回退的局部改动，无数据迁移。
