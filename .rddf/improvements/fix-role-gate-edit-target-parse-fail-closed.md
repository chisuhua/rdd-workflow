---
优先级: P2
来源: 2026-11-29 change fix-worktree-root-resolver-contract 实施期实测 —— 现象（role-gate 拒绝两次**合法**的 edit 调用）属实；但本稿的根因假设（长 oldString/newString）已于 2026-11-30 被现场数据证伪，权威根因与修法见 ~/.config/opencode/.rddf/improvements/role-gate-edit-tool-contract-drift.md
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已取代（superseded by ~/.config/opencode/.rddf/improvements/role-gate-edit-tool-contract-drift.md）
主题: 【已取代】role-gate 误拒合法写盘的真正根因 = 宿主 tool-input-repair 按 additionalProperties=false 删除路径别名键（与参数体大小/字符无关）—— 权威提案见 ~/.config/opencode/.rddf/improvements/role-gate-edit-tool-contract-drift.md
---

> ## ⚠️ 本提案已被取代（2026-11-30）—— **请勿按本稿实施**
>
> **权威提案**：`~/.config/opencode/.rddf/improvements/role-gate-edit-tool-contract-drift.md`
> （治理仓 `~/.config/opencode`，状态 `待审查`；该稿已按下方更正后的根因重写，并经 metis 1 轮审稿）。
>
> **现象仍成立**：2026-11-29 两次 `edit` 调用确实被 `role-gate` fail-closed 拒绝 —— 现场记录见
> `~/.local/share/opencode/opencode.db` 的 `session_part`（`ses_dddc01d58ffedeJD3UYYfyHuRW`，
> 2026-11-29 01:20:49 / 01:53:08）。
>
> **但本稿的根因假设已被证伪**：
> - ❌「长 `oldString`/`newString` 时误拒」—— 现场 payload 仅 ~250–300 字节；本轮实测
>   短文本 / 全角括号引号 / `**`+多行 / **≈2.7KB 大参数体** 四种 `edit` **全部放行**。
> - ❌「与路径无关」—— 恰恰**与路径键拼写强相关**：失败调用的 `input` 键是 `file_path`
>   （另有 `filePath`、`file`），成功调用一律是 `path`。
>
> **真正的根因（权威稿已确证到机制级）**：宿主的 `edit`/`write` input JSON Schema 是
> `additionalProperties: false`，而核心插件 `tool-input-repair` 挂在**同一个** `execute.before`、
> 注册早于本仓用户插件，会 `delete` 掉**未声明的键** ⇒ 别名键在到达门控前已被删除 ⇒
> `extractWriteTarget` 取不到路径 ⇒ fail-closed；报错文案把原因误归「工具契约变更」。
>
> **因此本稿的「In Scope」「验收标准」全部按错误根因写成**（例如「长参数体导致」、
> 「让 `extractWriteTarget` 对可恢复形态降级」），**照此实施会走偏**。
> 另注：**扩充路径键词表不是修法**（键在门控之前已被删除；且键词表是开集）。

**优先级**: P2 | **来源**: 实施期实测（2 次） | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix
> **状态**: 已取代（2026-11-30）—— 权威提案见 `~/.config/opencode/.rddf/improvements/role-gate-edit-tool-contract-drift.md`

**主题**: role-gate 解析目标路径失败即 fail-closed 拒绝 —— ~~长 oldString/newString 时误拒合法写盘~~ **（根因已更正：见上方取代说明）**

> ⛔ **以下全部内容基于「长 `oldString`/`newString` 导致误拒」这一已被证伪的假设**，保留仅供考古
> （现场记录与现象描述仍属实）。**实施请看权威提案**：
> `~/.config/opencode/.rddf/improvements/role-gate-edit-tool-contract-drift.md`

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
