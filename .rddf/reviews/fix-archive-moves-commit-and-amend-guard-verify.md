# 验收报告 —— fix-archive-moves-commit-and-amend-guard

- **验收角色**: verifier（本会话 `ses_d330df247ffelWHypS0V5TGokY`，by=user）
- **验收时间**: 2027-01-01
- **实现锚点（分支 tip）**: `ebee5e3012aabd7c5a7103b8c8ef8c7f577f8f46`
- **已合入 master**: `d00b4934`（merge --no-ff，P3 合入门要求）
- **verdict cache**: `.rddf/state/verifier/.ac-verdict-fix-archive-moves-commit-and-amend-guard.json`（schema v3，`verification_state: passed`，`failed_acs: []`，`is_cache_fresh` 实测 True）
- **已用轮次**: 1 / 3（`RDDF_VERIFIER_MAX_LOOPS=3`）

## 判据来源（按优先级）

1. `openspec/changes/fix-archive-moves-commit-and-amend-guard/proposal.md` 的 `## Acceptance` 段 —— **14 条 AC**（`ac_fingerprint`: `faea3ef2bad10624433832c8293ae5b0af82f07b316d5244fd89c8ce79eebea0`）
2. `openspec/changes/<name>/specs/archive-auto-commit/spec.md` 的 delta（3 条 MODIFIED 语义要求）
3. commit `ebee5e30` 的承诺行为

无冲突（第 1 项完整存在）。

## 逐条判定

| AC | 判定 | 置信 | 关键证据（工具） |
|---|---|---|---|
| AC-1 | pass | 0.95 | `bats tests/integration/test_commit_archive_moves.bats` → `ok 6`（change dir never tracked）；变异体（pre-change `archive.sh`）→ `not ok 6` |
| AC-2 | pass | 0.90 | 同上 → `ok 8`（gitignored archive path → 点名路径）；`Read _lib/archive.sh:1937-1948`（归档目的地被 ignore ⇒ 致命 + 点名） |
| AC-3 | pass | 0.90 | 同上 → `ok 7`（无 openspec/specs/ 仍提交）+ `ok 13`（无关 active change 的脏文件不在归档提交内） |
| AC-4 | pass | 0.90 | `bats tests/integration/test_archive_amend_guard.bats` → `ok 1`（归档提交缺席 ⇒ 上一提交 SHA 不变 + 独立提交 `chore(archive-residue)`）；变异体 → `not ok 1` |
| AC-5 | pass | 0.90 | 同上 → `ok 3`（空索引 ⇒ 不 amend，HEAD SHA 不变）；`Read _archive_amend_guard`（`git diff --cached --quiet` 退出码 0 ⇒ return） |
| AC-6 | pass | 0.85 | 同上 → `ok 5`（overwrite 模式写入新 sha）；`bats test_lightweight_branch_and_archive.bats` → `ok 15`（断言 `archive_commit_sha == git rev-parse master`） |
| AC-7 | pass | 0.85 | `Grep` 三采集点均在：`_lib/archive.sh:1645-1652` / `_lib/quick_closeout.sh:353-361` / `skills/rdd-builder/scripts/phase3_archive.sh:303-309`；`ok 7`（quick_closeout subshell 捕获） |
| AC-8 | pass | 0.95 | `bats test_commit_archive_moves.bats` → `ok 11`（调用方 CWD 是子目录时判定 main_root）；`Read archive.sh:1950-1955`（`git -C "$main_root"` 与 `cd` 成对） |
| AC-9 | pass | 0.90 | `ok 12`（源码级守卫：三连 pathspec 字面量已消失）+ `ok 13`（行为级隔离）；**变异测试**（见下）证实判别力 |
| AC-10 | pass | 0.85 | `amend_guard` `ok 4`（SKIP + 有 staged 残留 ⇒ 既有提交 SHA 不变）；`test_commit_archive_moves` `ok 2` / `ok 10`；`Read archive.sh:1916-1919`（SKIP 早返回，零 git 操作） |
| AC-11 | pass | 0.85 | `bats test_archive_with_openspec_tracked_false.bats` 10/10 PASS（含 `ok 9` false 分支无 `commit_archive_moves` 调用）；phase3 / quick_closeout 的新逻辑同受 `tracked` 条件门控 |
| AC-12 | pass | 0.90 | `bats test_lightweight_branch_and_archive.bats` → `ok 16`（cleanup 后 `git diff --cached --name-only` 为空，且删除进了 `archive(demo)` 提交） |
| AC-13 | pass | 0.80 | `test_commit_archive_moves` `ok 6` 断言归档后 `git status --porcelain` 为空；例外已写明（proposal §Impact 已知限制 ③ / improvement:230：「归档目录被 `.gitignore` 覆盖的项目拿不到『工作区干净』」） |
| AC-14 | pass | 0.90 | 4 个受影响既有套件 `1..30` 全绿（sibling / cleanup_hook / cleanup_changes / cleanup_e2e）；`grep -rn 'chore(post-archive)' tests/ \| wc -l` = **10**（未被触碰）；`test_commit_archive_moves` 13/13 |

**汇总**：14 / 14 pass，0 fail，0 partial。

### AC-9 判别力自证（变异测试，只读副本）

verifier 不改实现 ⇒ 在 `/tmp/opencode/mut` 的**副本**里把 `_lib/archive.sh` 换回改动前版本（`git show ebee5e30~1:_lib/archive.sh`），跑本次新增用例：

```
tests/integration/test_commit_archive_moves.bats:    not ok 6,7,8,9,12,13
tests/integration/test_archive_amend_guard.bats:     not ok 1,2,3,4,7
```

⇒ 「删掉逐路径容错 ⇒ AC-1/2/3 变红」「删掉 amend 守卫 ⇒ AC-4 变红」两条均成立。
（变异体落在 /tmp，未触碰仓库实现。）

## 失败项与路由建议

**无失败项**，无需路由回 builder / planner。

## 遗留清扫复核（verifier 契约第 5 步）

| 检查 | 结果 |
|---|---|
| 本次 diff 新增 TODO / FIXME / XXX | 0（`git diff` 扫 `^\+.*(TODO\|FIXME\|XXX)` 为空） |
| 半截实现 / 注释掉的代码 | 无（逐文件核对 diff） |
| 临时调试日志（`DBG` 等） | 0（构造用例时临时注入过，已 `git checkout` 回滚并确认 grep 为空） |
| 被 skip 的测试 | 0（`grep skip` 在两个新增/改动测试文件为空） |
| 未替换的 mock / 临时 fallback | 无（新增用例均为真 git 沙箱夹具，无 mock） |
| 残余临时文件 | `/tmp/opencode/...` 仅 scratch，不在仓库内 |
| 工作区脏文件 | 仅 1 个**非本次**未跟踪文件：`.rddf/reviews/lesson-mining-…-i19-verify.md`（并行会话产物，verifier 不触碰） |

## 备注（verifier 观察，非阻断）

1. **既有缺陷被顺带修复**：`mark_iteration_archived` / `_qc_iteration_closeout` 的 `sys.path` 在 linked worktree 下会回落到主仓副本（插入的是 `_LIB_DIR/../..` 而非含 `skills/` 的包根）。本次因新增 kwarg 才暴露（TypeError），已在同一提交里改为前置包根。这不是 AC 的一部分，记录备查。
2. **`openspec/changes/` 在本仓被 `.gitignore`**（`git.openspec_tracked: false`）⇒ change 工件本身不入库；P2 由 `_carry_artifacts` 搬进 worktree。这是既有约定，不是缺失。
3. **实现文档中的 AC-13 例外**写在 proposal §Impact 与 improvement 的已知限制条（无独立设计文档条目）—— 判 pass（可查见），confidence 记 0.80。
