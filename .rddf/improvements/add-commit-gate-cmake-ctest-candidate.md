---
优先级: P1
priority: P1
来源: "2026-12-28 CppTLM spoke 设施可达性审查（.rddf/reviews/rdd-workflow-feasibility-review-2026-12-28.md §2.1）实测：生成器 CANDIDATES 无 cmake/ctest 形态 ⇒ C++ 仓推导落到 pyproject.toml 分支，产出裸 `python3 -m pytest`，而该仓裸 pytest 实测 120s 未完成 ⇒ 通用生成器会产出不可用声明"
阶段: phase-4
分类: quality-gate
类型: feature
状态: "📋 待批准（2026-12-28 起草 · 待 planner metis 审查 · 待用户裁决后立项）"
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
**语义要求**: commit-gate 生成器 SHALL 覆盖 CMake/ctest 形态 | `rddf commit-gate init` SHALL 为含 CMake 测试证据的仓推导 ctest argv，且在无测试证据时拒绝落盘（与 pytest/go/cargo 的零测试件形态同形） | C++ 仓的 ctest 候选被推导 | 仓内有含 `enable_testing()` 或 `add_test(` 的 `CMakeLists.txt`，且 `rddf commit-gate init` 运行 | 声明的 `verify_commands` 含一条 ctest argv，且输出提示该声明要求先完成一次构建配置 ;; commit-gate 声明 SHALL 只输出治理仓 schema 承认的字段 | 生成器输出的顶层键集合 SHALL 是 `verify_commands` 与 `timeout_ms` 的子集；SHALL NOT 产出 `version` / `project_type` / `notes` 等治理仓 `lib/commit-gate.ts` 的 `CommitGateDeclaration` 未定义的字段 | 生成器不产出 schema 外字段 | `rddf commit-gate init` 写盘 | 落盘 JSON 不含 `version` / `project_type` / `notes` 三个键 ;; commit-gate 声明 SHALL 支持显式超时 | `rddf commit-gate init --timeout-ms <N>` SHALL 把 `timeout_ms` 写入声明；未给出该参数时 SHALL 不写该字段 | 超时参数被写入 | `rddf commit-gate init --timeout-ms 300000` 运行 | 声明含 `timeout_ms` 为 300000 ;; doctor SHALL 报告形态不匹配的 commit-gate 声明 | `rddf doctor --category commit-gate` SHALL 在「仓内存在 CMake/ctest 测试证据但声明只含其他工具链命令」时给出 WARNING 并具名声明文件 | C++ 仓声明了 pytest 但仓内存在 ctest 证据 | 声明只含 `python3 -m pytest`，而仓内 `CMakeLists.txt` 含 `add_test(`，且 `rddf doctor --category commit-gate` 运行 | 一条 WARNING 具名 `.rddf/commit-gate.json` 并指出仓内存在未被声明的 ctest 入口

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
  1. `CANDIDATES` 增 CMake/ctest 候选：证据 = 仓内存在 `CMakeLists.txt` **且** 其含 `enable_testing()` 或 `add_test(`；
     argv 形态与 `--test-dir` 取值规则由 design 阶段裁决（至少覆盖 `ctest --test-dir <build-dir> --output-on-failure`）。
  2. **静态可判定性**：ctest 候选同样受「零测试件 ⇒ 拒绝」约束（未配置过的 build 目录 `ctest` rc=0 且 0 用例 ⇒ 等价空壳）。
  3. `render_declaration` 支持 `timeout_ms`（显式给出才写）；生成器 CLI 增 `--timeout-ms`。
  4. doctor `commit_gate_check` 增「形态不匹配」面：仓内存在 ctest 证据而声明未含 ctest 命令 ⇒ WARNING 具名声明文件。
  5. `detect_unresolved_entries` 在 CMake 仓返回可读提示（现在只会给 `./test.sh`）。
  6. **生成器输出键集合 ⊆ {`verify_commands`, `timeout_ms`}**，并以 AC 钉死（防再次长出 schema 外字段）。
- **Out of Scope**：
  - ⛔ 不改治理仓 `plugins/commit-gate.ts` 的声明 schema 与判定逻辑（那是治理仓机制面）。
  - ⛔ 不实现 `known_failures` / `inspection` 的**载体提取**（归治理仓侧，见 `add-commit-gate-baseline-doctor-carrier` 被拒记录）。
  - ⛔ 不替任何使用方仓决定「哪些命令进声明」「跟踪哪几层」（属使用方仓决策）。
  - ⛔ 不改 `commit-gate-declaration-bootstrap` capability 的既有 Requirement 文本之外的行为面（本条只扩推导覆盖面）。

## Why

**不做的代价**：CMake/C++ 仓是 rdd-workflow 生态的**主要 spoke 形态之一**，而通用生成器对它们的唯一产出路径是
「误捕 pytest 分支」或「rc=3 拒绝」⇒ 使用方仓要么手写声明（生成器形同虚设），要么接受一条**不可用**的声明
（门禁每次提交都超时/空跑）。更坏的一种是：仓里**恰好**有 `pyproject.toml` ⇒ 生成器静默产出 `python3 -m pytest`
⇒ 声明「存在且非空壳」⇒ doctor 四面检测全绿 ⇒ **门禁看起来在生效，实际在跑一条与本仓无关的命令**。

**为什么是 P1**：这不是「加一个候选」的便利性需求，而是**通用件对一类仓形态给出错误产出**（doctor 判绿而门禁无效）。
且该缺口有实测证据（推导返回值 + 裸 pytest 120s 未完成），不是推测。

## What Changes

1. `_lib/commit_gate_declaration.py`：
   - `CANDIDATES` 增 cmake/ctest 候选（含「测试件证据」判定，与既有三类同形）；
   - `render_declaration` 增 `timeout_ms` 支持（参数可选）；
   - 增「输出键集合」常量 + 一个自检函数（AC-7 的断言锚点）。
2. `_lib/cli/commit_gate_cmd.py`：增 `--timeout-ms`；增 CMake 仓的「无法自动推导」提示文案。
3. `skills/rdd-doctor/scripts/checks/commit_gate_check.py`：增「形态不匹配」面（仓内 ctest 证据 vs 声明内容）。
4. 文档：`skills/rdd-builder/SKILL.md` / `USAGE.md` 中 commit-gate 章节补「CMake/ctest 形态」一段。
5. 测试：`tests/` 增 cmake/ctest 候选的推导用例 + 零证据拒绝用例 + **判别力用例**（关掉候选分支 ⇒ 主用例变红）。

⚠ **设计待裁决点（交 design 阶段，本稿只列不拍板）**：
① ctest argv 的 `--test-dir` 取值（固定 `build`？读项目配置？多目录如何表达）；
② 「CMake 测试件证据」的判定口径（解析 `CMakeLists.txt` 文本 vs 找 `CTestTestfile.cmake`）；
③ 声明是否需要支持**多条** verify_commands（分层：快速闸 + 全量回归）—— 当前 schema 允许数组，但生成器只产出 1 条。

## Acceptance

- [ ] **AC-1**：给定含 `enable_testing()` 或 `add_test(` 的 `CMakeLists.txt` 的仓，`derive_verify_commands` 返回一条 ctest argv（不是 pytest/go/cargo）。
- [ ] **AC-2**：给定有 `CMakeLists.txt` 但**无任何 CMake 测试证据**的仓，`rddf commit-gate init` 以既有「拒绝」退出码退出、**不写盘**、输出含可复制的手工模板。
- [ ] **AC-3**：**判别力**：关掉 cmake 候选分支后，AC-1 的用例变红（变异测试，非空断言）。
- [ ] **AC-4**：`rddf commit-gate init --timeout-ms 300000` 写出的声明含 `timeout_ms` 为 300000；不带该参数时该键**不存在**。
- [ ] **AC-5**：doctor 在「仓内含 `add_test(` 而声明只含 `python3 -m pytest`」时给出 1 条 WARNING，具名 `.rddf/commit-gate.json`。
- [ ] **AC-6**：既有 pytest / go / cargo 三类推导行为**逐字不变**（现有 bats / pytest 用例全绿）。
- [ ] **AC-7**：**schema 对齐断言**：生成器输出的顶层键集合 ⊆ {`verify_commands`, `timeout_ms`}；源码/单测断言不存在 `version` / `project_type` / `notes` 三个键。
- [ ] **AC-8**：AC-5 的 WARNING 文案指出的建议命令**在仓内真实可执行**（不得给出仓内不存在的路径）。

## Capabilities

- **新增**：commit-gate 生成器的 CMake/ctest 候选 + 显式超时参数。
- **新增**：doctor 的「声明形态与仓内实际入口不匹配」检出面。
- **恢复**：CMake/ctest 形态的 spoke 仓**第一次**能由通用生成器得到可用声明（此前只有「误捕」或「拒绝」两条路）。

## Impact

- **正面**：CMake 仓获得「生成器可用」的入口；doctor 能拦住「声明在、门禁无效」这一静默缺口；输出字段与治理仓 schema 钉死，消除「静默忽略字段」风险。
- **负面 / 风险**：候选表变大 ⇒ 「推导出的声明不可用」的面变多（AC-2/AC-5 就是为此设的牙）；ctest 的 `--test-dir` 约定若无统一口径，各仓声明形态会分叉。
- **依赖关系**：本条**不依赖**治理仓任何改动 ⇒ 可独立实施；反之治理仓若后续给 `CommitGateDeclaration` 加字段，本条的 AC-7 需同步放宽（单向耦合：本条 → 治理仓方向无依赖）。
- **跨仓说明**：本条改的是 rdd-workflow 仓（通用件）；使用方仓只需重跑 `rddf commit-gate init` 即可受益，**不需要在本仓改代码**。
