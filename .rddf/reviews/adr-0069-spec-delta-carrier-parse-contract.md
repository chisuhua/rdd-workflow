# ADR-0069 审稿报告 —— spec-delta 语义要求载体解析契约

> 对象：`docs/adr/ADR-0069-spec-delta-carrier-parse-contract.md`
> 改进提案：`.rddf/improvements/fix-delta-carrier-semantic-parse.md`
> 审查链：metis 1 轮（improvement）→ oracle 第 1 轮（REJECT，9 finding）→ 修订 → oracle 第 2 轮（REJECT，仅 oracle-2 残留）→ 修订 → oracle 第 3 轮（短复审，APPROVE/mergeable）
> 预算：improvement 级 metis 1/1；architect oracle 1 轮 + 复审（收敛性短复审，只验闭合）
> 角色：general（本会话无 role 分区 ⇒ 门控按 general）；审查者均为只读 subagent，无降级
> 日期：2026-12-25

## 一、意图检查点处置

| 情形判定 | 处置 |
|---|---|
| 意图是否明确且无 ≥2 种合理解读 | **是**。意图 = 消除 CppHDL 实测的 `**语义要求**` 载体解析缺陷族（静默丢条目 / 误导报错 / 发现太晚）；用户原文给出了「起草 → oracle+metis 审查 → 立项实施」的路径 |
| 是否需要问用户 | 否 —— 范围边界由用户首条消息（「检查同类错误 + 给改进建议」）与 ADR/improvement 的事实基础决定，无真·隐藏意图 |
| 审查域声明 | `审查域: 其他审查`（rdd-workflow 项目根，非 `~/.config/opencode` 治理仓）⇒ 判定行词表用 `判定:` |

## 二、metis 1 轮（improvement，`ses_d5408dcfdffeXyFQM1Gw1G4dUa`）

metis 给出 27 条 finding（隐藏意图 3 / 歧义 7 / AI slop 3 / 缺失 AC 8 / 边界 6）。
全部逐条处置，见 improvement 的「metis 结论」表。关键采纳：
- 存量清点纠正为 **3 份 improvement / 4 条 6 段 chunk**（非 4 份）；
- 报错补行号 + 片段 + 修复指引；
- 三态措辞定死（空值头行 / 全空 chunk）；
- `test_doctor_improvement_delta_carrier.py::test_legal_values_are_silent` 冲突入范围；
- AC-5 grep 收窄生产代码；AC-6 改 `--full --regression`；corpus snapshot 刷新入 Impact；
- planner role block sha256 锁 ⇒ planner 指针写在 role block 之外。

## 三、oracle 第 1 轮（`ses_d5408dceeffeO3iPsSonHrWanN`）

**判定行原文**：`判定: REJECT`（修复方向正确，但存在空字段 delta 的契约空洞、未裁决的报错状态、互相矛盾的验收条件）。

9 条 finding + 处置：

| # | finding | 处置 |
|---|---|---|
| oracle-1 | 「恰好 5 段」漏「5 段均非空」 | 采纳：D2 改「恰好 5 段且 5 段均非空」+ `empty_field` reason |
| oracle-2 | 三态结果结构承载不足 | 采纳：`SemanticRequirementsResult(...)`（见第 4 节补齐） |
| oracle-3 | 收集头行未定义围栏作用域 | 采纳：fenced code block 内忽略 + 续行不解析 |
| oracle-4 | 活规范 THEN 也错（非仅归档） | 采纳：3 份活规范另案登记 `fix-live-spec-truncated-then-residue` |
| oracle-5 | AC-5 自相矛盾（迁 delta 头行 vs 行为不变） | 采纳：不迁移 `**delta**` 解析；AC-5 收窄 |
| oracle-6 | 活规范须经 MODIFIED delta 更新，改善无 `**delta**` | 采纳：补 `**delta**: modified spec-delta-generator-fidelity` + `**语义要求**` |
| oracle-7 | doctor CRITICAL 恰当；invalid 应短路 | 采纳：D5/AC-4 写明短路在前 |
| oracle-8 | improvement 创建归 `add-improve` 不归 planner | 采纳：`add-improve` 加条件式指引 + planner 仅指针 |
| oracle-9 | 措辞 / 归因（「实际 M 段」、精确前缀、ADR-0025 D6 不背 YAML 理由） | 采纳 |

## 四、oracle 第 2 轮（复审，只验闭合）

**判定行原文**：`判定: REJECT` —— 仅 oracle-2 未闭合；其余 8 项已闭合。

- oracle-2 残留：`problems` 非空 ⇒ `requirements=[]` 丢掉了「是否存在非空 chunk」的状态 ⇒
  「合法 chunk + 空值头行」与「仅 `;;` 头行 + 空值头行」无法区分。
- oracle 给出规格：加 `nonempty_chunk_count`（合法性检查前计数）+ 固定优先级；
  补齐行号来源（`header_lines`）与 `Problem.field_index` / `empty_header.index=None`。

## 五、oracle 第 3 轮（短复审，只验 oracle-2）

**判定行原文**：`判定: APPROVE` —— oracle-2 闭合，可转为 **mergeable**
（不代表实现及测试已完成）。

修订：D3 返回 `SemanticRequirementsResult(requirements, problems, header_count, nonempty_chunk_count, header_lines)`；
判定优先级固定 ① `header_count==0` → ② `nonempty_chunk_count==0` → ③ `problems` 非空 → ④ 消费；
D2 Problem 加 `field_index`（`empty_field` 时 0..4），`empty_header.index=None`；
V-3 / AC-3 加两条判别性 fixture。

## 六、备注

- 未调用 critic（用户指定审查者 = oracle + metis）。
- 已落盘修订：ADR-0069（状态 → 已采纳）、improvement（含 reviewer 处置表）、已登记：fix-live-spec-truncated-then-residue。
