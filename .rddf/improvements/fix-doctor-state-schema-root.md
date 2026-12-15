---

优先级: P1
来源: 2026-12-14 在用 spoke 仓（HydraForge）实测 rdd doctor 的 state 类 3 条误报 —— `sessions.json`
  / `iteration.json` / `.cross-repo-deps-cache.json` 各报一条 `schema X not found`，但三个
  schema 文件在上游包里都存在（`_lib/schemas/{sessions,iteration,cross_repo_deps_cache}_schema.json`）⇒
  不是缺文件，是**根取错**；顺带发现该 category 的 JSON-Schema 校验在 spoke 仓里**从未真正执行**
阶段: phase-4
分类: core-impl
类型: bugfix

主题: rdd-workflow
依赖: 无（独立修复；不涉及 schema 内容变更）
roadmap_ref:
  project_id: 多方对称 + 回归 (P1-P3, 后续)
  phase: phase-4
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-14 · planner 批次审查通过 · metis 真审查 1 轮（批量）· 事实核验回源码）"

---

**优先级**: P1 | **来源**: 2026-12-14 spoke 仓实测（HydraForge，doctor 171 条里 3 条属此类） | **阶段**: phase-4 | **分类**: core-impl | **类型**: bugfix

**主题**: doctor 的 state 类把 schema 解析到 **spoke 仓**（应为**包根**）⇒ 3 条永久误报 + 校验静默不执行

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 10 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M1-1 **隐藏意图** | 真正要的不是「消 3 条误报」，而是「诊断器在 spoke 上从『没跑到』退化成『跑错地方』」 | **采纳**：AC-4 原本用「逐条相同」把目标压回「只消噪」⇒ 见 M1-3 的改写 |
| M1-2 **新事实（同文件同 category 的第二个缺陷）** | `state_schema_check.py:78` 的 `_check_schema_version_metadata` 调 `resolve_real_lib_path("schemas", ...)` 传的是**目录**，而 helper 末尾是 `real.is_file()`（`path_resolver.py:46`）⇒ **恒抛异常 ⇒ 该子检查在**任何**仓（含本仓）都恒不执行**（已实测确认） | **采纳，但判定为「不属本提案」**：该子检查校验的是 **schema 自身**的 `version.const`，而 `sessions_schema.json` 的 `const='v3'` 是其描述中**有意**的版本（与检查期望的 `'v1'` 冲突）⇒ 修好路径即新增 1 条**语义争议**的告警（ADR-0016 口径问题 ⇒ architect 域）⇒ **另案（backlog：doctor-state-schema-version-metadata 恒死 + version.const 口径裁决）**；本提案只修 **state 文件的 schema 校验**（`:202`） |
| M1-3 **AC 是「把 bug 保留下来」的验收标准** | AC-4「rdd-workflow 自身逐条相同」在**不修 `:78`** 时恒成立 ⇒ 零判别力 | **采纳**：AC-4 改为**路径级**判据（抽出 `_resolve_schema_dir()` 并单测三种布局），并保留一条「本仓 finding 集合**恰新增 0 条**」的显式断言（新增 0 条是**结果**，不是**原因**） |
| M1-4 **AC-3 的「去重」子句零判别力** | 「同一 inode / realpath 不重复报」只有在「两处都搜并合并候选」的实现下才有意义；若实现是「先命中先用」，该子句恒真 | **采纳**：AC-3 的去重条款改写为**可判定的等价性**：「项目根 `_lib` 是指向包根的 symlink 时，`Path.resolve()` 后两者契约等价 ⇒ 同一份 schema 只校验一次」 |
| M1-5 **事实错误** | Impact 里「本仓 `_lib` 是符号链接」**不成立**（本仓 `_lib` 是真实目录） | **采纳**：改为「本仓 `_lib` 是**真实目录**（`ls -ld` 可验）；**部分** spoke 的 `_lib` 是符号链接」 |
| M1-6 **优先级方向矛盾** | What Changes 说「包根优先」，Impact 说「项目根优先」 | **采纳**：统一为「**项目根存在该文件 ⇒ 用项目根；否则回落包根**」 |
| M1-7 **slop（恒真条款）** | AC-4 属「改前逐条相同」型恒真条款 | **采纳**：见 M1-3；并按本批共性要求补「删掉本提案的代码改动，该用例必红」的判别力说明 |

**跨提案共性（本批，metis 末节）—— planner 采纳的三条**

1. **配置落点必须先统一**：`.rddf/config/**` 被 `docs/architecture/agent-role-alignment.md:57,111` 定为「rdd 不读不写不校验」，且 `test_skill_role_declarations.py:65` 断言无 skill owns 它 ⇒ 本批凡要落配置的（#5 #6 #9）**不得**用 `.rddf/config/`；合法落点只有三种：顶层 `.rddf/<name>.txt` 清单（`deferral-exemptions.txt` 形态）/ `project.yaml` 的 `doctor:` 命名空间 / `_lib/config.py` 多源栈（ADR-0027 D：**不**新建独立配置文件）。
2. **「二选一 / 三选一」必须在 planner 阶段收敛**：本批 6 份把备选留在 What Changes 而 AC 对多种实现都绿 ⇒ 设计权实际旁落给 builder ⇒ 本轮逐份收敛为**单一主选 + Rejected alternatives（附理由）**。
3. **恒真条款统一处理**：本批「改前逐条相同 / 零 finding」型恒真条款至少 7 处 ⇒ 统一要求换成**集合 / 路径 / severity 级**断言，或补「删掉改动必红」的判别力说明。

## Why

`skills/rdd-doctor/scripts/checks/state_schema_check.py:202` 这样取 schema：

```python
schema_path = resolve_real_lib_path(f"schemas/{schema_name}", project_root=project_root)
```

而 `resolve_real_lib_path` 的语义是 `<project_root>/_lib/<relative>`（见 `skills/rdd-doctor/scripts/path_resolver.py` 的 `return root / "_lib" / relative`）。这里传入的 `project_root` 是 **spoke 仓根** ⇒ 实际去找 `<spoke>/_lib/schemas/...`。

spoke 仓按设计**没有** `_lib/`（那是 rdd-workflow 包自己的目录，`_lib` 在 spoke 里只是一个可选的 per-machine 符号链接）⇒ `LibPathNotFoundError` ⇒ 落到 except 分支，报 `schema X not found` 并 `continue`。

两个后果，第二个比第一个严重：

1. **3 条永久误报**：任何运行过 rdd-workflow 的 spoke 仓，`rddf doctor` 都会带这 3 条 WARNING（实测 HydraForge 2026-12-14 基线 169 条里有 3 条是它）。
2. **校验实际不执行**：category 名是「按 `_lib/schemas/*.json` 校验 `.rddf/state/*.json`」，但走到 except 就 `continue` ⇒ **spoke 仓的 state 文件从未被 schema 校验过**。这是「诊断器报了个看起来像环境问题、实则是自己走错路」的形态 —— 用户按 fix_hint（`check that _lib/schemas/X exists`）去查永远查不出东西。

同文件 `:19` 已经算好了包根（`_PACKAGE_ROOT = Path(__file__).resolve().parents[4]`），但只用于 `sys.path`，没用于 schema 解析。

## What Changes

1. `state_schema_check.py` 的 schema 解析改为「**项目根优先、回落包根**」：项目根存在 `_lib/schemas/<name>` ⇒ 用它；否则用 `_PACKAGE_ROOT / "_lib" / "schemas" / name`（包内自带的那份）。落地形态：**抽出 `_resolve_schema_dir(project_root) -> Path`**（单点可测，`:202` 与其它调用点共用）。
   - ⚠ **2026-12-14 planner 复核**：原稿写「包根优先」而 Impact 风险段写「项目根优先」——**方向相反** ⇒ 此处定案为「**项目根存在该文件 ⇒ 用项目根；否则回落包根**」（与 AC-3 的 override 语义一致；本仓两条路径指向同一份 ⇒ 按 `Path.resolve()` 去重）。
2. 失败路径的文案改为可分辨两种情形（「包里没有这个 schema」vs「找到了但解析失败」），不再把「路径错」伪装成「文件缺失」。
3. 新增单测：① 临时项目（无 `_lib/`）⇒ **零** `schema not found`；② 同一临时项目里放一个**违反 schema** 的 `iteration.json` ⇒ 必须报「校验失败」（证明校验真的跑了，不是被跳过）；③ 项目自带 `_lib/schemas` 时优先用它（覆盖 override 语义）。

## 验收标准

- [ ] **AC-1（误报归零）** 在无 `_lib/` 的临时项目上跑该 category ⇒ 三个已知 state 文件**不产生** `schema X not found`；**先红后绿**（改动前该用例必红）。
- [ ] **AC-2（校验真的执行）** 同一项目放入一个违反 schema 的 `.rddf/state/iteration.json`（如 `changes` 不是数组）⇒ 必须产生一条校验失败 finding。**这条是主线**：只消误报而没恢复校验的改动视为未完成。
- [ ] **AC-3（override 与去重，可判定形态）** 抽出 `_resolve_schema_dir(project_root) -> Path` 并**直接单测其返回值**：① 临时仓**无** `_lib/` ⇒ 返回**包根**那份；② 临时仓放 `_lib/schemas/iteration_schema.json` ⇒ 返回**项目根**那份（override）；③ 项目根 `_lib` 是指向包根的 `symlink` ⇒ `Path.resolve()` 后两者**契约等价** ⇒ 同一份 schema 只校验一次（**不重复**报）。⚠ 原「同一 inode 不重复报」的措辞在「先命中先用」实现下恒真 ⇒ 换成上面这三条路径级判据。
- [ ] **AC-4（回归，显式化）** `rdd-workflow` 自身跑该 category ⇒ finding 集合相对改动前**恰新增 0 条**（**这是结果不是原因**：`:78` 的 version 元数据子检查**不在本提案范围内**，仍恒不执行 ⇒ 不新增它的告警；该伴随缺陷见 metis M1-2 的登记）。
- [ ] **AC-5（判别力自证）** 删掉本提案的代码改动（还原 `:202` 的 `project_root=project_root`）⇒ AC-1 与 AC-2 的用例**必须变红**（AC-1 出现 3 条 `schema X not found`、AC-2 不产生校验失败 finding）⇒ 证明这两条不是恒真条款。

## Capabilities

- **doctor 侧**：`state` category 的 schema 解析对「包根 / 项目根」两种布局都成立；误报归零、校验恢复。
- **不改**：schema 文件内容、`resolve_real_lib_path` 的语义（它是公共 helper，语义正确，错的是调用点）、其它 category、`:78` 的 version 元数据子检查（见 metis M1-2 的登记）。

## Impact

- **行为面**：spoke 仓的 `rddf doctor` 少 3 条 WARNING（且开始真正校验 state）；`rdd-workflow` 自身输出不变（AC-4：恰新增 0 条）。
- **风险**：若某 spoke 的项目根下**故意**放了一份与包不同的 `_lib/schemas`，解析优先级改变会让它改用包里的那份 —— 用 AC-3 的 override 判据（**项目根优先**）消除该风险（包根只在项目根**不存在**该文件时生效）。
- **事实更正（2026-12-14 planner 复核）**：原稿写「本仓 `_lib` 是符号链接」**不成立** —— 本仓 `_lib` 是**真实目录**（`ls -ld` 可验）；**部分** spoke 的 `_lib` 才是符号链接。
- **不在本提案**：① 其它也传 `project_root` 给 `resolve_real_lib_path` 的调用点（实施时按 `grep -rn "resolve_real_lib_path(" skills/rdd-doctor/scripts/checks/` 复查；**同文件同 category 的 `:78` 属本提案的已知伴随缺陷，已登记** ⇒ 另案（backlog：doctor-state-schema-version-metadata 恒死 + version.const 口径裁决））；② `version.const` 期望值口径（`'v1'` vs schema 自己的 `'v3'`）⇒ 属 ADR-0016 决策域，architect 裁决。
- **回滚**：单文件改动，回退即恢复旧行为（含回到「校验不执行」）。
