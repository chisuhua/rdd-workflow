# 验收报告 — lesson-mining-2026-12-31-每日会话教训候选-175-类-i19

- 角色：verifier（build 会话内角色内建验收，未派发 verifier 后端）
- 时间：2027-01-01
- 实现分支：`openspec/lesson-mining-2026-12-31-每日会话教训候选-175-类-i19`
- codebase_commit：`4fdd40e786f7b831c328599fdf69f42afa9ac5c8`（= 分支 tip = worktree HEAD）
- verdict cache：`.rddf/state/verifier/.ac-verdict-<change>.json`（schema v3，verification_state=passed）
- 已用轮次：1 / 3

## 判据来源

`openspec/changes/<change>/proposal.md` 的 `## Acceptance`（11 条，AC-1..AC-11）；
AC 文本指纹 `ca2a5585fbcd68607fff8e869770c256387bb4afb3d36692e3b15f79199ae46a`。

## 验证顺序与结果

1. 静态门：`./test.sh --gates` → **ALL PASSED**（隔离门 + ruff + mypy strict + doctor structural）
2. 单元：`./test.sh --unit` → **ALL PASSED**（修复了 golden snapshot 后；全量 4811+ passed）
3. 集成：`bats tests/integration/test_session_lesson_mining.bats` → **35/35 ok**（含 i19 新增 10 条）
4. 边界与错误路径：selftest.sh（rc=0，含 i19 夹具 1b~1f）+ 临时夹具逐条复核（见下表）
5. **全量回归门**：`./test.sh --full --regression` 首跑 1 处失败 →
   `tests/unit/test_generate_full_proposal_corpus.py::test_generated_output_matches_golden_snapshot`：
   失败原因 = planner 提交 `dbd67881` 扩充 i19 improvement 草稿后未刷新 corpus 快照（非本 change 引入）。
   按仓库约定运行 `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py` 刷新快照后，
   该测试 3 passed；重跑 `./test.sh --unit` → ALL PASSED。
6. 遗留清扫复核：见下

## 逐条判定

| AC | 判定 | 证据（工具 + 摘要） |
|---|---|---|
| AC-1 | pass | Bash：基线 `dbd67881` 脚本跑 i19 bun 夹具 → test_failure 2 类（s19#seq1 `0 fail` + s19#seq2 `2 fail`）；修复后 → 仅 s19#seq2 命中（why=bun 失败计数），绿跑不命中；bats line 793 ok |
| AC-2 | pass | Bash：基线同夹具 → s19b#seq1 源码片段命中「脚本语法/类型错误」；修复后源码片段不命中，traceback s19b#seq2 仍命中「Python 异常」；bats line 810 ok |
| AC-3 | pass | Bash：i19_perm.jsonl json 输出 → seq1（Permission denied: shell）/seq2（external_directory）why=治理边界拒绝、不在「权限拒绝」；seq3（EACCES）/seq4（chmod:）/seq5（`Permission denied: weird`）why=权限拒绝；seq6（治理边界+EACCES）→ 权限拒绝（真故障优先）；md 表行 7 行；bats line 829 ok |
| AC-4 | pass | Bash：`0 fail` + `not ok 1 x` 同文 → test_failure 客户端命中 why=bats 用例失败；`Permission denied: shell` + EACCES → 权限拒绝；`Permission denied: shell` + TypeError traceback → failure_signature 两条独立类（治理边界拒绝 + 脚本语法/类型错误）；bats line 829/1031 ok |
| AC-5 | pass | Bash：i19_toolerr.jsonl → seq1 evidence=`cat: /no/such/file: No such file or directory`（失败输出片段）；seq2 text="" → evidence=`bash -lc 'secret-cmd --flag'` 非空、why 含「无输出，回退输入」；AC-1 夹具 test_failure evidence 含命中行片段 `2 fail  9738 expect() calls`；bats line 866 ok |
| AC-6 | pass | Bash：i19_many.jsonl（45 类）--top 40 md → 表行 7 行匹配 DET_ROW；表外 `>` 开头说明行两处（tool_error/failure_signature）；`候选总数：` 出现 1 次；json `_meta` 7 检测器键全列 + `truncated` 布尔；bats line 884 ok |
| AC-7 | pass | Bash：`selftest.sh` rc=0（7 检测器 ✓ + i19 1b~1f）；`bats` 35/35 ok；`git diff dbd67881..HEAD -- selftest.sh bats` 仅新增行（`-` 行数 0）⇒ 既有断言（selftest:22/37-44/57、bats:15-18/74-80/698-700/713-720）逐字未改、未翻转 |
| AC-8 | pass | Bash：top=0 → 候选 0 / pre=45 / truncated=True；top=45 → truncated=False；top=-1 → 旧切片行为（44 条）未修；--min-count 2 → pre=3（过滤后）、输出 3；bats line 884/944 ok |
| AC-9 | pass | Bash：`git diff --name-only dbd67881..HEAD -- session_export.py mine_workflow_signals.py` 为空；`_is_text_kind` / `_is_subagent_user` 两函数与基线 diff 逐字一致；bats line 973 ok |
| AC-10 | pass | Bash：输入 JSONL sha256 前后一致；两次 `--out` 输出 `cmp` 逐字节一致；json 候选键集合不变（只顶层追加 `_meta`）；bats line 990 ok |
| AC-11 | pass | Bash：`grep -qF` 两文档（SKILL.md / README.md）均命中 `GOVERNANCE_BOUNDARY_MARKERS` / `Permission denied: shell` / `external_directory` / `治理边界拒绝` / `_meta` / `pre_truncation_classes` / `truncated` / `fail > 0`；bats line 1016 ok |

## 遗留清扫复核

- 新增 diff 无 `TODO`/`FIXME`/`XXX`/`breakpoint(`/`pdb`/临时调试日志（`git diff dbd67881..HEAD -- skills/session-lesson-mining tests/integration` 扫描；命中仅为夹具文本字段中的 `skip`/`fail` 字样，非测试 skip）。
- 新增用例无 `skip`；无未替换 mock；无临时 fallback 分支。
- worktree `git status --short` 干净；主仓改动仅本报告 / verifier 状态文件（gitignored）。
- 观察项（非阻塞，记录备查）：
  - 全量回归首跑失败的 golden snapshot 属 planner 提交遗漏刷新（已在本次 P2 提交 `4fdd40e7` 一并修复，非 i19 实现缺陷）。
  - `--top` 为负数的静默截断行为按 AC-8 明确不修。
  - 跨仓契约（`lesson-mining-submit-issue.py::DET_ROW` / `TOTAL`）未在本次改动范围内，md 契约由 AC-6 断言守住。

## 结论

11/11 AC pass → `verification_state = passed` → 归档门可放行（P3 archive）。
