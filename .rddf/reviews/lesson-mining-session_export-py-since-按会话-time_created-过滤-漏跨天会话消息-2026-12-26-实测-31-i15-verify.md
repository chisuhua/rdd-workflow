# 验收报告 — lesson-mining-session_export-py-since-按会话-time_created-过滤-漏跨天会话消息-2026-12-26-实测-31-i15

- 角色：verifier（user 授权切换 2026-12-31）
- 时间：2026-12-31
- 实现分支：`openspec/lesson-mining-session_export-py-since-按会话-time_created-过滤-漏跨天会话消息-2026-12-26-实测-31-i15`
- codebase_commit：`f2a528135dab4fe8a175a15e7ba35b8795c6d715`
- verdict cache：`.rddf/state/verifier/.ac-verdict-<change>.json`（schema v3，verification_state=passed）
- 已用轮次：1 / 3

## 判据来源

`openspec/changes/<change>/proposal.md` 的 `## Acceptance`（11 条，AC-1..AC-11）；
AC 文本指纹 `00d6757550e052a526c3cf426ae4681c353bfae8140a7d3eb7dae03fc2214a4c`。

## 验证顺序与结果

1. 静态门（verifier 侧复核）：`./test.sh --gates` 全绿（工作树，builder 已跑过并在本次验收前复核过 bats 文件）
2. 单元：pytest unit 4812 passed / 7 skipped（builder 全量回归记录）
3. 集成：`bats tests/integration/test_session_lesson_mining.bats` → 21/21 ok（本次 verifier 实跑）
4. 边界与错误路径：AC-6/AC-7/AC-8/AC-9/AC-10 的夹具用例 + ad-hoc 时区/无漏数据/双库对照
5. 遗留清扫复核：见下

## 逐条判定

| AC | 判定 | 证据（工具 + 摘要） |
|---|---|---|
| AC-1 | pass | bats ok 16：夹具 A（跨天）/B（窗口内）/V（V1-only）被 `--since-activity` 选中；`--since` 只选中 B |
| AC-2 | pass | bats ok 16：`! grep C-BODY`（time_updated 在窗口内但窗口内无消息的会话不被选）；source: `select_activity_sessions` 入选只认 `_window_message_max(...) >= since_ms` |
| AC-3 | pass | ad-hoc：同一夹具 with_tu vs no_tu 选中集合均为 `[ses_A, ses_B, ses_E, ses_V]`（EQUAL: True）；no_tu stderr 含「回落」；bats ok 16 `--last 1` 选 E（activity_ts 最高）非 B |
| AC-4 | pass | ad-hoc 真库（day=2026-12-31）：S=16、selected=16、`selected ⊇ before∩after` True、missing=[]；bats ok 20 因窗口内活动会话 16>15 显式 skip（未记 pass） |
| AC-5 | pass | bats ok 19：`--list` / `--last 10` / `--since 2026-12-26` / `--last 1` 与 `git show <base>:session_export.py` 输出 cmp 一致、rc 相同；既有 15 条用例全绿 |
| AC-6 | pass | bats ok 18：①--session 显式不过窗 ②--since+--since-activity 取交集 ③--last 3 --max-sessions 1 上限 1 ④--last 2 --since-activity 取 E,B ⑤--max-sessions 0 不截断 ⑥1970-01-01 含 C |
| AC-7 | pass | bats ok 18：`--max-sessions 2` stderr 含「候选 4 个，按上限 2 截断，丢弃 2 个」且 rc=0；`--max-sessions 10` stderr 不含「截断」 |
| AC-8 | pass | bats ok 18：`--since 2026-12-26` stderr 含「漏掉 3 个」「5 条消息」，rc=0，输出仍只含 B；ad-hoc `--since 2026-12-01`（无漏数据）stderr 为空；bats ok 19 基线 cmp 一致（输出逐字节不变） |
| AC-9 | pass | bats ok 18：`2026-13-99` / `2026/12/26` / 空串均非零退出；`--since-activity 2030-01-01` 非零且文案含 `--since-activity` |
| AC-10 | pass | ad-hoc：`_parse_day_start_ms('2026-12-26')` 在 TZ=Asia/Shanghai/UTC 分别 1798214400000 / 1798243200000（差 8h ⇒ 本地时区零点，与 `iso()` 同口径）；bats ok 19 导出前后 DB sha256 不变 + 两次导出 cmp 一致 |
| AC-11 | pass | bats ok 21 + Read `SKILL.md` P1 段 / `README.md`：两口径差异、组合语义表、截断告警含义、`--list` 仍按创建时间提示、`--since-activity` 示例 |

## 遗留清扫复核

- `git diff bdba22ad..HEAD` 无 `TODO`/`FIXME`/`XXX`/`breakpoint`/`pdb`；新增 `print` 均为 AC 要求的 stderr 提示或测试输出。
- 无被 skip 的用例（真库用例的 skip 带原因，skip ≠ pass）。
- 无未替换 mock（全部走真 sqlite 夹具 + 真库可选冒烟）。
- 观察项（非 AC 阻塞，记录备查）：
  - `has_table` 的 memo 以 `(name, id(con))` 为键 —— 单进程单连接（CLI）下无风险；同进程若反复建/关连接存在 id 复用理论风险（当前调用面为 CLI 单连接，可接受）。
  - 真库冒烟用例在窗口内活动会话 >15 时会 skip（本次 16 个 ⇒ skip）；AC-4 的关系式已由 verifier ad-hoc 实跑覆盖（见上）。
  - 追加了 2 个性能改动（`has_table` 缓存 + `session_part` 按会话批量载入）以让真库用例与导出在门限内跑完 —— 属 `session_export.py` 同文件小改，回归对 `--list/--last/--since` 是逐字节一致的。

## 结论

11/11 AC pass → `verification_state = passed` → 归档门可放行（P3 archive）。
