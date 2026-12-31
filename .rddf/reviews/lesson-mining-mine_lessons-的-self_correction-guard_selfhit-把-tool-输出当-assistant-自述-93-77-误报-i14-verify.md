# 验收报告 — lesson-mining-mine_lessons-的-self_correction-guard_selfhit-把-tool-输出当-assistant-自述-93-77-误报-i14

- 角色：verifier（user 授权切换 2026-12-31）
- 时间：2026-12-31
- 实现分支：`openspec/lesson-mining-mine_lessons-的-self_correction-guard_selfhit-把-tool-输出当-assistant-自述-93-77-误报-i14`
- codebase_commit：`598380ae188a05437d9eebe22e204e82c6c94da6`
- verdict cache：`.rddf/state/verifier/.ac-verdict-<change>.json`（schema v3，verification_state=passed）
- 已用轮次：1 / 3

## 判据来源

`openspec/changes/<change>/proposal.md` 的 `## Acceptance`（8 条，AC-1..AC-8）；
AC 文本指纹 `1869292266df95c62576a8fd1437dfb5d1a53f02658203333800bd9b7638a713`。

## 验证顺序与结果

1. 静态门（verifier 侧实跑）：`./test.sh --gates`（worktree）→ **ALL PASSED**（exit 0；含 markdown drift / ADR shape / openspec validate 0 ERROR）
2. 单元：`./test.sh --quick` 在 builder 阶段已绿（commit-gate 于 commit 时重跑过 `--gates` + `--quick`，commit `598380ae` 成功）
3. 集成：`bats tests/integration/test_session_lesson_mining.bats` → 25 用例：**24 ok + 1 skip**（skip = 既有 i15 真库用例「--since-activity 真库复现（关系式）」：真库窗口内活动会话 43 个 > 15，按设计跳过重型导出；**skip ≠ pass**，其关系式不在 AC-1..AC-8 内）
4. 边界与错误路径：AC-1..AC-5 的夹具用例（bats ok 22/23/24）+ selftest 全绿（exit 0，7 检测器 ✓ + 扫描面 section 6 ✓）
5. 遗留清扫复核：见下

## 逐条判定

| AC | 判定 | 证据（工具 + 摘要） |
|---|---|---|
| AC-1 | pass | Bash: 仅含 `role=assistant, kind=tool` 行（误报/假绿/我漏了）的夹具 → `--format json --min-count 1 --top 1000` 输出 `{}`（计数 0）；`--format md` 检测器表列全 7 个检测器；bats ok 22 断言 md 表 7 检测器。Read `mine_lessons.py:_is_text_kind` + assistant 分支加 `_is_text_kind(rec)` |
| AC-2 | pass | Bash: bats ok 22 —— 直接 JSONL 夹具（绕过导出器）中 `kind=text`（我搞错了）、`kind=reasoning`（这个判据自匹配了）、无 `kind` 键（旧行还是我错了）均仍命中；正例命中词（我错/自匹配）与负例（误报/假绿/我漏了）不共用 `why` 聚合键。⚠ 注：AC 括号「含『我漏了』『误报』」与「不同命中词 / 正反例不得共用命中词」自相矛盾，实现按后者执行（见观察项） |
| AC-3 | pass | Bash: bats ok 23 —— `parent_session_id="ses_parent"` 的 user 行（不对，重新来）不命中；`""` / `null` 的同类行命中（不对/错了）；Read `_is_subagent_user`（有该键看非空，否则前缀兜底） |
| AC-4 | pass | Bash: bats ok 23 —— 无 `parent_session_id` 键 + 文本以 `  You are a subagent spawned`（前导空白）开头 ⇒ 不命中；无键普通文本命中；`parent_session_id=123` 不抛异常；退出码 0；同文件混合新旧格式；bats ok 22 覆盖 assistant 无 `kind` 键按 `text` 处理仍命中；selftest section 6 ✓ |
| AC-5 | pass | Bash: bats ok 24 —— V2 `ses_p1→ses_parent`、`null→""`、`""→""`；V1 `ses_v1→ses_parent_v1`；无 `parent_id` 列夹具 rc=0 且每行 `""`；既有 12 字段仍是记录子集；Read `session_export.py:14` 头部形状说明含 `parent_session_id`；Read `_session_parent_id`（`_has_column` 守卫） |
| AC-6 | pass | Bash ad-hoc（只读真库）：export `--last 20 --include-reasoning` → 1690 行 / 20 会话；① `guard_selfhit`+`self_correction` 候选 3 个，每个 `first` 的 `(session, seq)` 组均含 `text`/`reasoning` 记录、无 all-tool 组；② 导出 `parent_session_id != ""` 会话集合 == 库中该窗口 `parent_id` 非空集合（11 == 11）、user_correction 泄漏 0；对照修前基线（`git show 6ae8f3cb:mine_lessons.py`）同一导出 8 候选 ⇒ 修后 3 候选（过滤生效）。⚠ 本条无 committed 自动化用例（ad-hoc 只读复核，CI 恒 skip 语义） |
| AC-7 | pass | Bash: bats ok 19 —— `BASE_SHA="6ae8f3cb"` 固定；`--list` `cmp` 逐字节；`--since`/`--last` 逐行 `json.loads` → `pop("parent_session_id")` → dict 相等；DB 只读 + 幂等；selftest 全绿（7 检测器 ✓）；ad-hoc：`mine_lessons.py` 同输入两次 `--format json` 输出 `cmp` 一致、输入 JSONL sha256 前后不变 |
| AC-8 | pass | Bash grep：`SKILL.md:111` 判定口径（i14）段、`:113` text/reasoning 只扫、`:115-117` `parent_session_id`/前缀兜底/JSONL 字段；`README.md:82-84` 同口径；bats ok 25 grep 断言 `parent_session_id`、`You are a subagent spawned`、判定口径、reasoning 均命中 |

## 遗留清扫复核

- `git diff 6ae8f3cb..HEAD` 无 `TODO`/`FIXME`/`XXX`/`breakpoint(`/`pdb`/临时调试日志。
- 新增用例无 `skip`（`git diff` 新增行无 skip）；唯一 skip 是既有 i15 真库用例（原因已写明，skip ≠ pass）。
- 无未替换 mock：新夹具全部为真实 sqlite / JSONL；无临时 fallback。
- worktree 与主仓 `git status` 均干净（无未跟踪残留）。
- 观察项（非 AC 阻塞，记录备查）：
  - AC-2 的括号措辞「含『我漏了』『误报』」与同句「不同命中词 / 正反例不得共用命中词」自相矛盾（前者是 AC-1 负例词）。实现按「正反例不共用命中词」执行（正例用「我错」「自匹配」），属合理读法，不判 fail。
  - AC-6 未落 committed 自动化用例（仅 verifier ad-hoc 只读复核通过）；CI 语义上本条恒 skip，判别力由 AC-1..AC-5 夹具承担。
  - `tasks.md` 4 个 checkbox 已在 worktree 勾选（`openspec/changes/` gitignored，不入 commit）。

## 结论

8/8 AC pass → `verification_state = passed` → 归档门可放行（P3 archive）。
