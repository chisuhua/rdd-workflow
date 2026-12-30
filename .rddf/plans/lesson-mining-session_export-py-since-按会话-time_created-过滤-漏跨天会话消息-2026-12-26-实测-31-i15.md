# Plan: session_export 活动时间筛选（--since-activity）+ 截断/漏数据止血

## Goal
修复 `session_export.py` 按会话创建时间筛选导致的静默漏数据：新增 `--since-activity`（按窗口内消息活动选会话）、修正先筛后截、旧 `--since` 路径漏数据 stderr 提示，并补齐回归/文档。

## Scope
- `skills/session-lesson-mining/scripts/session_export.py`
- `skills/session-lesson-mining/scripts/selftest.sh`（如需夹具/自测覆盖）
- `tests/integration/test_session_lesson_mining.bats`
- `skills/session-lesson-mining/SKILL.md`
- `skills/session-lesson-mining/README.md`

## Out of Scope
- 不改 `--since` 语义（仍按创建时间）
- 不改 `--list` 口径
- 不按 `time_archived` 过滤
- 不改 `mine_lessons.py`
- 不改会话库（只读）

### Task 1: 定义活动口径与参数解析

**Files:**
- Modify: `skills/session-lesson-mining/scripts/session_export.py`
- Test: `tests/integration/test_session_lesson_mining.bats`

**Step 1: Write the failing test**
- 新增 bats 用例骨架：`--since-activity` 参数可被解析；非法日期（`2026-13-99`/`2026/12/26`/空串）报错且非零退出；`--max-sessions 0` 被接受。

**Step 2: Run test to verify it fails**
- Run: `bats -f "since-activity" tests/integration/test_session_lesson_mining.bats`
- Expected: FAIL（参数/行为未实现）

**Step 3: Write minimal implementation**
- argparse 增加 `--since-activity`（YYYY-MM-DD）与 `--max-sessions`（默认 500，0=不截断）。
- 增加日期校验函数：本地时区当日 00:00:00 epoch ms；非法值 `sys.exit`/argparse error（非零）。

**Step 4: Run test to verify it passes**
- Run: same
- Expected: PASS

**Step 5: Commit**
- `test(session-lesson-mining): add since-activity arg validation cases`

### Task 2: 实现活动时间选会话（先筛后截）与回落

**Files:**
- Modify: `skills/session-lesson-mining/scripts/session_export.py`
- Test: `tests/integration/test_session_lesson_mining.bats`

**Step 1: Write the failing test**
- 夹具 A（创建于窗口前，窗口内有消息）/B（窗口内创建+消息）/V（V1-only，窗口内有消息）=> `--since-activity` 选中 A,B,V；`--since` 只选 B。
- 夹具 C：`time_updated` 在窗口内但窗口内无消息 => 不选中。
- 缺 `time_updated` 列夹具：不崩，stderr 含回落提示，结果按消息时间。

**Step 2: Run test to verify it fails**
- Run: `bats -f "activity|V1-only" tests/integration/test_session_lesson_mining.bats`
- Expected: FAIL

**Step 3: Write minimal implementation**
- 用 `PRAGMA table_info` 探测 `session_v2.time_updated` / V1 表存在。
- 一次性聚合每会话最大消息时间（`session_message` / `message`）+ 会话 `time_updated`（可用时）合成 `activity_ts`。
- 入选判据：窗口内存在消息（V1 用 message.time_created）。`time_updated` 仅排序键。
- `--since-activity` 路径：先筛后截；排序键 `activity_ts` 倒序；`--max-sessions 0` 不截断。
- 组合语义：`--session` 显式不过窗；`--since`+`--since-activity` 取交集；`--last`+`--since-activity` 先筛再取前 N；`--last`+`--max-sessions` 取 min。

**Step 4: Run test to verify it passes**
- Run: same
- Expected: PASS

**Step 5: Commit**
- `fix(session-lesson-mining): select sessions by activity window`

### Task 3: 截断告警与 --since 漏数据止血

**Files:**
- Modify: `skills/session-lesson-mining/scripts/session_export.py`
- Test: `tests/integration/test_session_lesson_mining.bats`

**Step 1: Write the failing test**
- 候选 > 上限时 stderr 含固定句式“候选 N 个，按上限 M 截断，丢弃 K 个”，退出码 0。
- `--since` 路径存在“窗口内有消息但创建时间早于窗口”的会话时 stderr 提示；输出/退出码不变；无漏数据时不提示。

**Step 2: Run test to verify it fails**
- Run: `bats -f "truncate|漏数据" tests/integration/test_session_lesson_mining.bats`
- Expected: FAIL

**Step 3: Write minimal implementation**
- 截断时打印固定句式（N/M/K）。
- `--since` 路径检测漏选会话（有窗口内消息但创建时间 < 窗口）并打印 stderr 提示，不改 payload/exit code。

**Step 4: Run test to verify it passes**
- Run: same
- Expected: PASS

**Step 5: Commit**
- `fix(session-lesson-mining): warn on truncation and since-window leaks`

### Task 4: 回归/只读幂等/文档

**Files:**
- Modify: `tests/integration/test_session_lesson_mining.bats`
- Modify: `skills/session-lesson-mining/SKILL.md`
- Modify: `skills/session-lesson-mining/README.md`
- Test: `tests/integration/test_session_lesson_mining.bats`

**Step 1: Write the failing test**
- 新增回归断言：既有 `--since`/`--list`/`--last` 行为不回归（固定夹具与 baseline 对照）；只读（DB 字节不变）；同输入两次导出逐字节一致。
- 文档断言：SKILL.md/README 含 `--since-activity`、组合语义/口径差异、`--list` 仍按创建时间提示。

**Step 2: Run test to verify it fails**
- Run: `bats -f "session-lesson-mining" tests/integration/test_session_lesson_mining.bats`
- Expected: FAIL（文档/新断言未满足）

**Step 3: Write minimal implementation**
- 更新 SKILL.md P0/P1 段落与 README 能力表/示例。
- 调整自测/测试夹具使覆盖 AC-1..AC-11（真库冒烟保持 skip+原因）。

**Step 4: Run test to verify it passes**
- Run: `bats tests/integration/test_session_lesson_mining.bats`
- Expected: PASS

**Step 5: Commit**
- `docs(session-lesson-mining): document activity-window export semantics`
