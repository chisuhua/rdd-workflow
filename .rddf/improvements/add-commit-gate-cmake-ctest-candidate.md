---
优先级: P1
priority: P1
来源: "2026-12-28 CppTLM spoke 设施可达性审查（.rddf/reviews/rdd-workflow-feasibility-review-2026-12-28.md §2.1）实测：生成器 CANDIDATES 无 cmake/ctest 形态 ⇒ C++ 仓推导落到 pyproject.toml 分支，产出裸 `python3 -m pytest`，而该仓裸 pytest 实测 120s 未完成 ⇒ 通用生成器会产出不可用声明"
阶段: phase-4
分类: quality-gate
类型: feature
状态: "✅ **已完成并归档**（2026-12-28 归档） · 原记录：已批准（2026-12-28 · planner 审查通过 + 修订（metis 1 轮 P0/P1 全采纳，AC 8→14）· metis 真审查 1 轮）"
生成时间: 2026-12-28
主题: 多方对称与回归
依赖: 无
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

# add-commit-gate-cmake-ctest-candidate

**主题**: 多方对称与回归
**副题**: commit-gate 声明生成器覆盖 CMake/ctest 形态，且只输出治理仓 schema 承认的字段

**delta**: modified commit-gate-declaration-bootstrap
**语义要求**: A project SHALL be able to generate a non-trivial commit-gate declaration | `rddf commit-gate init` SHALL only auto-derive verification commands that are statically known to run tests, and SHALL refuse — with a copy-pasteable explicit-argv template and a dedicated exit code — when it cannot; a refusal MUST NOT write, stage or commit anything. It SHALL auto-derive `ctest --test-dir build --output-on-failure` for a repository whose `CMakeLists.txt` (root or any nested one, excluding `.git` / `build`) contains a non-comment `add_test(`, preferring that candidate over `pyproject.toml`; it SHALL accept `--timeout-ms <N>` and write `timeout_ms` only when given; it SHALL write only the top-level keys `verify_commands` and (optionally) `timeout_ms` | A CMake project gets a ctest declaration | a repository has a `CMakeLists.txt` with a non-comment `add_test(` and `rddf commit-gate init` runs | the command writes `.rddf/commit-gate.json` whose `verify_commands` is `[["ctest", "--test-dir", "build", "--output-on-failure"]]`, keeps only the `verify_commands` (+ optional `timeout_ms`) top-level keys, and prints a hint that the build directory must be configured first (`cmake -B build`) ;; rdd doctor SHALL report unusable commit-gate declarations | `rddf doctor --category commit-gate` SHALL report a WARNING for each of five faces, checked in order and mutually exclusive (at most one finding): missing declaration, shell declaration, untracked declaration, bare script entry, and a declaration whose commands are auto-derived non-cmake toolchain candidates while the repository has CMake test evidence (a non-comment `add_test(` in a `CMakeLists.txt`) and no declared `ctest` command. The mismatch/shell/untracked faces SHALL name `.rddf/commit-gate.json`; a missing declaration SHALL name the expected path | A declaration missing the in-repo ctest entry is reported | a repository has a `CMakeLists.txt` with a non-comment `add_test(` and `.rddf/commit-gate.json` declares only `python3 -m pytest`, and `rddf doctor --category commit-gate` runs | one WARNING names `.rddf/commit-gate.json` and mentions `ctest --test-dir build --output-on-failure`

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-28）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **P0** `**语义要求**` 的 Requirement 名与 main spec 标题不匹配 ⇒ MODIFIED delta 生成必然报错；且整段替换会丢既有核心句 | **采纳**：收敛为 main spec 既有两条 Requirement 标题各一条；body 保留原核心句并追加 ctest / `--timeout-ms` / 键集合限定；新场景取新名（`A CMake project gets a ctest declaration` / `A declaration missing the in-repo ctest entry is reported`），既有场景由 `_compose_modified` 原样保留 |
| M-2 **P0** 候选优先级 / 混合仓（CppTLM 实测形态）未裁决 | **采纳**：CMake/ctest 候选排在 `CANDIDATES` 首位（`add_test(` 是正信号，`pyproject.toml` 只表明打包方式）；AC-1 同时钉纯 CMake 仓与含 `pyproject.toml` 的混合仓 ⇒ 均返回 ctest argv |
| M-3 **P0** 「CMake 测试证据」`enable_testing()` 或 `add_test(` 自相矛盾（只有 enable_testing 无用例） | **采纳**：证据 = `CMakeLists.txt` 的**非注释行**含 `add_test(`；`enable_testing()` 仅作提示不作证据；AC-2 与 AC-13 钉住「只注释里有 add_test / 只有 enable_testing / 0 字节 ⇒ 不算证据」；子目录 `CMakeLists.txt` 算证据（跳过 `.git` / `build`），不可读/非 UTF-8 视为无证据不抛栈 |
| M-4 **P0** `detect_unresolved_entries` 语义被覆写（有证据的仓不会走到它） | **采纳**：改为「有 `CMakeLists.txt` 但无 `add_test(`」时返回含 `ctest` 的提示项（`ctest --test-dir build --output-on-failure（未找到 cmake 测试件）`），写进范围与 AC-10 |
| M-5 **P0/P1** AC 可机判化：ctest argv 未冻结、AC-2 退出码未定、AC-8 不可静态判、`--timeout-ms` 校验/与既有声明交互未定义 | **采纳**：AC-1 断言精确 argv `== [["ctest","--test-dir","build","--output-on-failure"]]`；AC-2 钉 rc=3；AC-8 改为「建议命令 argv[0]==`ctest` + 不引用不存在路径 + 提示 `cmake -B build`」；AC-4 补非法 `--timeout-ms` rc=2 / 不写盘；AC-12 钉既有声明（无 `--force` / `--force` 沿用）行为不变 |
| M-6 **P1** doctor 面 ⑤ 与「四面互斥」契约、与「不替使用方仓决定命令」冲突（混合仓显式声明 pytest 不应告警） | **采纳**：面 ⑤ 排在 ①–④ 之后且互斥；触发条件收紧为「声明命令**全部**是可自动推导的非 cmake `toolchain` 候选 且 无 ctest 命令 且 仓内有 CMake 测试证据」⇒ 显式 argv 声明（`explicit_argv`）或已含 ctest 不报；AC-5 钉死 |
| M-7 **P1/AI slop** 生产代码加「输出键集合常量 + 自检函数」仅服务一个断言；AC-7 源码 grep 否定断言脆弱；治理仓 schema 本仓不可读 | **采纳**：删掉自检函数；AC-7 只断言 `json.loads(render_declaration(...))` 顶层键集合恰为 `{"verify_commands"}` 或 `{"verify_commands","timeout_ms"}`；不宣称「与治理仓 schema 逐字对齐」只声称「不产出 schema 外三键」 |
| M-8 **P1** 缺 AC：输出提示「须先完成构建配置」、文档/CLI 摘要同步（`_print_help`/`_USAGE`/`cli/__init__`/doctor SKILL.md 仍写「三面」/`fix_hint` 工具链列举）、面 ⑤ 互斥 | **采纳**：AC-9（`cmake -B build` 提示）+ AC-11（文档/CLI 同步可机判 grep） |
| M-9 **P2** AC-3 变异测试执行方式未说明；`timeout_ms: None` 不得写出 null | **采纳**：AC-3 写明「实施者在 verify 报告记录：临时移除 cmake 候选后 AC-1 用例变红」；AC-4 断言不带参数时 `timeout_ms` 键不存在（无非 null 序列化） |

## 架构依据

`rddf commit-gate init` 的推导规则集中在 `_lib/commit_gate_declaration.py`（单一真源，生成器 / doctor / `--help` 文案共用）：

| 位置 | 现状 | 对 C++/CMake 仓的后果 |
|---|---|---|
| `CANDIDATES`（`:34-40`） | 只有 `pyproject.toml→pytest` / `go.mod→go` / `Cargo.toml→cargo` | **无 cmake/ctest 候选** ⇒ CMake 仓要么落不到任何候选，要么被 `pyproject.toml` 分支误捕 |
| `SCRIPT_ENTRY_EVIDENCE`（`:44-48`） | 脚本类入口一律判为「需显式 argv」⇒ 生成器 rc=3 拒绝 | 只有 `test.sh` 的 CMake 仓**无路可走**（只能手写） |
| `render_declaration`（`:212-214`） | 只输出 `{"verify_commands": [...]}` | 无 `timeout_ms`、无分层留痕位 |

**实测（2026-12-28，CppTLM spoke，C++/CMake + Python 混合仓）**：

```
derive_verify_commands('<spoke>')  →  [['python3', '-m', 'pytest']]
detect_unresolved_entries('<spoke>')  →  ['./test.sh']
```

裸 `python3 -m pytest --collect-only -q` 在该仓 **120 s 内未完成**（真实入口须显式给 `cpptlm_config/tests/ cpptlm/tests/ test/python/`）。
⇒ **通用生成器在 CMake 仓上会产出「看起来合法、实则把门禁拖死」的声明** —— 这是通用件的缺口，不是该仓的用法问题。

**另一处通用缺口：声明 schema 被误传。** 治理仓 `lib/commit-gate.ts:1169-1184` 的 `CommitGateDeclaration` 只有
`verify_commands` / `timeout_ms?` / `known_failures?` / `inspection?` 四个字段，
**没有 `version` / `project_type` / `notes`**。使用方仓若照「带 version/project_type/notes」的设想写声明，
字段会被治理仓静默忽略（`readDeclaration` 只做结构校验），**声明看似带元信息、实则无效**。
⇒ 生成器的输出形态必须与治理仓 schema 逐字对齐，并由 AC 钉住。

**已存在但覆盖不到本面的机制**：`known_failures` / `inspection`（治理仓 ADR D10，2026-11-28 归档）
已能表达「已知失败放行」；但其 **巡检载体提取**（从仓内找出能复现既有失败的命令）覆盖不到 pytest/go/cargo/npm/bats 仓
（`add-commit-gate-baseline-doctor-carrier` 已因「前置件在治理仓侧缺失」被拒）⇒ **载体提取归治理仓侧，不在本条范围**。

## 范围

- **In Scope**：
  1. `CANDIDATES` 增 CMake/ctest 候选并排在**首位**：证据 = 仓内任一 `CMakeLists.txt`（根或子目录，跳过 `.git` / `build`）的**非注释行**含 `add_test(`；
     argv 冻结为 `["ctest", "--test-dir", "build", "--output-on-failure"]`。
  2. `render_declaration` 支持可选 `timeout_ms`（给出才写该键；不给则该键不存在）；生成器 CLI 增 `--timeout-ms <N>`（正整数校验，非法 rc=2 不写盘）。
  3. `detect_unresolved_entries` 增 CMake 分支：有 `CMakeLists.txt` 但无 `add_test(` 时给出含 `ctest` 的可读提示。
  4. doctor `commit_gate_check` 增面 ⑤「形态不匹配」：仓内有 CMake 测试证据 且 声明命令**全部**为可自动推导的非 cmake `toolchain` 候选 且 无 `ctest` 命令 ⇒ 一条 WARNING 具名 `.rddf/commit-gate.json`（排在 ①–④ 之后、互斥）。
  5. 生成 ctest 声明时输出「须先完成一次构建配置」提示（含 `cmake -B build`）。
  6. **输出键集合**：`render_declaration` 只写 `verify_commands`（+ 可选 `timeout_ms`），不含 `version` / `project_type` / `notes`。
  7. 文档/CLI 摘要同步：`_print_help` / `_USAGE` / `_lib/cli/__init__.py` 摘要 / `skills/rdd-doctor/SKILL.md`（补齐既有第 ④ 面并增第 ⑤ 面）/ `commit_gate_check.py` 的 `fix_hint` 工具链列举 / `skills/rdd-builder/SKILL.md` 或 `USAGE.md` 的 commit-gate 段。
- **Out of Scope**：
  - ⛔ 不改治理仓 `plugins/commit-gate.ts` 的声明 schema 与判定逻辑（那是治理仓机制面）。
  - ⛔ 不实现 `known_failures` / `inspection` 的**载体提取**（归治理仓侧，见 `add-commit-gate-baseline-doctor-carrier` 被拒记录）。
  - ⛔ 不替任何使用方仓决定「哪些命令进声明」（面 ⑤ 只拦「全部命令都是自动推导的非 cmake toolchain 候选」这一自动推导形态）。
  - ⛔ 不改 `commit-gate-declaration-bootstrap` capability 的既有场景名与既有场景语义（只追加新场景 + 更新 Requirement 正文）。
  - ⛔ 不给 ctest 候选加 `--test-dir` 配置项（固定 `build`；`cmake -B build` 由提示告知）。

## 关键场景

- GIVEN 一个仅含 `CMakeLists.txt`（非注释行含 `add_test(`）、无 `pyproject.toml` 的仓
  WHEN 运行 `derive_verify_commands` / `rddf commit-gate init`
  THEN 返回精确 ctest argv `[["ctest","--test-dir","build","--output-on-failure"]]`，写盘 `.rddf/commit-gate.json`，输出含 `cmake -B build` 提示
- GIVEN 一个同时含 `pyproject.toml`（有 pytest 测试件）与含 `add_test(` 的 `CMakeLists.txt` 的混合仓
  WHEN 运行 `derive_verify_commands`
  THEN 仍返回 ctest argv（CMake 候选优先于 pyproject）
- GIVEN 一个含 `CMakeLists.txt` 但**无任何非注释 `add_test(`** 的仓（只有 `enable_testing()` / 仅注释里出现 / 0 字节）
  WHEN 运行 `rddf commit-gate init`
  THEN 以 rc=3 拒绝、不写盘，stderr 含手工模板与 ctest 未找到测试件提示
- GIVEN 一个仓内有 CMake 测试证据而 `.rddf/commit-gate.json` 只声明 `python3 -m pytest`（自动推导形态）
  WHEN 运行 `rddf doctor --category commit-gate`
  THEN 报 1 条 WARNING 具名 `.rddf/commit-gate.json` 并提及 `ctest --test-dir build --output-on-failure`
- GIVEN `.rddf/commit-gate.json` 声明显式 argv（如 `["python3","-m","pytest","test/python/"]`）而仓内有 CMake 测试证据
  WHEN 运行 `rddf doctor --category commit-gate`
  THEN 不报面 ⑤（不替使用方仓决定命令）

## Why

**不做的代价**：CMake/C++ 仓是 rdd-workflow 生态的**主要 spoke 形态之一**，而通用生成器对它们的唯一产出路径是
「误捕 pytest 分支」或「rc=3 拒绝」⇒ 使用方仓要么手写声明（生成器形同虚设），要么接受一条**不可用**的声明
（门禁每次提交都超时/空跑）。更坏的一种是：仓里**恰好**有 `pyproject.toml` ⇒ 生成器静默产出 `python3 -m pytest`
⇒ 声明「存在且非空壳」⇒ doctor 四面检测全绿 ⇒ **门禁看起来在生效，实际在跑一条与本仓无关的命令**。

**为什么是 P1**：这不是「加一个候选」的便利性需求，而是**通用件对一类仓形态给出错误产出**（doctor 判绿而门禁无效）。
且该缺口有实测证据（推导返回值 + 裸 pytest 120s 未完成），不是推测。

## What Changes

1. `_lib/commit_gate_declaration.py`：
   - `CANDIDATES` 首位增 CMake/ctest 候选（内容证据 `add_test(`，非注释行，根/子目录 `CMakeLists.txt`，跳过 `.git`/`build`）；
   - `render_declaration(verify_commands, timeout_ms=None)` 可选写 `timeout_ms`；
   - `detect_unresolved_entries` 增 CMake 分支；`_has_test_files` 增 cmake 识别（与内容证据同一判定）。
2. `_lib/cli/commit_gate_cmd.py`：增 `--timeout-ms`（正整数校验，非法 rc=2）；`_USAGE` / `_print_help` 同步 cmake/ctest 与 `--timeout-ms`；成功生成 ctest 声明时输出 `cmake -B build` 提示。
3. `skills/rdd-doctor/scripts/checks/commit_gate_check.py`：增面 ⑤（条件与互斥如上）；`fix_hint` 工具链列举同步；docstring 四面→五面。
4. 文档：`skills/rdd-doctor/SKILL.md`（补齐第 ④ 面 + 增第 ⑤ 面）、`skills/rdd-builder/SKILL.md` 或 `USAGE.md` 的 commit-gate 段、`_lib/cli/__init__.py` 摘要行。
5. 测试：`tests/unit/test_commit_gate_*.py` 增 ctest 推导（纯 CMake + 混合仓）/ 零证据拒绝 rc=3 / `--timeout-ms` / 面 ⑤ 与互斥 / 注释/非 UTF-8/子目录边界 / 判别力。

## Acceptance

- [ ] **AC-1**：`derive_verify_commands` 对「含非注释 `add_test(` 的 `CMakeLists.txt`」的仓返回**精确** `[["ctest", "--test-dir", "build", "--output-on-failure"]]`；含 `pyproject.toml` 且其 pytest 测试件存在的**混合仓**同样返回该 ctest argv（CMake 候选排在 pyproject 之前）。
- [ ] **AC-2**：`CMakeLists.txt` 存在但**无任何非注释 `add_test(`**（仅 `enable_testing()` / 仅 `#` 注释里出现 / 0 字节）时，`rddf commit-gate init` 以 `rc=3` 退出、不写 `.rddf/commit-gate.json`、stderr 含手工模板与未找到 cmake 测试件的提示。
- [ ] **AC-3**：**判别力**：AC-1 的用例断言**精确 argv**（非宽松「含 ctest」）；实施者在 verify 报告记录变异测试——临时从 `CANDIDATES` 移除 cmake 候选后 AC-1 用例变红，恢复后全绿。
- [ ] **AC-4**：`rddf commit-gate init --timeout-ms 300000` 写出的声明 `timeout_ms == 300000`；不带该参数时声明**不含** `timeout_ms` 键；`--timeout-ms` 非整数 / `0` / 负数 / 缺值 ⇒ `rc=2`、不写盘。
- [ ] **AC-5**：`rddf doctor --category commit-gate` 面 ⑤：仓内有 CMake 测试证据、声明命令**全部**为非 cmake `toolchain` 候选（如 `python3 -m pytest`）且无 `ctest` 命令 ⇒ 1 条 WARNING 具名 `.rddf/commit-gate.json` 且 `fix_hint` 含 `ctest --test-dir build --output-on-failure`；面 ⑤ 排在 ①–④ 之后且互斥（全 category 最多 1 条 finding）；声明为 `explicit_argv` 或已含 `ctest` ⇒ 不报面 ⑤。
- [ ] **AC-6**：既有 pytest / go / cargo 三类推导与既有 commit-gate 相关 bats / pytest 用例**全绿**（无 CMake 证据的仓行为不变）。
- [ ] **AC-7**：**schema 键集合**：`json.loads(render_declaration(cmds))` 顶层键集合恰为 `{"verify_commands"}`；带 timeout 时恰为 `{"verify_commands", "timeout_ms"}`；不含 `version` / `project_type` / `notes`（断言落在输出而非源码 grep）。
- [ ] **AC-8**：面 ⑤ WARNING 的建议命令形如 `ctest --test-dir build --output-on-failure`（`argv[0] == "ctest"`、不含仓内不存在的文件路径断言），且文案提示先完成构建配置（`cmake -B build`）。
- [ ] **AC-9**：`rddf commit-gate init` 推导出 ctest argv 并写盘时，stdout 含「须先完成一次构建配置」提示（含 `cmake -B build` 字样）。
- [ ] **AC-10**：`detect_unresolved_entries` 在「有 `CMakeLists.txt` 但无 `add_test(`」的仓返回含 `ctest` 的提示项（形如 `ctest --test-dir build --output-on-failure（未找到 cmake 测试件）`）；有 `add_test(` 时不返回该提示项。
- [ ] **AC-11**：文档/CLI 同步可机判：`_print_help` 输出含 `ctest` 与 `--timeout-ms`；`skills/rdd-doctor/SKILL.md` 的 commit-gate 段含第 ④ 与第 ⑤ 面描述（不再只写三面）；`skills/rdd-builder/SKILL.md` 或 `USAGE.md` 的 commit-gate 段提及 ctest。
- [ ] **AC-12**：既有声明交互不变：目标声明已存在且未 `--force` ⇒ `rc=0` 不覆盖（即使带 `--timeout-ms` 也不写）；`--force` 且既有声明合法 ⇒ 沿用、不写盘（现状逐字不变）。
- [ ] **AC-13**：边界：`CMakeLists.txt` 不可读 / 非 UTF-8 ⇒ 视为无证据不抛栈；`add_test(` 仅在 `#` 注释行 ⇒ 不算证据；子目录 `CMakeLists.txt`（如 `tests/CMakeLists.txt`）含非注释 `add_test(` ⇒ 算证据；扫描跳过 `.git` 与 `build` 目录。
- [ ] **AC-14**：端到端 + 门：CMake-only 仓跑 `rddf commit-gate init` 写出可解析 `.rddf/commit-gate.json`（`verify_commands` 为 ctest argv）；相关 pytest（`tests/unit/test_commit_gate_*.py`）与 `./test.sh --gates` 全绿。

## Capabilities

- **新增**：commit-gate 生成器的 CMake/ctest 候选 + 显式超时参数。
- **新增**：doctor 的「声明形态与仓内实际入口不匹配」检出面。
- **恢复**：CMake/ctest 形态的 spoke 仓**第一次**能由通用生成器得到可用声明（此前只有「误捕」或「拒绝」两条路）；混合仓不再被 pyproject 分支误捕。

## Impact

- **正面**：CMake 仓获得「生成器可用」的入口；doctor 能拦住「声明在、门禁无效」这一静默缺口；输出字段与治理仓 schema 钉死，消除「静默忽略字段」风险。
- **负面 / 风险**：候选表变大 ⇒ 「推导出的声明不可用」的面变多（AC-2/AC-5 就是为此设的牙）；`--test-dir` 固定 `build` 是约定，非 `build` 布局的仓需手写声明（由 AC-9 提示告知）；面 ⑤ 仅在自动推导形态触发，显式声明不被误报。
- **依赖关系**：本条**不依赖**治理仓任何改动 ⇒ 可独立实施；治理仓 `CommitGateDeclaration` schema 在本仓不可读 ⇒ AC-7 只断言「不产出 `version`/`project_type`/`notes`」，不宣称与治理仓 schema 逐字对齐（单向耦合：本条 → 治理仓方向无依赖）。
- **跨仓说明**：本条改的是 rdd-workflow 仓（通用件）；使用方仓只需重跑 `rddf commit-gate init` 即可受益，**不需要在本仓改代码**。
