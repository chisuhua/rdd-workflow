# verify: fix-archive-delta-target-guard — 遗留 #4 收口（D-8「P3 archive 前复用同一实现」）

> **收口对象**：`fix-proposal-generator-output-fidelity` 验收报告
> （`.rddf/reviews/fix-proposal-generator-output-fidelity-verify.md`）**已知遗留 #4** ——
> 「`validate_delta_targets.py` 的『目录名即 target』解析同步只做到**生成侧**（P0 预检）；
> P3 archive 前的复用未接线」。
> **执行日期**：2026-12-30 ｜ **范围**：只闭合该遗留，不扩范围。
> **归档工件不动**：原验收报告保持原样（审计链不重写），本文件是它的闭合凭据。

## 1. 遗留描述的复核（先确认遗留是真的，再动手）

遗留 #4 的措辞是「P3 archive 前的复用未接线」。复核时发现**比遗留描述更严重**：

| # | 事实 | 取证 |
|---|---|---|
| F1 | 守卫**没有**任何可执行调用方 | 全仓 grep：`_lib/validate_delta_targets.py` 的引用只剩 CI（路径错误）+ 一个注释 + 一个文件名清单 |
| F2 | CI 的引用**指向不存在的文件** | CI 调 `skills/_lib/validate_delta_targets.py`；该文件不存在（flatten 后真实路径 `_lib/validate_delta_targets.py`）⇒ `python3` exit 2 |
| F3 | 该 CI step 在本仓是**空转** | `openspec/changes/` 被 `.gitignore:47` 忽略 ⇒ CI 里 `openspec/changes/*/` 匹配不到任何东西 ⇒ 循环体永不执行 |
| F4 | 守卫的**目标解析规则与 openspec 相反** | 见下 |

### F4 的取证（openspec 1.14.3 实测 + 源码）

`@fission-ai/openspec` 1.14.3（`dist/core/specs-apply.js::findSpecUpdates`）：

```js
const discovered = await discoverSpecFiles(changeSpecsDir);
for (const { id, specFile } of discovered) {
    const targetFile = path.join(mainSpecsDir, ...id.split('/'), 'spec.md');
```

⇒ **delta 在 `specs/` 下的相对路径就是目标 capability 路径**；正文里的 `modifies:` / `target:`
根本不被识别（`dist/core/parsers/requirement-blocks.js` 只解析四种 section 标题 +
`### Requirement:` 头，无 target 字段）。

⇒ v1 的规则（「正文标记优先，否则 change 自己的 capability 名」）与 openspec **不一致**，后果实测：

```
$ python3 _lib/validate_delta_targets.py my-change     # delta 在 specs/real-cap/spec.md
❌ my-change: 1 delta target(s) invalid:
  ❌ MODIFIED target 'my-change' not in main openspec/specs/
     Available: ['real-cap']        ← real-cap 明明存在
```

**假阴性**：v1 判 `my-change` 不存在 ⇒ 但 openspec 会写到 `openspec/specs/real-cap/spec.md`
⇒ 守卫拦错了对象；反过来，一个真会被 openspec 中止的 delta 反而被 v1 **放行**。

### 真实语料回归（决定性证据）

拿本仓**全部**归档 delta（255 份、84 个 MODIFIED/RENAMED 块）跑两条规则：

| 规则 | 结果 |
|---|---|
| 旧（v1：change 自己的 capability 名） | **45 / 45 个 MODIFIED/RENAMED 块全部被误拒**（假失败率 100%），正确通过 0 个 |
| 新（相对路径即目标，与 openspec 对齐） | **0 误拒 / 0 标记冲突**（84 个块全过） |

⇒ 旧规则不是「小 bug」而是**方向性错误**：照它接线，归档会被大面积误拒
（这正是「接线」与「改规则」必须一起做的原因）。
⇒ 同时核对了本仓的目录约定：255 份归档 delta **全部**按 capability 命名目录
（旧语义的「目录名 == change 名」0 例），38 个历史标记**全部**等于所在目录名 ⇒
新规则的冲突判定在真实语料上零误报。

### 与真实 openspec 的判决一致性（端到端，两向）

不是只测「守卫自己怎么判」，而是**拿同一份 delta 同时问守卫和真的 `openspec archive`**：

| 场景 | 守卫 | openspec 1.14.3 | 结论 |
|---|---|---|---|
| A. delta 落在 `specs/missing-cap/`（该 capability 不存在） | exit 1，指名 `missing-cap` | exit 1：`target spec does not exist; only ADDED requirements are allowed for new specs…` | **一致（都拒）** |
| B. delta 落在 `specs/real-cap/`（该 capability 存在） | exit 0 | exit 0（正常归档） | **一致（都放行）** |

⇒ 守卫的判决 = openspec 的判决，两向都对 ⇒ 它能替代「归档到一半才炸」。
（脚本顺序有讲究：守卫必须**先**跑 —— `openspec archive` 会把 change 目录移进
`openspec/changes/archive/`，事后再问守卫就找不到 change 了。）

### 结论：遗留 #4 成立，且比登记的更宽

不是「接线漏了」，而是「**接线漏了 + 接线了会误判 + 唯一引用路径是坏的**」⇒ 必须一起修。

## 2. 本次改动

| 文件 | 改动 |
|---|---|
| `_lib/validate_delta_targets.py` | 目标解析改为与 openspec 逐条对齐；`modifies:` 不再能改写目标（与目录名不符 ⇒ 判冲突并指名）；RENAMED 按 capability 目标判；递归发现（含嵌套布局 / 不跟随符号链接目录 / `specs/spec.md` 不参与）；新增 `--root`；去掉 `yaml` 依赖（不再需要） |
| `_lib/archive.sh` | 新增 `archive_delta_target_check()`（单一实现）；在 **tracked=false**（:1561）与 **tracked=true**（:1611）两处 `openspec archive` 之前调用 |
| `skills/rdd-builder/scripts/phase3_archive.sh` | lightweight 路径（:269）在 `openspec archive` 之前调用同一函数 |
| `_lib/quick_closeout.sh` | **rdd-quick mode (a)** 的收口路径（:294）—— 与 `archive_spec_preflight` 同属「delta 预检」组、共用同一个 skip 语义 |
| `.github/workflows/test.yml` | CI 引用改为真实路径 `_lib/validate_delta_targets.py` |
| `tests/unit/test_validate_delta_targets.py` | 重写 + 补 in-process 用例（24 例） |
| `tests/integration/test_archive_delta_target_guard.bats` | 新增（8 例） |
| `tests/integration/test_rdd_quick_isolation.bats` | `LOCKED_ARCHIVE_SH` 重捕（`_lib/archive.sh` 合法变更 ⇒ 按既有惯例重捕 + 记 Note） |

### 归档路径共 **4** 条（不是 3 条）

接线时实测发现 **rdd-quick mode (a)** 有**自己的**归档入口
（`_lib/quick_closeout.sh` → `quick_closeout`，它同样跑 `archive_spec_preflight` +
`archive_gate_check` 再 `openspec archive`）⇒ 守卫必须接在那儿，否则 rdd-quick
是一条绕过守卫的归档路径。接线断言因此从「3 条路径」改成「4 条路径」。
（`archive_delta_target_check` 住在 `_lib/archive.sh`，`quick_closeout.sh` 已在 :281 source 它 ⇒ 同一实现。）

### 一处必须显式处理的坑（lightweight 接线）

`phase3_archive.sh` 里那个 subshell 位于 `||` 列表左侧 ⇒ **subshell 内 `set -e` 被挂起**
⇒ 守卫返回 1 不会中止 subshell ⇒ 会被后一条 `archive_spec_preflight` 的成功**吞掉**。
实测：

```
$ bash -c 'set -euo pipefail; ( false; echo "SECOND RAN" ) || echo CAUGHT'
SECOND RAN                    ← 守卫的失败被吞
$ bash -c 'set -euo pipefail; ( false || exit 1; echo "SECOND RAN" ) || echo CAUGHT'
CAUGHT                        ← 显式 exit 1 后正确中止
```

⇒ 接线写成 `archive_delta_target_check ... || exit 1`（已落注释说明其为 load-bearing）。

### 另一处必须显式处理的坑（幂等）—— **由既有测试套件抓出来**

第一次接上 rdd-quick 那条路径后，`tests/integration/test_quick_closeout.bats` 的 3 条
「re-run 收敛」用例红了。归因：守卫**不幂等** ——
`openspec archive` 会把 change 目录**移进** `openspec/changes/archive/`，
所以**重跑**收口时 change 目录已经不在了 ⇒ 守卫把「change 不存在」当成硬失败
（CLI 的 `find_change_dir` 在找不到 change 时 exit 1）⇒ 收口返回 2 而不是 0。

⇒ 修法：守卫在归档语境下**幂等** —— change 目录不存在 ⇒ 没有 delta 可守 ⇒ 放行
（CLI 本身保持严格：被点名的 change 不存在，对它自己的调用方（如 CI）就是错误）。
并补了回归用例 `guard: an already-archived change (no change dir left) is allowed`。

⇒ **教训**：这条坑是既有测试套件抓出来的，不是评审看出来的 —— 守卫一旦接进
「会被重跑」的路径，幂等性就是硬要求。

## 3. 逐条判定（每条都有工具证据）

| # | 判据 | 证据 | 判定 |
|---|---|---|---|
| A1 | 目标解析 = delta 的相对路径 | `test_modified_section_passes_when_target_spec_exists`（主 spec 与目录同名 ⇒ 绿）+ `test_nested_delta_layout_resolves_to_nested_target`（`area/cap` ⇒ 绿）+ `test_nested_delta_layout_fails_when_nested_target_missing`（只有 `cap` ⇒ 红，且报 `area/cap`） | ✅ |
| A2 | `modifies:` 不得改写目标 | `test_body_marker_does_not_redirect_the_target`：delta 在 `specs/new-cap/`、标记 `modifies: existing-target`、主 spec 只在 `existing-target` ⇒ **rc=1** 且输出含 `new-cap`（v1 会 rc=0） | ✅ |
| A3 | 标记与目录名不符 ⇒ 判冲突 | `test_body_marker_contradicting_the_directory_is_a_conflict` ⇒ rc=1 且指名 `other-cap` | ✅ |
| A4 | RENAMED 语义 = capability 目标存在 | `test_renamed_section_fails_when_target_spec_missing`（红）+ `test_renamed_section_passes_when_target_spec_exists`（绿） | ✅ |
| A5 | ADDED 豁免 | `test_added_section_passes_when_no_main_spec` ⇒ rc=0 | ✅ |
| A6 | `specs/spec.md` 不参与（openspec 语义） | `test_delta_directly_at_specs_root_is_ignored` ⇒ rc=0 | ✅ |
| A7 | v2 回归守卫仍拦得住 | `test_v2_g_gpu_client_meyers_fallback_regression` ⇒ rc=1 | ✅ |
| A8 | 共享守卫的拒绝/放行 | bats 1–4：缺目标 ⇒ 拒（含 `missing-cap` + `target spec does not exist`）；有目标 ⇒ 放行；ADDED-only ⇒ 放行；无 delta ⇒ 放行 | ✅ |
| A9 | **lightweight 真跑 e2e 拒绝归档** | bats 5：真实 `phase3_archive.sh` ⇒ **exit 7** 且 `openspec/changes/demo` **仍在**、`archive/2026-01-01-demo` **不存在** | ✅ |
| A10 | 合法 delta 仍能归档（不误伤） | bats 6 ⇒ exit 0 且已归档 | ✅ |
| A11 | **四条**路径都接线 | bats 7：`archive.sh` 2 处 + `phase3_archive.sh` 1 处 + `quick_closeout.sh` 1 处 | ✅ |
| A12 | 守卫在 `openspec archive` **之前** | bats 8：逐文件核对「每个 `openspec archive` 调用之前都有守卫」且「没有孤立守卫」 | ✅ |
| A13 | 守卫自身的覆盖率不再是 0 | `tests/KNOWN_COVERAGE.txt` 的 `_lib/validate_delta_targets.py` 原为 **0.0**（测试全走 subprocess ⇒ coverage 看不见）⇒ 补 in-process 用例后**全量实测 83.7%**，基线按仓内惯例更新为实测值 | ✅ |
| A14 | sha256 pin 重捕 | `test_rdd_quick_isolation.bats` 的 `LOCKED_ARCHIVE_SH` 因 `_lib/archive.sh` 合法变更而重捕 + 记 Note（`archive_gate_check` 判定逻辑逐字未动 ⇒ pin 保护的不变式成立） | ✅ |
| A15 | deferral 登记合规 | 本文件 §6 #3 的「另案」按仓内约定登记为 `另案（backlog：…）` ⇒ 不再是**未登记** deferral（`scan_terminal_findings` 不计 ⇒ 普查清单 108 条不变） | ✅ |
| A16 | 守卫**幂等**（重跑归档不误拒） | `test_quick_closeout.bats` 的 3 条「re-run 收敛」用例曾因守卫不幂等而红（`openspec archive` 会把 change 目录移走 ⇒ 重跑时 change 不存在）⇒ 守卫改为「change 目录不存在 ⇒ 放行」；补用例 `guard: an already-archived change (no change dir left) is allowed`；该套件 29/29 绿 | ✅ |

## 4. 验证步骤

1. **静态检查 / 编译**：`./test.sh --gates` ⇒ **ALL PASSED**（ruff / mypy strict / doctor structural /
   markdown drift / ADR 形态增量门 / `openspec validate --all` **184/184**）
2. **单元测试**：`pytest tests/unit` ⇒ **4816 passed / 3 skipped**（3 = 既有 skip）
3. **集成**：`pytest tests/integration` ⇒ 185 passed；bats 归档相关六套 ⇒ **91 ok / 0 not-ok**
   （`test_lightweight_branch_and_archive` 28 + `test_archive_worktree_artifact_sync` 17 +
   `test_phase3_archive_delegation` 6 + `test_quick_closeout` 29 + `test_rdd_quick_isolation` 2 +
   新增 `test_archive_delta_target_guard` 9）
4. **边界与错误路径**：无 delta / ADDED-only / 嵌套布局 / `specs/spec.md` / 标记冲突 /
   标记伪装 / 缺目标 / 有目标 —— 各自有用例
5. **遗留清扫**：改动文件内 `TODO|FIXME|XXX|MUTATION|breakpoint` ⇒ **零残留**；
   命中的 `print(` 全部是既有嵌入式 Python 的用户可见输出，非调试残留

## 5. 回归

- `./test.sh --gates` ⇒ ALL PASSED
- `pytest tests/unit` ⇒ 4816 passed / 3 skipped
- `pytest tests/integration` ⇒ 185 passed
- bats 归档相关六套 ⇒ 91 ok / 0 not-ok（新增 bats 9/9 绿）
- `./test.sh --full --regression` ⇒ 见 §6

## 6. 已知遗留（登记，不静默）

| # | 遗留 | 归属 |
|---|---|---|
| 1 | CI 的 delta 校验 step 在**本仓**仍是空转（`openspec/changes/` 被 gitignore ⇒ 循环体不执行）⇒ CI 侧只有「路径修对了」，本仓跑不到 | 本仓 `git.openspec_tracked: false` 的固有约束；openspec 入库的仓才有实际效果 |
| 2 | 守卫只判 **capability 级**目标存在；RENAMED 的 **FROM requirement** 是否存在、TO 是否与既有 requirement 撞名，仍由 openspec 在 archive 时判 | openspec 侧校验（`specs-apply.js:311-336`）；本次不复制其 requirement 级校验 |
| 3 | 本次未为守卫接线新增 openspec change（改动落在已归档 change 的遗留上，未另起立项） | 遗留闭合记录在本文件 + `CHANGELOG.md`；若需独立 openspec 审计轨迹，另案（backlog：openspec-change-for-delta-target-guard） |
| 4 | **仓内 `coverage baseline gate` 本就红**（与本次改动无关）：`tests/KNOWN_COVERAGE.txt` 最后更新于 2026-12-25，而被点名的文件（`_lib/adr_namespace.py` / `_lib/issue_refs.py` / `_lib/worktree_context_parity.py` / `skills/rdd-doctor/scripts/gen_deferral_census.py` 等）都是 **12-26 ~ 12-30** 由其它工作新增的 ⇒ 它们的覆盖率还没进基线 | 历史遗留（本次只把**自己**那个文件的基线从 0.0 更新到实测 83.7；范围外的债不趁机清） |

## 7. 已用轮次

**1 / 3**（`RDDF_VERIFIER_MAX_LOOPS=3`）。失败项：**0**。

## 8. 与原遗留的对应

| 原遗留 #4 的子项 | 状态 |
|---|---|
| 「目录名即 target」解析同步 | ✅ 已做（与 openspec 逐条对齐，含嵌套布局与符号链接边界） |
| 「P3 archive 前复用同一实现」 | ✅ 已做（**四条**归档路径共用 `archive_delta_target_check` → 复用 `validate_delta_targets.py` 单一实现） |
| 「P0 生成侧」 | ⏭ 不动 —— 生成侧本来就有自己的本地预检（`generate_full_proposal.py` 的 MODIFIED 目标存在 + Scenario 守恒），本次未改其语义 |
