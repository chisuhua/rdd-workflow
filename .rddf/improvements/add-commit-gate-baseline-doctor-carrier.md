---
优先级: P1
来源: 2026-12-01 拆自 `add-commit-gate-baseline-known-failures`（该稿已在治理仓交付，本稿只承载使用方仓侧的残留）
阶段: phase-3
分类: quality-gate
类型: improvement
状态: 已拒绝（2026-12-01 · 前置件在治理仓侧缺失 —— 载体提取器只覆盖 `bun test` / `format.sh --check`，用 pytest/go/cargo/npm/bats 的仓恒 SKIP ⇒ AC2 不可达；且载体须在声明所在仓 git-tracked ⇒ 无法随 skill 分发。球踢回治理仓侧）
主题: 流程定制层
---

**优先级**: P1 | **来源**: 拆自 `add-commit-gate-baseline-known-failures`（2026-12-01） | **阶段**: phase-3 | **分类**: quality-gate | **类型**: improvement

**主题**: 流程定制层

> 主题取自 `.rddf/roadmap.md` 的 `## Phase Skeleton`（phase-3 / 流程定制层）。
> 本稿的具体议题 = 使用方仓的 commit-gate baseline 巡检载体（spoke side inspection carrier）。

## ⛔ 2026-12-01 拒绝：前置件在治理仓侧缺失

**本稿不实施。** 事实依据（全部实测，见下方「架构依据」）：

| # | 事实 | 后果 |
|---|---|---|
| 1 | 治理仓载体的 `extractorFor()` **只认 2 种命令形态**：`bun test`（`(fail) <name>` 行）与 `format.sh --check`（待格式化文件） | 用 `pytest` / `go test` / `cargo test` / `npm test` / `bats` / 自定义 `test.sh` 的仓 **全部无提取器 ⇒ 恒 SKIP** ⇒ **AC2「载体产出 PASS/RED/SKIP 且可判」对绝大多数仓根本不可达** |
| 2 | `inspectionUsable()` 用 `isTracked(workRoot, insp.carrier)` 判载体 ⇒ 载体必须在**声明所在仓** git-tracked、非 symlink | 「随 skill 分发」不成立（`~/.agents/skills/` 不在仓内）⇒ 每个使用方仓都得自备一份 |
| 3 | 治理仓**自己没配** `inspection` / `known_failures`（其声明只有 `verify_commands` + `timeout_ms`） | 该机制**从未被真实使用过** ⇒ 无参照实现可移植 |
| 4 | 本仓 `.rddf/commit-gate.json` 无 `known_failures`，门禁全绿 | 本仓**不需要** baseline |

**结论**：让机制可用的**前置件（通用提取器）在治理仓侧缺失**。本仓做载体无法让它可用 ——
本稿是一个「前置条件不在本仓」的错位交付物，**不是想法错了，是不可交付**。

**去向**：把「载体提取器通用化（至少覆盖 pytest / bats）」作为**治理仓侧**议题推进。
治理仓补齐提取器后，本稿可重开（届时 AC2 才可达）。

**保留全文的理由**：下方 4 条裁决 + 硬约束分析（治理仓载体的实际行为、`isTracked`/`isSymlink`
实现、治理仓自己没配）是实测挖出来的资产，删掉会让后来者重踩一遍。

## Why

治理仓已交付 commit-gate 的 baseline 机制，但**只对治理仓自己有效** ——
每个要用的使用方仓都必须自带一份巡检载体，而治理仓那份不随 skill 分发
⇒ **当前没有任何仓能用上这个机制**。

一个有存量红的仓因此仍然只能不声明门禁 ⇒ 门禁在有历史债的仓里等于不存在（且无痕迹）。

## What Changes

交付一份**使用方仓可自带的巡检载体**，使其满足治理仓插件的三条硬约束，
并让「baseline ⊆ 当前实际失败集合」在 spoke 侧可判。

⚠ **先裁决再实现**：命名撞车（治理仓 `known_failures` = 声明字段 / 本仓 `KNOWN_FAILURES.txt`
= bats 测试名基线）已是事实；再引入第三套同名不同义会把误用面从 2 变 3
⇒ 命名 / 清单格式复用 / 落地形态 / 与治理仓那份的关系，四个裁决必须在 design 阶段落纸。

## 架构依据

治理仓已交付 commit-gate 的 baseline 机制（`ADR-commit-verification-gate` SU 2026-11-27（D10）Accepted；
实现 `openspec/changes/archive/2026-11-28-commit-gate-baseline-known-failures/`，AC1–AC9 全过）。

**但该实现只对治理仓自己有效**（2026-12-01 实测）：

- 判定逻辑在治理仓 `plugins/commit-gate.ts`（`evaluateCommitGate` + `matchKnownFailure`）
  ⇒ 任何仓的 `.rddf/commit-gate.json` 都会被它读 —— 这部分**跨仓可用**；
- **巡检载体**（D10②）则**必须住在声明所在仓**：
  - `scripts/commit-gate-baseline-doctor.ts` 读 `process.cwd()` 下的 `.rddf/commit-gate.json`；
  - ADR D10② / 插件 `inspectionUsable()` 要求 `inspection.carrier` 在**声明所在仓** git-tracked
    （`git ls-files` 命中 + 非 symlink），否则 `known_failures` **字段整体无效** ⇒ 退回硬门。

⇒ 一个使用方仓（如实测的 CppTLM：存量 5 个文件待格式化）要真正用上 baseline 机制，
**必须自带一份巡检载体**。治理仓那份不随 skill 分发 ⇒ **当前无仓可用**。

本仓自己**不需要** baseline（`.rddf/commit-gate.json` 只有 `verify_commands`，无 `known_failures`；
门禁当前 `./test.sh --gates` + `--quick` 全绿）⇒ 本稿交付的是**给使用方仓用的载体**，
不是给本仓用。

### ⚠ 必须先裁决：命名撞车（同名不同义）

| 位置 | 语义 | 形态 |
|---|---|---|
| 治理仓 `commit-gate.json::known_failures` | **commit-gate 声明字段**：某条验证命令的**已知失败豁免** | `{command, match:{pattern}}` |
| 本仓 `tests/KNOWN_FAILURES.txt` | **bats 测试名基线**：已知失败的**测试用例**清单 | 每行一个测试名 + `# reason`（`report_regression.sh` 对比） |
| 本仓 `add-known-failures-baseline.md` | 上一行那套机制的 improvement 稿 | — |

拆自稿的 metis 段早已警告「同名不同义必被误用」，而治理仓的实现**恰好用了 `known_failures` 这个名字**
⇒ 撞车已从「风险」变成「事实」。若本稿再引入一个叫 `known_failures` 的第三套语义，误用面会从 2 变 3。

**裁决项（design 阶段必答）**：
1. 载体里的「已知失败」叫什么 —— 与治理仓 `known_failures`（声明字段）**同名不同义**，是否改名 / 加限定词；
2. 载体是否**复用**本仓既有的 `tests/KNOWN_FAILURES.txt` 形态（禁发明第二套清单格式），
   还是另立格式（spoke 仓未必有 bats 测试名可列）；
3. 载体落在**skill 内**（随 rdd-workflow 分发到各仓）还是**各仓自备**（仓库模板 / 初始化脚本生成）；
4. 与治理仓那份 `commit-gate-baseline-doctor.ts` 的**关系**：移植 / 改写 / 只留协议不落实现。

## 范围

**In Scope**（design 阶段先答完上列 4 个裁决，再定实现形态）：

- **给出使用方仓的巡检载体**，使其满足治理仓插件的硬约束：
  - 载体在**声明所在仓** git-tracked、非 symlink；
  - `inspection.command` 是 `verify_commands` 的**独立条目**（逐字相等，不与其他条目共享输出）；
  - 载体能产出治理仓那份脚本同形态的结论（`PASS` / `RED` / `SKIP` + 退出码），
    使 `known_failures` 的「baseline ⊆ 当前实际失败集合」在 spoke 侧可判；
- **落地形态**：随 rdd-workflow 分发（skill 内）或各仓自备（模板 / init 生成）—— 裁决后定；
- **命名裁决落地**：本载体内的「已知失败」命名与治理仓 `known_failures` 的关系写进 AC，
  且**文档中必须有一处显式区分**（避免第三个同名不同义）；
- 判据：本仓的 doctor 面（`rddf doctor --category commit-gate`）或一条新的机械判据，
  能报出「声明含 `known_failures` 但载体缺失 / 不合规」。

**Out of Scope**：

- 不改治理仓的 `plugins/commit-gate.ts` / `lib/commit-gate.ts` / ADR（**判据语义已 Accepted**，
  改动属 `design_drift` ⇒ 须 architect + SU）；
- 不改本仓的 `.rddf/commit-gate.json`（本仓门禁全绿，**不需要** baseline）；
- 不改 `tests/KNOWN_FAILURES.txt` 的既有语义与 `report_regression.sh` 的对比机制
  （那是 bats 测试名基线，与本稿的载体是两个概念 —— 但**命名必须显式区分**）；
- 不替任何使用方仓登记 `known_failures`（人工登记，见治理仓 ADR D10①）；
- 不实现「自动生成 baseline」。

## 关键场景

1. 一个使用方仓声明 `known_failures` + 自带载体 ⇒ 治理仓插件放行命中项；
   载体的巡检命令报 `PASS`（baseline 仍对应真实失败）；
2. 载体缺失 / 未 tracked / 是 symlink ⇒ 插件按 ADR D10② **字段整体无效** ⇒ 退回硬门
   （**不静默放行**）—— 本稿的判据须能提前报出这个形态；
3. baseline 里某条**已不再失败** ⇒ 载体报 `RED`（可清理提示），治理仓插件按 D10① 放行但留痕；
4. 载体读不到失败标识（无法提取）⇒ 报 `SKIP`（判定不可得），**不当作通过**；
5. 本仓自身的 `doctor` 面对一份「声明含 `known_failures` 但无合规载体」的仓 ⇒ 报出。

## 技术约束

- 载体必须**在本仓（spoke 侧）可测** ⇒ 判据落在本仓的 doctor / 测试面，不依赖治理仓 CI；
- 载体形态须与治理仓 `commit-gate-baseline-doctor.ts` 的结论形态对齐
  （`PASS` / `RED` / `SKIP` + 退出码 + 「无法提取 ⇒ 不参与比对」的显式分支），
  否则 spoke 侧说「通过」而治理仓侧说「不可判定」⇒ 两边结论打架；
- 不得引入第三套「已知失败清单」格式 —— 要么复用 `KNOWN_FAILURES.txt` 形态，
  要么在文档中显式声明「本载体用 X 格式，与 `KNOWN_FAILURES.txt` 的 Y 格式不同」；
- 命名裁决须落到**可机判**处（判据能报出同名不同义的误用），不只写在文档里。

## 验收标准

- [ ] **AC1（裁决落纸）** 四个裁决（命名 / 清单格式复用 / 落地形态 / 与治理仓那份的关系）
      各有明确结论与理由，且**命名结论**与治理仓 `known_failures` 的关系被写明。
- [ ] **AC2（载体可判）** 本仓内可跑的一份载体：给定「声明含 `known_failures`」的 fixture ⇒
      产出治理仓同形态结论（`PASS` / `RED` / `SKIP`）+ 退出码；
      基线项不再失败 ⇒ `RED`；无法提取标识 ⇒ `SKIP`（**不是** `PASS`）。
- [ ] **AC3（硬约束对齐）** 载体形态满足治理仓插件的三条硬约束
      （声明所在仓 git-tracked / 非 symlink / `inspection.command` 是独立条目）——
      判据能报出「载体缺失」与「载体不合规」两种形态。
- [ ] **AC4（判据防复发）** 本仓 doctor 面（或等价机械判据）能报出
      「声明含 `known_failures` 但载体缺失 / 不合规」⇒ 用一条会红的用例钉住。
- [ ] **AC5（命名不混淆）** 文档中有一处显式区分本载体与治理仓 `known_failures`、
      与本仓 `KNOWN_FAILURES.txt` 的三者语义；判据能报出「第三套同名不同义」的写法。
- [ ] **AC6（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）。

## Acceptance

> 与上方 `## 验收标准` 同内容（`add-improve` 的 7 段结构要求 `## Acceptance` 一段）。
> 生成器优先取 `验收标准` ⇒ 上面那份是**生效版本**，本段仅为满足结构校验器。

- [ ] **AC1（裁决落纸）** 四个裁决各有明确结论与理由，命名结论与治理仓 `known_failures` 的关系被写明。
- [ ] **AC2（载体可判）** 载体产出 `PASS` / `RED` / `SKIP` + 退出码；无法提取标识 ⇒ `SKIP`（不是 `PASS`）。
- [ ] **AC3（硬约束对齐）** 载体满足 git-tracked / 非 symlink / 独立条目三条硬约束，判据能报出违规形态。
- [ ] **AC4（判据防复发）** doctor 面能报出「声明含 `known_failures` 但载体缺失 / 不合规」。
- [ ] **AC5（命名不混淆）** 文档显式区分三套语义；判据能报出第三套同名不同义。
- [ ] **AC6（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）。

## Capabilities

- MUST: 使用方仓能自带一份满足治理仓硬约束的巡检载体，使 `known_failures` 在 spoke 侧真正可用。
- MUST: 载体结论形态与治理仓对齐（`PASS` / `RED` / `SKIP` + 退出码），两边不打架。
- MUST NOT: 引入第三套「已知失败」语义而不显式区分（同名不同义必须可机判地被发现）。
- MUST NOT: 改治理仓的判据语义（已 Accepted ⇒ 改动属 design_drift）。

## Impact

| 面 | 影响 |
|---|---|
| 治理仓 `plugins/commit-gate.ts` / ADR | **不改**（判据语义已 Accepted） |
| 本仓 skill 分发物（若裁决为「随 skill 分发」） | 新增载体 + 文档 |
| 本仓 doctor 面 | 新增「载体缺失 / 不合规」检测面 |
| 本仓 `tests/KNOWN_FAILURES.txt` / `report_regression.sh` | **不改语义**；仅要求命名显式区分 |
| 使用方仓（如 CppTLM） | 获得可用的 baseline 机制（人工登记 `known_failures`） |
