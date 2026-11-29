---
优先级: P2
来源: 2026-11-29 change `fix-worktree-root-resolver-contract` 实施期实测 —— `role-gate` 对两次**合法**的 edit 调用报「无法从 edit 的参数解析目标路径」⇒ fail-closed 拒绝写盘
阶段: phase-3
分类: quality-gate
类型: fix
状态: 待审查
主题: role-gate 从 edit 参数解析目标路径失败即 fail-closed 拒绝 —— 长 oldString/newString 时误拒合法写盘，报错文案还误指「工具契约变更」
---

**优先级**: P2 | **来源**: 实施期实测（2 次） | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: role-gate 解析目标路径失败即 fail-closed 拒绝 —— 长 oldString/newString 时误拒合法写盘，报错文案还误指「工具契约变更」

## 架构依据

`~/.config/opencode/plugins/role-gate.ts` 的 `execute.before` 钩子对 `edit` / `write` 两个工具做门控：

```ts
const filePath = extractWriteTarget(input)
if (!filePath) {
  throw new Error(`role-gate: 无法从 ${tool} 的参数解析目标路径（工具契约变更？）⇒ 拒绝写类调用（fail-closed）`)
}
```

`extractWriteTarget`（`lib/role-policy.ts:369-377`）只在 `input` 是**对象**且含 `path` / `filePath` / `file_path`
之一（值为非空字符串）时返回路径；否则返回 `null` ⇒ 触发上面那条 fail-closed 拒绝。

**实测（2026-11-29，change `fix-worktree-root-resolver-contract` 实施期）**：两次 `edit` 调用被拒，
报错文案正是上面那句。两次的共同点与差异：

| # | 调用 | 结果 |
|---|---|---|
| 1 | `edit` ADR-0033，oldString 含**全角括号 + 引号**的整段散文 | ❌ 被拒 |
| 2 | `edit` bats fixture，oldString 含 `**delta**` / `|` / 换行的多行块 | ❌ 被拒 |

**同一次调用把 oldString/newString 拆短后立刻成功**（路径不变、内容不变）⇒ 拒绝**与路径无关**，
与「参数体大小/形态」相关。

⇒ 两种可能机制（**本 improvement 不预设结论，需实测定位**）：
- (a) 宿主在参数体较大时以**非对象**形态投递 `event.input`（如字符串化）⇒ `typeof input !== "object"`
  ⇒ `extractWriteTarget` 直接返回 `null`；
- (b) 宿主在参数体较大时**截断**了 `input`，导致 `path` 键丢失。

无论哪种，现状有两个问题：
1. **合法写盘被误拒**（有 workaround：拆短，但 agent 不知道该拆，会反复重试）；
2. **报错文案误导**：写「工具契约变更？」，而实际更可能是参数体形态 ⇒ agent 会去查工具契约，方向完全错。

## 范围

**In Scope**：

- 定位真实机制并给出证据（可复现的最小用例：同一路径 + 长/短 oldString 对比）；
- 让 `extractWriteTarget` 对**可恢复的形态**（字符串化 JSON / 截断）有确定的降级口径，
  或让 role-gate 在解析失败时**区分两种原因**并给出不同的文案；
- 报错文案改为可行动（例如「未能从工具参数取到目标路径（input 形态 = <类型>，参数体 <N> 字节）；
  请拆小参数后重试」），**不得**再默认归因「工具契约变更」；
- ⚠️ **不得**因此把门控改成 fail-open（身份不可判定仍须拒绝）—— 只放宽**参数形态**这一层。

**Out of Scope**：

- 不改写集判定逻辑（`decideWrite`）、不改角色矩阵、不改治理面清单；
- 不改 `write` 工具路径（本次两次失败都发生在 `edit`；`write` 是否同样受影响需实测）。

## 验收标准

- [ ] **AC1（红→绿）** 复现用例：同一路径 + 长 oldString 的 `edit` ⇒ 修复前被 role-gate 拒绝、修复后放行；
- [ ] **AC2（不是 fail-open）** input 缺 `path` 键 ⇒ 仍然 fail-closed 拒绝（身份不可判定不放行）；
- [ ] **AC3（文案可行动）** 拒绝文案含实测形态信息（input 类型 / 参数体大小 / 下一步），
      且**不再**把「工具契约变更」当作默认归因；
- [ ] **AC4（门）** `./test.sh --gates` 全绿；治理面改动按 §审查配对 走 **oracle → critic**（机制面属治理面）。

## Capabilities

- MUST: 门控对**合法**写盘不误拒（参数体大小/形态不应改变判定结果）。
- MUST: 身份不可判定时仍 fail-closed（本次只放宽参数形态层）。
- MUST NOT: 用「写盘一律放行」换「不误拒」。

## 归属提示（重要）

修复面是 `~/.config/opencode/plugins/**` + `~/.config/opencode/lib/**` ⇒ **治理面 / 机制面**
⇒ 按角色矩阵**不由 builder 直接编辑**（改机制代码属 architect 产出面，且 `lib/**` 的任何改动都进
oracle → critic 必审通道）。本稿只做登记与取证线索；**实施需 architect**。

## Impact

| 面 | 影响 |
|---|---|
| `~/.config/opencode/lib/role-policy.ts::extractWriteTarget` | 参数解析 |
| `~/.config/opencode/plugins/role-gate.ts`（拒绝分支 + 文案） | fail-closed 的触发条件与报错 |
| 所有用 `edit` 改长文本的会话 | 误拒（本次 2 次） |
