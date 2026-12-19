---
优先级: P3
来源: 2026-12-17 OpenCode 会话调用史复盘（rdd-workflow 调用链）—— phase2_5_review 非交互场景需手工 pipe
阶段: phase-2
分类: ux
类型: fix
状态: "✅ **已实施**（2026-12-18，commit ca31daaa；未走 openspec 归档流程）"
主题: 阶段步骤化执行
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**优先级**: P3 | **来源**: 2026-12-17 OpenCode 会话调用史复盘 | **阶段**: phase-2 | **分类**: ux | **类型**: fix

**主题**: 阶段步骤化执行

## metis 结论（2026-12-18 · 1 轮，批量覆盖 fix-iteration-tasks-snapshot-midflow + 本提案）

| 检查面 | 结论 | 处理 |
|---|---|---|
| 非交互语义自相矛盾 | In Scope 写“报错提示**或受控兜底**”，What Changes 又提“环境变量兜底”，Acceptance 却只接受“快速失败非 0”。未收敛。 | **已补齐**：收敛为单一语义——保留管道 stdin；仅在 `read` 读不到输入/EOF 时快速失败并提示；不加 env 兜底。 |
| “非交互”定义缺失 | 未定义是 `[ ! -t 0 ]` 一律拒绝还是仅 EOF 时报错。前者会砍掉现有管道用法，也封死 2/3/4 自动化路径。 | **已补齐**：保留管道输入（`printf 'N\n' | ...` 仍可用）；非 TTY 时不打印交互 prompt，直接 `read` 一行；read 失败（EOF）才报错退出 2。 |
| 退出码未定 | 现有码表：2=用法/非法选择，5=revise/abandon。草稿只写“非 0”。 | **已补齐**：EOF/无输入固定退出 2（不撞 5）。 |
| 失败路径副作用未约束 | 未写失败时是否写 `review_status`/handoff。 | **已补齐**：失败时不写 `.rddf/state/builder/<change>.json` 的 `review_status`（在 read 失败分支直接 exit 2，早于 python 写 handoff）。 |
| 现有测试兼容风险 | `tests/integration/test_phase25_shows_implementation_state.bats` 用 `< /dev/null` 运行并断言输出含“实现状态”；当前 EOF 在 read 处因 `set -e` 退出 1。 | **已补齐**：要求“实现状态”输出仍在失败提示之前（现有顺序已满足）；该 bats 用例不检查退出码，改为显式 exit 2 不破坏其输出断言；在测试矩阵中列为回归。 |
| AC 结构问题 | 同时存在 `## Acceptance` 与 `## 验收标准`；生成器会优先取 `验收标准` 且静默丢弃 `Acceptance`。 | **已补齐**：合并为单一 `## Acceptance`，编号 AC-1..AC-5。 |
| 范围边界 | `phase0_approval.sh:236,262` 也有 `read -r -p`；未声明不改。 | **已补齐**：Out of Scope 明写仅改 `phase2_5_review.sh`。 |
| 边界缺口 | EOF、fd 已关闭、非 TTY 但已 pipe 数据、非 TTY 管道开着无数据（会死等）、TTY 下 Ctrl-D、空行/空白/`\r`、未知参数静默忽略。 | **已补齐**：测试矩阵覆盖 EOF/管道 1-4/空行/非法/缺 change 名/--auto-approve；“管道开着无数据”列为已知限制（不新增 timeout，避免行为魔数）。 |

**planner 复审结论（2026-12-18）**：**批准进入 rdd-builder P0**（见文末“复审结论”）。

## 架构依据

`skills/rdd-builder/scripts/phase2_5_review.sh` 在无 `--auto-approve` 时通过 `read -r -p "Choose [1-4]: " choice` 读取 stdin；在非交互执行（CI/agent shell、stdin 为 `/dev/null`）下 `read` 遇 EOF 返回非 0，脚本在 `set -euo pipefail` 下直接退出（当前实测 exit 1），且无可操作提示。脚本已支持 `--auto-approve`（固定 choice=1/merge），也支持管道输入（`printf '1\n' | ...`）。

现有兼容约束：`tests/integration/test_phase25_shows_implementation_state.bats` 以 `< /dev/null` 运行并断言输出含“实现状态/不一致/以 tasks 为准”，不检查退出码；因此“实现状态”输出必须保持在 read 失败之前。

## 范围

### In Scope
- 仅修改 `skills/rdd-builder/scripts/phase2_5_review.sh`：对 read 失败（EOF/无输入）给出明确 stderr 提示并 `exit 2`。
- 保留管道 stdin（非 TTY 时可读一行）与 `--auto-approve` 行为不变。
- 补非交互 EOF/管道路径测试；同步更新受影响的调用示例（如有必要，仅 `docs/architecture/v4-pipeline-data-flow.md` P2.5 示例）。

### Out of Scope
- 不改变 4 选项语义、review_status 写入契约、exit 0/5 的既有含义。
- 不移除人工交互模式。
- 不新增环境变量兜底（避免与 `--auto-approve`/HARD pause 冲突）。
- 不处理 `phase0_approval.sh:236,262` 等其它脚本的同类 `read`（另案）。
- 不为“管道开着但永不写入数据”新增超时（保持现状，避免行为魔数）。

## Why

非交互执行是 agent/自动化常见场景；当前 EOF 失败无提示，调用方只能靠猜测或手工 pipe。给出可操作提示可减少卡点，同时不破坏现有管道用法与 HARD pause 语义。

## What Changes

- 在 `phase2_5_review.sh` 中将 read 包装为显式失败分支：
  - `--auto-approve`：保持 `choice="1"`。
  - TTY：保持 `read -r -p "Choose [1-4]: " choice`。
  - 非 TTY：`IFS= read -r choice`（不依赖 prompt）；若失败（EOF/无输入），向 stderr 输出明确提示（含 `--auto-approve` 与 `printf '1|2|3|4\n' | ...` 示例）并 `exit 2`；该分支位于写 handoff 的 python 块之前，因此不写 `review_status`。
- 保持“实现状态”打印在选择逻辑之前（现有顺序不变）。
- 补测试覆盖 EOF、管道选择、非法输入与 auto-approve。

## Acceptance

- [ ] AC-1（EOF 快速失败+提示）: 在无 TTY 且 stdin 为 EOF（如 `< /dev/null`）且无 `--auto-approve` 时，`skills/rdd-builder/scripts/phase2_5_review.sh <change>` 退出码为 `2`；stderr/stdout 可见提示包含 `--auto-approve`；输出仍包含“实现状态：tasks”；不写入/不更新 `.rddf/state/builder/<change>.json` 的 `review_status`。
- [ ] AC-2（管道输入保留）: 非 TTY 下 `printf '1\n' | ...`、`'2\n'`、`'3\n'`、`'4\n'` 分别得到 `review_status=merge/revise/abandon/archive` 与既有退出码 `0/5/5/0`。
- [ ] AC-3（auto-approve 不变）: `--auto-approve` 下不读取 stdin，得到 merge/退出 0（含 stdin 为 /dev/null 的情况）。
- [ ] AC-4（非法/空输入）: 管道输入空行或非法值（如 `x`）时退出码 `2`，并给出可诊断提示；缺少 change 名仍按现有行为退出 `2`。
- [ ] AC-5（回归）: `tests/integration/test_phase25_shows_implementation_state.bats` 通过（其 `< /dev/null` 场景仍能看到“实现状态/不一致/以 tasks 为准”）；新增测试覆盖 AC-1~AC-4。

## Capabilities

- `builder-review-noninteractive`: phase2.5 review 在非交互环境行为可诊断、可控，且保留管道选择与 auto-approve。

## Impact

- 正面：减少 agent 自动化卡点；失败可行动。
- 风险：EOF 场景退出码从当前隐式 `1`（set -e 触发）变为显式 `2`；依赖隐式失败码的调用方需适配（测试矩阵已覆盖）。不影响管道输入用户。
- 兼容：保留 `--auto-approve`、保留管道 `1-4`、保留 TTY 交互。

## 复审结论（planner，2026-12-18）

- **批准进入 rdd-builder P0**（本 improvement 草稿已补齐到可立项）。
- 批准依据：问题可复现、改动面单一（单脚本 + 测试 + 可选文档示例）、非交互语义已收敛（保留管道，EOF 快速失败）、退出码/副作用/兼容性约束明确。
- 仍需在实施时遵守：不加 env 兜底；不触碰 phase0_approval；“实现状态”输出保持在失败提示前；补 AC-1~AC-5 对应测试。
- 本次审查未创建 openspec change / 未改代码；批准后的立项按 `rdd-builder` P0 流程执行。
