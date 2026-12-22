---
name: rdd-verifier
description: |
  Stage 4 of v4 architecture (rdd-arch → rdd-planner → rdd-builder → rdd-verifier).
  AC verification + bounded retry loop (max 3 per ADR-0034).

  Invoke when canonical preconditions hold:
    1. rdd-builder P3 archive_gate_check triggered
    2. OpenSpec change has `## Acceptance` checkboxes to verify

  Default: self-contained LLM verification per ADR-0045 (executing AI agent IS the LLM).

  Boundary ownership: see role.boundaries.owns / not_owns.
license: MIT
compatibility: requires openspec CLI v1.3.1+, Python 3.11+, git 2.25+. No external LLM provider env vars needed — the executing AI agent IS the LLM.
metadata:
  author: rdd-workflow
  version: "2.0"
  evolved-from: "rdd-verifier skill v1.0 (2026-08-26); self-contained LLM verification per deprecate-ac-verifier"
  user-invocable: true
  deprecated-relation:
    replaces: "skills/ac-verifier/SKILL.md"
    replacement: "This skill — ac-verifier was fully removed 2026-09-07 (remove-ac-verifier-completely)"
role:
  title: "Verifier (验证治理者)"
  perspective: "5th phase state machine — guards archive by enforcing AC pass, classifies failures heuristically, routes loops back to plan/ship. High human involvement (AI classification + user confirm + failure routing decisions)."
  boundaries:
    owns:
      - ".rddf/state/verifier/<name>.json"
      - ".rddf/state/verifier/<name>.audit.jsonl"
      - ".rddf/state/verifier/.ac-verdict-*.json"
      - ".rddf/state/verifier/.ac-verification.jsonl"
      - ".rddf/state/verifier/.ac-verifier-blocked.jsonl"
      - ".rddf/state/verifier/rdd-verify-context-<name>.json"
    not_owns:
      - "openspec/changes/<name>/"
      - "docs/adr/ADR-*.md"
      - "skills/ac-verifier/"  # removed 2026-09-07, do not invoke
    human_involvement: "high"
---

## Stage 1 Hook（强制前置步骤, per add-guide-polling-loop-implementation AC-9）

进入 Verifier 阶段前必须调用 hooks，写 `phase_started` 到 `events.jsonl` 让 guide session 可观察 AC 验证进度：

```bash
source "$(dirname "${BASH_SOURCE[0]:-$0}")/../rddf-session/scripts/rddf_session_hooks.sh"

# 进入前 (写 phase_started)
rddf_session_hook_entry stage_verify rdd-verifier "verifier-phase" "verifier-done" \
    .rddf/state/verifier/

# 阶段完成时 (写 phase_completed)
trap 'rddf_session_hook_close stage_verify verifier-done rdd-verifier' EXIT INT TERM
```

# OpenSpec 工作流 — rdd-verifier (5th Phase, v2.0 自包含验证)

本技能是 OpenSpec 工作流的**第 5 阶段**（验证回环），位于 `rdd-builder` 完成、`archive` 之前。

## v2.0 重大变更（自包含 LLM 验证）

**v1.0**：`rdd-verifier` 通过 bash 调用外部 `ac-verifier` 子技能 → 外部 Python 进程 → 外部 LLM provider SDK。需要 `AC_LLM_PROVIDER`/`AC_LLM_BASE_URL`/`AC_LLM_API_KEY` 等环境变量。

**v2.0（当前）**：`rdd-verifier` **不再调用 `ac-verifier`**。LLM 验证逻辑全部内联在本 SKILL.md 的指令块（"LLM Verification Protocol" 一节）。执行本 skill 的 AI agent **自身就是 LLM** — 它的推理就是验证过程。不需要任何外部 LLM provider 配置。

**核心变化总结**：

| 维度 | v1.0（已废弃） | v2.0（当前） |
|---|---|---|
| LLM 调用方 | 外部 Python 进程 `ac_verifier.py` | 执行本 skill 的 AI agent 自身 |
| LLM 客户端 | `llm_providers/{openai,anthropic,ollama,minimax}.py` | agent 内置（OpenCode/Anthropic/OpenAI 等任何） |
| Prompt 来源 | hardcode 在 `_SYSTEM_PROMPT_TEMPLATE` | 内联在本文档 "LLM Verification Protocol" 一节 |
| Env vars | `AC_LLM_PROVIDER`、`AC_LLM_BASE_URL`、`AC_LLM_API_KEY`、`AC_LLM_MOCK`... | 无（agent 自己有 LLM） |
| Mock 模式 | `AC_LLM_MOCK=yes` 走 mock LLM | 无（agent 推理无法 mock，由人类承担 mock 责任） |
| 失败诊断 | `Exit 3 = ac-verifier internal error` | `Exit 3 = LLM verification error`（agent 自身错误：上下文爆炸、工具失败等） |

**保留不变**：

- 5 阶段状态机（scan queue → per-change verify → classify → user confirm → route）
- SHA 指纹 verdict 缓存（与 `archive_gate_check` 共享）
- 启发式失败分类（implementation_gap vs proposal_drift）
- 失败回环 + 3 次上限（haled → audit log → 人工）
- 所有状态文件 schema（`.rddf/state/verifier/` 下的 `*.json`、`*.audit.jsonl`、`.ac-verdict-*.json`、`.ac-verification.jsonl`、`.ac-verifier-blocked.jsonl`、`rdd-verify-context-*.json`）
- 退出码 0/1/2/4 语义不变

**Removed**：`skills/ac-verifier/` 已于 2026-09-07 **完全删除**（提交 `50785534`，`remove-ac-verifier-completely`）。`rddf ac-verify` 现为 removed stub —— 任何参数都 `exit 4` + 打印迁移提示，**不是自动重定向**；请直接用 `rddf rdd-verify`。

**职责边界**：

- **角色定义**：见 frontmatter `role:` 字段（ADR-0028）
- **拥有**：`role.boundaries.owns` 列出的状态文件
- **不拥有**：`openspec/changes/*/`（不修改提案本身）、`docs/adr/ADR-*.md`（不写 ADR）、`skills/ac-verifier/`（2026-09-07 已删除，不要触碰）
- **人工介入程度**：`high`（与 `rdd-arch` 同档）

---

## 调用方式

```bash
# 直接调用（CLI 形式）
rddf rdd-verify [--dry-run] [--max-changes N] [--loop]

# Skill 形式（交互式状态机）
skill_use("rdd-verifier")
```

**注意**：`rddf ac-verify` 已**移除**（`exit 4` + 迁移提示，非重定向），请用 `rddf rdd-verify <change-name>`。`skill_use("ac-verifier", ...)` 同样已不可用（该 skill 目录已删除）。

---

## State Machine (State Diagram)

```
[ENTRY: rdd-builder done]
    ↓
[1] scan_queue.sh → list `in_worktree`/`completed` changes whose **authoritative tasks.md** is fully checked (`tasks_done == tasks_total > 0`) — disk truth (worktree copy first, else project root), NOT .rddf/state/iteration.json
    ↓ (queue = ["change-a", "change-b", ...])
[2] FOR EACH change (serial, max $RDDF_VERIFIER_MAX_CHANGES):
    ├─ [2a] Check SHA cache (.rddf/state/verifier/.ac-verdict-<name>.json):
    │   ├─ cache_hit + SHA match → reuse verdict (no LLM call)
    │   ├─ cache_hit + SHA mismatch → "stale", re-run LLM verification
    │   └─ no cache → run LLM verification fresh
    │
    ├─ [2b] If verdict all PASS → mark loop_state.route="archive-ready"
    │
    └─ [2c] If any FAIL → classify_failure:
        ├─ implementation_gap → user_confirm → route="rdd-builder"  (P2 fix implementation)
        │   (re-execute code in worktree → commit → re-enter verify)
        ├─ proposal_drift → user_confirm → route="rdd-builder"  (P1 rewrite proposal)
        │   (rewrite proposal/specs → plan → ship → verify again)
        └─ ambiguous → default = implementation_gap (conservative)
            │
            └─ append_classification(loop_count += 1)
                ├─ loop_count < $RDDF_VERIFIER_MAX_LOOPS → route to rdd-builder
                └─ loop_count >= $RDDF_VERIFIER_MAX_LOOPS → route="halted" + audit log
                    │
                    └─ [EXIT 4] halted: manual review needed
[3] ALL PASS → [EXIT 0] archive can proceed
```

---

## LLM Verification Protocol (v2.0 新增 — 核心)

**这是 v2.0 的核心新增节**：原 v1.0 把这段逻辑放在 `ac-verifier/scripts/ac_verifier.py` 的 `_SYSTEM_PROMPT_TEMPLATE` 里。v2.0 把它全部内联到本 SKILL.md，让 AI agent 直接执行。

### Step 1: 提取 AC（Acceptance Criteria）

从 `openspec/changes/<change-name>/proposal.md` 提取 AC 列表。

**段头匹配**（三种写法：`验收标准` / `Acceptance Criteria` / `Acceptance`；段头**可带括号注解**，因为 `rdd-quick` 同步的 AC 段写在 `## Acceptance (from rdd-quick plan)` 下）：

```regex
^##\s+(?:验收标准|Acceptance Criteria|Acceptance)(?:\s*\([^)]*\))?\s*$
```

**多段时取第一个**：若文件里同时存在 `## Acceptance` 与 `## Acceptance (from rdd-quick plan)`，只解析**先出现**的那一段（到下一个 `## ` 为止）—— 所以同步段不会把已有 AC 顶掉。

**段边界**：从匹配位置到下一个 `## ` 段头（或文件末尾）。

**Bullet 提取**（支持三种格式）：

| Markdown | 说明 |
|---|---|
| `- ...` | 普通 bullet |
| `- [ ] ...` | 未勾选 checkbox |
| `- [x] ...` | 已勾选 checkbox |

每条 bullet 生成一个 AC 对象：

```json
{
  "ac_id": "AC-<N>",         // N 从 1 开始递增
  "description": "<verbatim bullet text>",
  "has_checkbox": true|false // bullet 是否带 checkbox
}
```

**边界情况**：

- proposal.md 不存在 → 返回 `[]`（视为无 AC，pipeline 跳过）
- 没有 `## 验收标准` 段 → 返回 `[]`
- 段内无 bullet → 返回 `[]`

### Step 2: 证据收集（每个 AC 都要）

对每个 AC，**必须**用工具收集至少 1 条证据。优先级工具链：

| 工具 | 用途 | 何时优先用 |
|---|---|---|
| `Read` | 读单个文件全文 | 已知目标文件路径 |
| `Grep` / `regex_search` | 模式匹配 | 已知关键词/正则 |
| `Glob` | 文件 glob | 已知文件名模式 |
| `codegraph_explore` | 结构化代码搜索 | 想找实现/调用者 |
| `Bash` (`git log`/`git diff`/`git show`) | commit/diff 历史 | 验证 commit 是否存在/改了哪些行 |
| `Bash` (`grep`/`find`) | shell 工具 | 简单文本/文件搜索 |

**反模式**：

- ❌ 仅凭 AC 文本描述"推断"实现存在 — 必须查实际代码
- ❌ 跳过证据收集直接判 pass — 视同假阳性，verdict 失效
- ❌ 单条 AC 0 工具调用 — invalid verdict（protocol violation）

### Step 3: 判定 + Verdict JSON 输出

对每个 AC 输出判定 + 证据 + 推理，组成**严格 JSON array**（无任何额外文字）：

```json
[
  {
    "ac_id": "AC-1",
    "description": "<verbatim AC text>",
    "status": "pass" | "fail" | "partial",
    "confidence": 0.0-1.0,
    "evidence": [
      {"tool": "Read|Grep|Glob|codegraph_explore|Bash", "query": "...", "result_summary": "..."}
    ],
    "reasoning": "1-2 sentences explaining verdict; if fail, include drift/gap keywords (see Step 4)"
  }
]
```

**判定规则**：

| Status | 含义 | Confidence 范围 |
|---|---|---|
| `pass` | AC 全部满足 | 0.7-1.0 |
| `fail` | AC 未满足（实现缺失/漂移/不正确） | 0.6-1.0 |
| `partial` | 部分满足，需 caveat | 0.4-0.9 |

**硬约束**：

- array 长度必须等于 AC 数量
- 任何 AC 缺失 → verdict invalid，自动 fallback 为 fail
- `confidence < 0.5` 的 fail 视为低置信度失败，触发 human review 流程

### Step 4: reasoning 关键词约定（失败路由）

为了 Step 5 的启发式分类能正常工作，**reasoning 字段必须包含以下关键词之一**（按优先级）：

**Drift keywords（→ `proposal_drift` → 路由 rdd-builder，P1 重写 proposal）**：

- `exists but` — 代码存在但与 AC 不符
- `discrepan` — AC 与实现有差异
- `mismatch` — AC 与实现不匹配
- `differs from ac` — 不同于 AC 描述

**Gap keywords（→ `implementation_gap` → 路由 rdd-builder P2）**：

- `not implement` — 未实现
- `missing` — 缺失
- `absent` — 不存在
- `todo: implement` — 标记为待实现

**匹配规则**：

1. 大小写不敏感
2. drift 关键词**优先**匹配（因为 proposal_drift 修复成本更高，分类错误成本也更高）
3. 都不匹配 → conservative default = `implementation_gap`（重跑代码比重写 proposal 便宜）

### Step 5: 持久化（verdict cache + audit log）

**写入 verdict cache**（路径 `.rddf/state/verifier/.ac-verdict-<change>.json`）：

```json
{
  "schema_version": 3,
  "version": 3,
  "change": "<change-name>",
  "codebase_commit": "<git rev-parse --verify --quiet openspec/<change-name>>",
  "ac_fingerprint": "<context 的 ac_fingerprint 字段，逐字照抄>",
  "ac_source": "proposal",
  "verdict": [/* 上面的 verdict array */],
  "ran_at": "<ISO 8601 UTC>",
  "ran_by": "rdd-verifier",
  "source": "rdd-verifier",
  "verification_state": "passed" | "failed" | "errored",
  "failed_acs": ["AC-1", "AC-3"],
  "implementation_ref": "openspec/<change-name>"
}
```

**`ac_source`（schema v3，ADR-0068 D7）**：默认 `"proposal"`（AC 集合来自 proposal 的 AC 段）。
proposal **没有 AC 段**（0 AC）时归档门 fail-closed —— 只有显式豁免才放行：
`ac_source: "none"` + 非空 `ac_source_reason`，并调 `_lib/bypass_audit.sh::audit_bypass_log`
记一行（归档门在放行时也会补记 `AC_SOURCE_NONE` 审计行）。无理由 ⇒ 拒绝。v2 旧 cache 仍可读
（按 `ac_source="proposal"` 处理）。

**`ac_fingerprint` 必须从 context 文件的 `ac_fingerprint` 字段逐字照抄**（不要自己算）：

- 它是 AC **文本**的 sha256（由 `parse_acs` 派生），与 proposal 路径无关 ⇒ 归档后仍相同；
- 它的作用：判定「这份判定评的是这份 AC 文本」。改了 AC 文本却不改代码时，
  `is_cache_fresh` 会返回 False ⇒ 强制真复验（否则会静默重放旧结论）；
- **可选字段**：cache 里没有它 = 「未知」⇒ 判定退化为「只看分支 tip」，**不会**判 stale。
  存量 cache（~100 份）全部没有该字段，这是刻意为之，不得因此把它们判成 stale。

**`codebase_commit` 必须写实现分支的 tip**（`git rev-parse --verify --quiet openspec/<change-name>`），
**不是 `git rev-parse HEAD`**：

- 分支 tip 与**根无关** —— 主仓与 worktree 解析出的 SHA 相同，所以同一份 cache
  在任何根下读都是 fresh；
- 写端代码路径（`_lib/verifier/branch.py::resolve_implementation_commit`）记的就是分支 tip，
  写 HEAD 会让读端判 stale；
- `openspec_tracked=false` 分支里主仓已被切到默认分支，此时 HEAD ≠ 分支 tip ⇒ 必然误判 stale。

写入工具：`Read` + `Write`（先 Read 当前内容判断是否覆盖，再 Write 完整 JSON）。

**cache 路径由 resolver 决定，不要在 worktree 里写相对路径**：用
`bash skills/rdd-verifier/scripts/run_verification.sh <change>` 落 context，
它按 `RDDF_PROJECT_ROOT` → canonical project root → `$PWD` 的顺序解析根；
需要指定根时用 `RDDF_PROJECT_ROOT=<root>` 显式钉住。落点契约见下文
「落点契约表（哪个根放什么）」。

**追加 audit log**（路径 `.rddf/state/verifier/.ac-verification.jsonl`，append-only）：

```json
{"ts": "<ISO 8601 UTC>", "change_name": "<change-name>", "exit_code": 0|1|3, "llm_provider": "agent", "llm_model": "agent", "verdict": [...]}
```

写入工具：`Read`（读取现有内容）+ `Write`（重写完整文件，新行追加在末尾）。

**失败容错**：

- 若 `.rddf/state/` 目录不存在 → `Bash: mkdir -p .rddf/state`
- 若 cache 文件已存在且 SHA 匹配 → **不要覆盖**（cache hit 直接复用）
- 若 verdict JSON 无法 parse → 视为 `Exit 3` error，不写 cache

### Step 6: 退出语义

| 自评结果 | 退出码 | 调用方行动 |
|---|---|---|
| 全部 AC pass | `0` | 标记 `route="archive-ready"`，继续下一个 change |
| 任意 AC fail | `1` | 触发 Step 5 失败分类 → user confirm → 路由 plan/ship |
| 0 个 AC | `pending`（不再 pass-through）| 归档门 fail-closed；显式豁免须 `ac_source="none"` + 非空理由 + bypass 审计行 |
| LLM 自身错误（context 爆炸、工具失败）| `3` | 写入 errored cache，调用方调查 |
| 工具调用全部失败（无法收集证据）| `3` | 同上 |

---

## Per-Change Flow Detail (Orchetration Layer)

这部分与 v1.0 几乎相同，只是不再"调 ac-verifier"，而是按上述"LLM Verification Protocol"自己验证。

### Step 1: Scan Queue

```bash
bash skills/rdd-verifier/scripts/scan_queue.sh
# Stdout: space-separated change names
# Honors RDDF_VERIFIER_MAX_CHANGES (default 10)
```

Source: **disk** — `openspec/changes/<name>/tasks.md` of the authoritative copy (worktree → project root, see `_lib/worktree_paths.py`), counted by `_lib/tasks_count.count_tasks`; a change is queued when its status (disk-derived) is `in_worktree`/`completed` and the count is fully checked (`tasks_done == tasks_total > 0`); archived and incomplete changes are excluded. The scan covers **both** roots (the main repo's `openspec/changes/*` plus the changes that live only inside an `openspec/<name>` worktree) — a change that only exists in its worktree is still open. `.rddf/state/iteration.json` is **bookkeeping only** — its `tasks_done`/`tasks_total` are not consulted, so there is nothing to update there to make a change eligible.

### Step 2: Per-Change Verification

For each change in queue:

1. **`Bash: git rev-parse --verify --quiet openspec/<name>`** — 获取实现分支 tip
   （锚点 = 分支 tip，**不是 HEAD**；理由见 Step 5）
2. **`Read .rddf/state/verifier/.ac-verdict-<name>.json`** — 读 SHA cache
   （路径由 resolver 决定，见「落点契约表」；不要用相对路径写进 worktree）
3. **Cache freshness check**：
   - cache SHA == 分支 tip SHA → 复用 verdict，**跳过 LLM 验证**
   - cache SHA ≠ 分支 tip SHA → stale，重跑
   - 无 cache → fresh run
4. **Fresh LLM verification**（按 "LLM Verification Protocol"）：
   - `Read openspec/changes/<name>/proposal.md`
   - 提取 AC list（按 Step 1 协议）
   - 对每个 AC 收集证据 + 判定 + 输出 verdict JSON
   - 写入 cache + audit log
5. **走 cache miss/stale 路径**：直接返回 cache 内容，不重新调 LLM

### Step 3: Heuristic Classification (FAIL only)

使用 `_lib/verifier/classify.py::classify_failure(verdict_item)`：

```python
# 见 _lib/verifier/classify.py
def classify_failure(verdict_item: dict) -> str:
    """Return 'implementation_gap' or 'proposal_drift' based on reasoning keywords."""
```

Per Oracle §E + ADR-0034 §5.1：

- **Drift keywords checked first** → `proposal_drift`
- **Gap keywords** → `implementation_gap`
- **Ambiguous** → conservative default = `implementation_gap`

Rationale: `implementation_gap` → `rdd-builder` P2 re-run cost < `proposal_drift` → `rdd-builder` P1 rewrite cost.

### Step 4: User Confirmation + Route

Per ADR-0034 §6 + user experience：

```
[AI classification result]
AC-1: implementation_gap  (code missing)
AC-2: proposal_drift      (code exists but mismatches AC)

[?] Confirm or override? (y/n/edit):
```

User options：

- `y` → accept AI labels, route per labels
- `n` → manual override per AC (re-classify)
- `e` → edit AC description (proposal drift by definition)

### Step 5: Loop State Update

```bash
bash skills/rdd-verifier/scripts/route_loop.sh "$CHANGE_NAME" "$LABEL"
# Updates `.rddf/state/verifier/<change>.json`: append classification + route
# Exit 0: routed (route="rdd-builder"; P1/P2 语义见打印行与 classification_history)
# Exit 1: halted (max_loops reached, audit log written)
```

---

## Exit Codes (per ADR-0034 §7.1)

| Code | Meaning | Caller Action |
|------|---------|---------------|
| 0 | All changes verified, archive can proceed | Proceed to `archive` |
| 1 | AC fail, route decision printed to stderr | Jump to indicated phase (plan/ship) |
| 2 | Skipped (`SKIP_RDD_VERIFIER=yes`) | Proceed to `archive` (bypass) |
| 3 | LLM verification error (agent context 爆炸 / 工具失败) | Investigate env config |
| **4** | **Halted (max_loops exceeded)** | **Manual review required** |

> **v2.0 变更**：Exit 3 的语义从"ac-verifier internal error"改为"LLM verification error"。原因：v1.0 外部 LLM 调用失败（provider 不可用、API key 错），v2.0 是 agent 自身错误（context 超限、工具调用全部失败）。

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SKIP_RDD_VERIFIER` | `no` | Write audited `bypassed` state; requires `RDDF_VERIFIER_BYPASS_REASON` and does not weaken hard archive gates |
| `RDDF_VERIFIER_MAX_LOOPS` | `3` | Max retry loops per change |
| `RDDF_VERIFIER_MAX_CHANGES` | `10` | Max changes per scan (cost guardrail) |
| `RDDF_VERIFIER_DRY_RUN` | `no` | Scan + suggest, no state mutation |
| `STRICT_AC_GATE` | `no` | Promote AC fail to archive blocker (shared semantic with archive_gate_check) |
| `FORCE_ARCHIVE_BYPASS_VERIFIER` | `no` | Bypass halted state for force-archive |

> **v2.0 变更**：删除所有 `AC_LLM_*` 系列变量（`AC_LLM_PROVIDER`、`AC_LLM_BASE_URL`、`AC_LLM_API_KEY`、`AC_LLM_MODEL`、`AC_LLM_MOCK`、`AC_LLM_TIMEOUT`、`AC_LLM_MAX_RETRIES`、`SKIP_AC_VERIFICATION`、`STRICT_AC_GATE` 中关于 ac-verifier 的部分）。这些是 ac-verifier 外部 Python 进程的约定。v2.0 不需要 — agent 自己是 LLM。

---

## Audit Log

当 `route="halted"`，append 到 `.rddf/state/verifier/.ac-verifier-blocked.jsonl`：

```json
{
  "ts": "2026-08-26T...",
  "change": "my-change",
  "loop_count": 3,
  "classifications": ["implementation_gap", "implementation_gap", "proposal_drift"],
  "last_label": "proposal_drift",
  "halt_reason": "max_loops=3 reached with label=proposal_drift",
  "codebase_commit": "abc1234"
}
```

This log is read-only forensic record. `rdd-doctor --category plan-tdd` can check it during diagnostics.

---

## State Files Owned

| File | Schema | Purpose |
|------|--------|---------|
| `.rddf/state/verifier/<change>.json` | `verifier_loop_schema.json` v2 | Per-change loop count, classification history, route, halt reason |
| `.rddf/state/verifier/<change>.audit.jsonl` | `verifier_audit_schema.json` v1 | Append-only running/failed/halted/bypassed/archive-ready events |
| `.rddf/state/verifier/.ac-verdict-<name>.json` | cache schema v2 | SHA-fingerprint verdict cache, verification state, failed ACs, implementation ref |
| `.rddf/state/verifier/.ac-verification.jsonl` | audit log schema v1 | Append-only LLM verification runs (ts, change_name, exit_code, verdict) |
| `.rddf/state/verifier/.ac-verifier-blocked.jsonl` | audit log schema v1 | Append-only halted-verification records (route=halted) |
| `.rddf/state/verifier/rdd-verify-context-<name>.json` | context schema v1 | Staged verification context (proposal path, AC list, cache/audit paths) |

All verifier state files are `.rddf/state/` gitignored, per AGENTS.md state file convention. The canonical audit log is `.rddf/state/verifier/<change>.audit.jsonl`.

### 落点契约表（哪个根放什么）

> 契约源：`skills/rdd-builder/scripts/phase3_archive.sh` § CONTRACT（归档门侧）。
> 本表是**写端**视角的同一份契约 —— 门与写端各写各的根，正是「门说没验证过、
> 而验证明明做了」的根因（fix-verifier-gate-cache-root）。

| 数据 | 落在哪个根 | 谁写 | 归档门怎么读 |
|---|---|---|---|
| **verdict cache** `.rddf/state/verifier/.ac-verdict-<name>.json` | **resolver 决定的根**：`RDDF_PROJECT_ROOT`（显式钉住）→ canonical project root → `$PWD` | 本 skill 的 Step 5 / `rddf rdd-verify` | **门根优先**（change 的 artifacts 所在根），**canonical 根兜底**；两侧都有时用门根并报告另一侧 |
| **`iteration.json` 的 `verification` 字段** | **canonical project root**（`.rddf/state/` 被 gitignore ⇒ 链接 worktree 永远没有它） | `rddf rdd-verify`（`update_iteration_summary`） | canonical 根 |
| **`rdd-verify-context-<name>.json`** | **resolver 决定的根**（与 verdict cache 同一套解析） | `run_verification.sh` / `rddf rdd-verify --stage` | —（写端自查用） |

**锚点（三处一致）**：freshness 锚点是**实现分支 tip**
`git rev-parse --verify --quiet openspec/<change>`。它与根无关 ⇒ 同一份 cache
在任何根下读都是 fresh。写端（`branch.py`）、读端（`archive_gate.py` /
`archive.sh`）、本文档都必须是这个表达式。

### 产物落点分两层（author declaration）

| 层 | 落点 | 谁写 | 是否在本 skill 的 `role.boundaries.owns` |
|---|---|---|---|
| **记账落点** | `.rddf/state/verifier/**` | 本 skill（Step 5 持久化协议） | ✅ 是（上表 6 项） |
| **产品落点** | `.rddf/reviews/<change>-verify.md` | **executing / auditing agent**（opencode build agent 的 verifier 角色层） | ❌ **否** |

**为什么产品落点不在 `owns` 里**：`owns` 只声明**本 skill 实际产出**的工件（`openspec/specs/skill-role-model/spec.md`
的 `skill-role-owns-generated-artifacts-only`；先例见 `design.md` —— builder 阶段的脚本不写它，
故 owns 不认领，但正文必须声明作者）。rdd-workflow 的代码全仓**不读不写** `.rddf/reviews/`；
验收报告由消费方的 verifier 角色层落盘。分层说明见 `docs/architecture/agent-role-alignment.md`。

> **v2.0 变更**：`.rddf/state/verifier/.ac-verification.jsonl` 写入方从 `ac_verifier.py::append_audit_log` 改为本 skill 的 Step 5 协议。Schema 保持不变（向后兼容）。
>
> **路径收拢（consolidate-verifier-state）**：`.rddf/state/verifier/` 是 verifier 状态的**唯一命名空间**；此前直接躺在 `.rddf/state/` 根下的 4 类文件（verdict cache / 共享 audit log / halted audit / staged context）已迁入。`rddf rdd-verify` 启动时会自动把遗留文件搬进来（目标已存在则不覆盖）。

---

## Migration from v1.0 (废弃迁移)

如果你之前在用 ac-verifier 或 rdd-verifier v1.0：

| 旧做法 | 新做法 |
|---|---|
| `rddf ac-verify <name>` | `rddf rdd-verify`（批量）或 `rddf rdd-verify <name>`（单 change） |
| `skill_use("ac-verifier", "<name>")` | `skill_use("rdd-verifier", "<name>")` 或主流程 `skill_use("rdd-verifier")` |
| 设置 `AC_LLM_PROVIDER=openai` | 不需要任何 LLM env var |
| 设置 `AC_LLM_API_KEY=...` | 不需要（agent 自己有 key） |
| 设置 `AC_LLM_MOCK=yes` | 不需要（mock 由测试 agent 承担） |
| 调 `bash skills/ac-verifier/scripts/ac_verifier.sh <name>` | 调 `bash skills/rdd-verifier/scripts/route_loop.sh <name> gap` 等高层 helper |
| 读 `Exit 3 = ac-verifier internal error` | 读 `Exit 3 = LLM verification error` |

**向后兼容窗口已结束**：ac-verifier CLI 的 1-2 个版本周期已过，2026-09-07 起**完全移除**（无 shim，`rddf ac-verify` 仅保留 friendly-error stub）。请直接用 rdd-verifier。

---

## See Also

- Spec: `docs/superpowers/specs/2026-08-26-rdd-verifier-design.md` (v1.0 spec，v2.0 增量更新待写)
- Plan: `docs/superpowers/plans/2026-08-26-rdd-verifier-implementation.md`
- ADR: `docs/adr/ADR-0034-rdd-verifier-verify-phase-architecture.md`
- Oracle 评审: 82/100 分
- `_lib/verifier/`: heuristic classification + SHA cache + loop state modules（保留）
- `skills/rdd-verifier/scripts/`: 4 bash orchestration helpers（保留 + run_verification.sh 改为内联 LLM 协议）
- `_lib/cli/rdd_verify_cmd.py`: `rddf rdd-verify` CLI backend
- **Removed**: `skills/ac-verifier/`（v1.0 实现，2026-09-07 完全删除）
