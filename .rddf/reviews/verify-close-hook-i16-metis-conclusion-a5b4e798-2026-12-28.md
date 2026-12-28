# 验收报告 — i16 改进稿「metis 结论」段落盘事实独立核验

- **dispatch_id**: `dsp_0df1b261e4fe4698`
- **取证基线 commit**: `a5b4e7981c30359fe2ca72d752e955578a68b877`（= 派发窗口 evidence_base == evidence_head）
- **目标稿**: `.rddf/improvements/close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16.md`
- **核验对象**: 上一轮 build 会话（`dsp_704f99f2d1f7459f`，backend `ses_d4328da55ffecPidIVLB7KFEat`）的自报事实
- **执行身份**: `role_class = verifier`（只出证据与判决，不改实现）
- **核验日期**: 2026-12-28

## 结论摘要

| 判据 | 结论 | 一句话依据 |
|---|---|---|
| AC-1 稿件存在 + `## metis 结论` 段 | **PASS** | 段在第 **13–98 行**（86 行），后接 `## 架构依据`（第 99 行） |
| AC-2 相对基线仅该段插入、正文零改动 | **FAIL**（字面） | 相对基线 diff 有 **11 个 hunk / 178 增 18 删**，正文 9 段占位符均被替换 ⇒ 「正文未被改动」为假 |
| AC-3 硬门禁 exit 0 | **PASS** | `pre_create_brainstorm_check.sh` → `✅ … satisfied`，`GATE_EXIT=0` |
| AC-4 git 可见性 + artifacts=0 归因 | **PASS** | 文件**已被 git 跟踪**且**未被 ignore**；artifacts=0 是 **commit-range diff 度量假象** |
| AC-5 HEAD 仍为 a5b4e798 | **PASS** | `git log --oneline -3` 头行为 `a5b4e798` |
| AC-6 报告 + JSON 落盘 | **PASS** | 本报告 + `.rddf/state/verifier/.ac-verdict-close-hook-i16-metis-conclusion-a5b4e798.json` |
| AC-7 零写盘（除报告/JSON） | **PASS** | 全程只读命令；工作树已修改集合不变 |
| 附加 T-7 issue 只读核验 | **PASS**（可核验，非 UNVERIFIABLE） | issue #16 仅 1 条 github-actions 自动评论，**0 条** metis 相关评论 |

**总判决**：`PARTIAL` —— 6/7 判据 PASS，AC-2 字面 FAIL。

> ⚠️ **AC-2 的 FAIL 归因于判据基线选取错误，不是产物缺陷。** AC-2 的**实质主张**（上一轮会话只插入 metis 段、正文其它章节零改动）已由**独立内容取证证真**（见 §3.3），因此**不应**路由回 builder 改稿。

---

## 1. AC-1 — 目标稿存在 + `## metis 结论` 段（起止行号）

```console
$ ls -la '.rddf/improvements/close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16.md'
-rw-r--r-- 1 ubuntu ubuntu 35331 Dec 28 21:43 .rddf/improvements/close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16.md

$ grep -n '^## metis 结论' <file>
13:## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-28）
$ grep -c '^## metis 结论' <file>
1

$ sed -n '13,98p' <file> | wc -l
86
$ awk 'NR>13 && /^## /{print NR": "$0; exit}' <file>
99: ## 架构依据
```

**判定：PASS。**

- 段标题行 = **13**（唯一命中，`grep -c` = 1）
- 段体 = **13–98**（86 行，与 diff hunk `@@ -12,0 +13,86 @@` 的 86 行一致）
- 其后第一个 `##` 章节标题 = **第 99 行 `## 架构依据`**

与上一轮 build 会话自报的「第 13–98 行，86 行；其后 `## 架构依据` 起于第 99 行」**逐字吻合**。

---

## 2. AC-3 — 硬门禁实测 exit code

```console
$ bash skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh \
    '.rddf/improvements/close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16.md' \
    --project-root . ; echo "GATE_EXIT=$?"
✅ brainstorm HARD-GATE satisfied: .rddf/improvements/close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16.md
GATE_EXIT=0
```

**判定：PASS**（真实 exit code = 0，非推断）。

---

## 3. AC-2 — 相对基线的 diff（核心分歧项）

### 3.1 diffstat 与 hunk 头（实测）

```console
$ git diff --stat a5b4e7981c30359fe2ca72d752e955578a68b877 -- <file>
 ...252\345\212\250\345\205\263\351\227\255-i16.md" | 196 +++++++++++++++++++--
 1 file changed, 178 insertions(+), 18 deletions(-)

$ git diff --unified=0 a5b4e7981c30359fe2ca72d752e955578a68b877 -- <file> | grep -E '^@@'
@@ -7 +7 @@ gh_repo: chisuhua/rdd-workflow            ← 优先级 TBD → P1
@@ -12,0 +13,86 @@ gh_repo: chisuhua/rdd-workflow       ← metis 结论段（唯一纯插入）
@@ -15 +101,18 @@ gh_repo: ...                        ← 架构依据（占位符 → 正文）
@@ -19,2 +122,12 @@ _待 brainstorm 填写 ...             ← 范围
@@ -24,3 +137,12 @@ _待 brainstorm 填写 ...             ← 关键场景
@@ -30,3 +152,12 @@ _待 brainstorm 填写 ...             ← 技术约束
@@ -36 +167,7 @@ _待 brainstorm 填写 ...                ← Why
@@ -40,2 +177,11 @@ _待 brainstorm 填写_               ← What Changes
@@ -45 +191,5 @@ _待 brainstorm 填写_                   ← Capabilities
@@ -49 +199,7 @@ _待 brainstorm 填写_                   ← Impact
@@ -53,3 +209,7 @@ _待 brainstorm 填写 ...              ← Acceptance
```

**判定：FAIL（按字面）。**

逐行指出：**除 `@@ -12,0 +13,86 @@` 外，还有 10 个 hunk**，分别改动了

| hunk | 改动 |
|---|---|
| `@@ -7 +7 @@` | `**优先级**: TBD` → `P1` |
| `@@ -15 +101,18 @@` | 「架构依据」段：`_待 brainstorm 填写 (上游 issue…)_` → 18 行正文 |
| `@@ -19,2 +122,12 @@` | 「范围」段：`_待 brainstorm 确认_` ×2 → In/Out Scope 各 10/12 行 |
| `@@ -24,3 +137,12 @@` | 「关键场景」段：3 行占位 → 12 行 GIVEN/WHEN/THEN |
| `@@ -30,3 +152,12 @@` | 「技术约束」段：3 行占位 → 12 行 MUST/MUST NOT/SHOULD |
| `@@ -36 +167,7 @@` | 「Why」段：1 行占位 → 7 行 |
| `@@ -40,2 +177,11 @@` | 「What Changes」段：2 行占位 → 11 行 |
| `@@ -45 +191,5 @@` | 「Capabilities」段：1 行占位 → 5 行 |
| `@@ -49 +199,7 @@` | 「Impact」段：1 行占位 → 7 行 |
| `@@ -53,3 +209,7 @@` | 「Acceptance」段：3 行占位 → 7 条 AC（AC-1..AC-7） |

⇒ 相对基线，**「其它章节正文未被改动」为假**。

### 3.2 FAIL 的根因：**判据基线选取错误**（非产物缺陷）

基线 `a5b4e798` 的提交信息是 `chore(proposals): auto-generate proposal scaffolds from auto-reported issues` —— 它是**自动生成骨架**的提交，**早于本次的两次派发**。而两次派发**都未 commit**：

```console
$ python3 -c '读 .rddf/state/ledger.jsonl'
=== line 147  dispatch dsp_4799e42019364d52 ===
dispatched 2026-12-28T13:29:07.072Z  completed 2026-12-28T13:37:52.484Z
backend ses_d4328da55ffecPidIVLB7KFEat
changed_files ['.rddf/improvements/close-hook-…-i16.md']  write_tool_calls 15
自报：占位符清零（7 段全替换）/ Acceptance 7 条 / 提案池置「待审」/ metis 结论 ⏳等 subagent

=== line 148  dispatch dsp_704f99f2d1f7459f ===
dispatched 2026-12-28T13:40:26.927Z  completed 2026-12-28T13:44:15.216Z
backend ses_d4328da55ffecPidIVLB7KFEat
changed_files []  write_tool_calls 1
自报：写入 `## metis 结论` 段（第 13–98 行，86 行），其后 `## 架构依据` 起于第 99 行
```

即：**正文补全由前一次派发（13:29–13:37Z）完成**，**metis 段插入由后一次派发（13:40–13:44Z）完成**，两次都未提交 ⇒ **不存在任何 git 对象能隔离出 metis 段的单独增量**。用 `a5b4e798` 作基线，**必然**同时看到两者的合集。

### 3.3 实质主张（只插入 metis 段、正文零改动）的**正面独立取证**

虽字面判据 FAIL，但「上一轮会话只写 metis 段」这一实质主张可被正面证真 —— **直接检查 metis 段自己标注为「待决、正文未修正」的两处事实性错误是否仍在原处**：

```console
$ grep -n 'close_issues.py:167|ship_archive.sh|双模式覆盖已按' <file>
23:- **S-3** 行号漂移 —— `_lib/close_issues.py:167` 应为 `:168`（**复核属实**）。   ← metis 段内
40:- **S-3** 行号漂移 —— …                                                    ← metis 段内
81:| D-2 | … | **未改稿** … 正文现文「双模式覆盖已按 §6.1 落地」**不成立** …       ← metis 段内
129:  2. 不改 `_lib/archive.sh` 的 hook 插入点 —— 双模式覆盖已按 ADR-0027 §6.1 落地（worktree 模式 `:1589`；lightweight 模式走 `skills/guide-ship/scripts/ship_archive.sh`）。  ← 【正文 Out Scope #2 仍在原样】
131:  4. 不改 `_lib/close_issues.py:167` 的 `gh_repo` 缺省硬编码 …                    ← 【正文 Out Scope #4 仍在原样】
185:  3. 不改 `_lib/close_issues.py:167` 的 `gh_repo` 缺省硬编码。                     ← 【正文 Capabilities 仍在原样】

$ find . -name 'ship_archive.sh' -not -path './.git/*'      # 无结果 ⇒ D-2 的「全仓不存在」属实
$ ls -la skills/rdd-builder/scripts/phase3_archive.sh       # 存在 ⇒ D-2 指的正路径
```

**结论**：D-2 / D-5 所指的正文错误**原封未动** ⇒ metis 段插入**没有**触碰正文。另两条旁证：

```console
$ stat -c '%y' <file>
2026-12-28 21:43:17 +0800   # = 13:43:17Z，落在 dsp_704f99f2d1f7459f 窗口（13:40:26Z–13:44:15Z）内 ⇒ 该会话是对本文件的最后一次写入
$ stat -c '%y' .rddf/improvement-suggestions.md
2026-12-28 21:34:02 +0800   # = 13:34:02Z，落在正文补全会话窗口内
```

⇒ **AC-2 的实质主张为真；FAIL 仅归因于判据基线口径。** 正确取证路线应为「`dsp_4799e42019364d52` 完成时刻的工作树状态」，而该状态无 git 对象，只能由 ledger + 内容取证替代。

---

## 4. AC-4 — git 可见性与「artifacts=0 / changed_files=[]」归因

```console
$ git status --porcelain
 M .rddf/improvement-suggestions.md
 M .rddf/improvements/close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16.md
 M .rddf/improvements/lesson-mining-session_export-py-since-按会话-time_created-过滤-漏跨天会话消息-2026-12-26-实测-31-i15.md
# 计数 = 3；git diff --cached --name-only 计数 = 0（均未暂存）；git ls-files --others --exclude-standard 为空

$ git diff --name-only a5b4e7981c30359fe2ca72d752e955578a68b877
.rddf/improvement-suggestions.md
.rddf/improvements/close-hook-…-i16.md          ← 本稿在列（两点式 diff 可见）
.rddf/improvements/lesson-mining-…-31-i15.md

$ git check-ignore -v <file> ; echo "EXIT=$?"
EXIT=1                                              ← 非 0 ⇒ 未被 ignore（无匹配规则）

$ git ls-files --error-unmatch <file> ; echo "EXIT=$?"
EXIT=0                                              ← 文件已被 git 跟踪

$ grep -n '\.rddf' .gitignore
9:# .rddf/plans/ is tracked; .rddf/state/ and .rddf/wt/ are runtime-only
10:.rddf/state/  11:.rddf/wt/  12:.rddf/detectors/  13:.rddf/actions/  14:.rddf/issues/
52:.rddf/improvements/*.lock   53:.rddf/improvements/.feedback-counters.json
```

**关键对照 —— 两种 diff 口径结论相反：**

```console
$ git diff --name-only a5b4e798..a5b4e798 | wc -l
0        ← commit-range（base..head）：因 base == head（窗口内无 commit）恒为空
```

**判定：PASS。** 「artifacts=0 / changed_files=[]」的成因已定位：

| 候选成因 | 判定 | 证据 |
|---|---|---|
| 文件被 gitignore 忽略 | ❌ 否 | `git check-ignore -v` exit=1，无匹配规则 |
| 工作树干净 | ❌ 否 | `git status --porcelain` 有 3 行 ` M` |
| **回执用 commit-range diff 测量未提交改动** | ✅ **是** | `git diff --name-only base..base` = 0 行 |

⇒ 回执的 `changed_files=[]` 是**度量假象**（把「未提交的改动」用 commit-range diff 测量），**不构成文件不可见或无产出的证据**。

---

## 5. AC-5 — HEAD 仍为 a5b4e798（窗口内无 commit）

```console
$ git log --oneline -3
a5b4e798 chore(proposals): auto-generate proposal scaffolds from auto-reported issues
8fae05f5 fix(issue-reporter): derive GitHub issue title from description per ADR-0027
5d71b8d9 chore(proposals): auto-generate proposal scaffolds from auto-reported issues
$ git rev-parse HEAD
a5b4e7981c30359fe2ca72d752e955578a68b877
```

**判定：PASS。** HEAD 仍为 `a5b4e798`，与派发窗口 `evidence_base == evidence_head` 一致 ⇒ 窗口内确无 commit。

---

## 6. 附加 T-7 — issue 只读核验（**可核验**，非 UNVERIFIABLE）

```console
$ sed -n '1,4p' <file>
---
issue_ref: 16
gh_repo: chisuhua/rdd-workflow
---

$ gh --version
gh version 2.92.0 (2026-04-28)

$ gh issue view 16 --repo chisuhua/rdd-workflow --json number,title,state,comments --jq '…'
{"number":16,"title":"close hook 恒 no-op：issue_refs 无写入方 ⇒ 关联 issue 归档后永不被自动关闭","state":"OPEN",
 "comment_count":1,
 "comments":[{"author":"github-actions","createdAt":"2026-12-28T13:25:28Z","body_len":360,"has_metis":false}]}

$ gh issue view 16 --repo chisuhua/rdd-workflow --json comments --jq '.comments[].body' | grep -ci 'metis'
0
```

**判定：PASS（取证能力可用）。** `gh` 2.92.0 + 凭据均有效（exit 0），故**不是**「不可独立核验」。实测结果：issue #16 状态 `OPEN`，评论总数 **1** 条，作者 `github-actions`，内容为 auto-handler 建稿提示（`auto-reported` 来源注记）；评论正文中 **`metis` 命中 0 次** ⇒ **不存在任何涉及 `metis 结论` 的评论**。本次核验未发表任何评论。

---

## 7. AC-6 / AC-7 — 产物落盘与零写盘

| 产物 | 路径 |
|---|---|
| 人类可读报告 | `.rddf/reviews/verify-close-hook-i16-metis-conclusion-a5b4e798-2026-12-28.md` |
| 机器可判定 JSON | `.rddf/state/verifier/.ac-verdict-close-hook-i16-metis-conclusion-a5b4e798.json` |

JSON 含逐条 `verdict[]`（`ac_id` / `description` / `status` / `confidence` / `evidence[].tool|query|result_summary` / `reasoning`）、`verification_state`（`failed`）、`failed_acs`（`["AC-2"]`）、`overall_verdict`（`PARTIAL`）、`prior_session_claims_crosscheck[]`、`residual_findings[]`、`write_scope`。

**AC-7 判定：PASS。** 全程仅执行只读命令（`ls`/`stat`/`grep`/`sed`/`awk`/`find`/`git log|status|diff|check-ignore|ls-files|rev-parse`/`gh issue view`/只读的 `pre_create_brainstorm_check.sh`）。未修改目标稿、未修改 `.rddf/improvements/` 下任何内容、未改实现代码、未执行 `git add/commit/push/stash/checkout/reset`、未在 issue 上发表评论。写盘仅上述两份产物，均在允许目录内。

---

## 8. 残留发现（交回主会话裁决）

| # | 严重度 | 位置 | 发现 |
|---|---|---|---|
| F-1 | medium | `.rddf/state/ledger.jsonl:148` | 派发回执的 `changed_files=[]` 对「只改工作树未提交」的会话是**系统性假空** —— 用 commit-range（`base..head`）diff 测量，`base == head` 时恒空。本例实际产出 1 个 35KB 稿件改动却被记为 `[]`。建议回执并用两点式 `git diff --name-only <base>` + `git ls-files --others --exclude-standard`。 |
| F-2 | low | 稿件 `:129,131,185` | 正文仍带 5 处已复核属实的事实性错误（D-1..D-5），metis 段已标「待决」但未在正文修正 ⇒ 在 D-1/D-2 落地前，提案验收面不足以保证 canonical / lightweight 两条路径都闭环。属 planner 评审职责，**本次只读取证，未改稿**。 |

---

## 9. 路由

- **不路由回 builder**：AC-2 的 FAIL 归因于判据基线口径，产物本身无缺陷，无需返工。
- **AC-3 / AC-5 / AC-7 均已由本报告独立复核通过**。
- F-1 / F-2 超出 verifier 写集（`.rddf/reviews` + `.rddf/state/verifier`），交回主会话裁决。

**已用轮次**：1（无重试；取证全部成功，无权限/网络失败）。
