# Plan: mine_lessons 扫描面按 kind 收窄 + user_correction 排除子代理会话

## Goal
修 `mine_lessons.py` 的 `self_correction` / `guard_selfhit` 把 `kind=tool` 输出当模型自述（`role` 相同、
缺 `kind` 过滤）与 `user_correction` 把子代理任务 prompt 当用户纠正；导出记录追加会话级
`parent_session_id` 字段（缺列守卫降级），旧 JSONL 用文本前缀兜底。

## Scope
- `skills/session-lesson-mining/scripts/mine_lessons.py`
- `skills/session-lesson-mining/scripts/session_export.py`
- `skills/session-lesson-mining/scripts/selftest.sh`
- `tests/integration/test_session_lesson_mining.bats`
- `skills/session-lesson-mining/SKILL.md`
- `skills/session-lesson-mining/README.md`

## Out of Scope
- 不改检测器正则 / `DETECTORS` 清单 / `aggregate()` 聚合口径
- 不改导出器时间窗筛选（`--since-activity` 等 i15 已落地部分）
- 不处理根会话内机器生成 prompt（delegate 委托简报 / handoff prompt）
- 不改 `--list` 输出格式；不给 JSONL 加 schema 版本字段

### Task 1: kind 收窄（`self_correction` / `guard_selfhit` 只扫 text/reasoning）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/mine_lessons.py`
- Test: `tests/integration/test_session_lesson_mining.bats`

**Step 1: Write the failing test**
- 夹具：`role=assistant, kind=tool` 行含「误报」「假绿」「我漏了」；`kind=text` 与 `kind=reasoning` 正例行（**不同命中词**，因聚合键只有 `why`）⇒ 断言 `--format json --min-count 1 --top 1000` 下 `guard_selfhit` / `self_correction` 对 tool 行零命中、对正例行命中；`--format md` 检测器表仍列 7 个检测器。
- 夹具：assistant 行**无 `kind` 键** ⇒ 按 `text` 处理仍命中。

**Step 2: Run test to verify it fails**
- Run: `bats -f "kind 收窄" tests/integration/test_session_lesson_mining.bats`
- Expected: FAIL

**Step 3: Write minimal implementation**
- `mine_lessons.py` `:143` 的 assistant 分支条件改为 `rec.get("role") == "assistant" and (rec.get("kind") or "text") in ("text", "reasoning") and text`

**Step 4: Run test to verify it passes**
- Run: same
- Expected: PASS

**Step 5: Commit**
- `fix(session-lesson-mining): scope self_correction/guard_selfhit to text|reasoning kinds`

### Task 2: `session_export.py` 追加 `parent_session_id` 字段（`_has_column` 守卫）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/session_export.py`
- Test: `tests/integration/test_session_lesson_mining.bats`

**Step 1: Write the failing test**
- 夹具 V2 / V1 带 `parent_id` 列：`parent_id` 非空会话的记录 `parent_session_id` == 该 id；`NULL` / `""` / 根会话 ⇒ `""`。
- 夹具**不带** `parent_id` 列（既有夹具形态）：导出退出码 0，每行 `parent_session_id == ""`（不抛 `OperationalError`）。
- 既有字段集合 ⊇ 原字段集合（仅追加）；`session_export.py` 头部 JSONL 形状说明含 `parent_session_id`。

**Step 2: Run test to verify it fails**
- Run: `bats -f "parent_session_id" tests/integration/test_session_lesson_mining.bats`
- Expected: FAIL

**Step 3: Write minimal implementation**
- 探测列（复用既有 `_has_column(con, table, "parent_id")`），取会话 `parent_id`（V2: `session_v2`；V1: `session`）；
  `NULL` / `""` / 缺列 ⇒ `""`；在 `export_v2` / `export_v1` 每条记录追加 `parent_session_id`；
  更新文件头 `:14-19` 的 JSONL 形状说明。

**Step 4: Run test to verify it passes**
- Run: same
- Expected: PASS

**Step 5: Commit**
- `feat(session-lesson-mining): export parent_session_id per record (guarded column probe)`

### Task 3: `user_correction` 排除子代理会话（单点函数 + 前缀兜底）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/mine_lessons.py`
- Test: `tests/integration/test_session_lesson_mining.bats`

**Step 1: Write the failing test**
- 夹具：`parent_session_id` 非空的 user 记录（含「重新」「不对」）⇒ 不产生 `user_correction`；`parent_session_id` 为 `""` / `null` 的同类记录 ⇒ 命中。
- 夹具：无 `parent_session_id` 键、文本以 `You are a subagent spawned`（含前导空白变体）开头 ⇒ 不命中；无该键、普通文本含「不对」⇒ 命中。
- 夹具：混合新旧格式逐行判定；`parent_session_id` 为数字 / `null` 不抛异常；空输入退出码不变。

**Step 2: Run test to verify it fails**
- Run: `bats -f "subagent" tests/integration/test_session_lesson_mining.bats`
- Expected: FAIL

**Step 3: Write minimal implementation**
- `mine_lessons.py` 加常量 `SUBAGENT_PREFIX = "You are a subagent spawned"` 与函数 `_is_subagent_user(rec)`：
  `"parent_session_id" in rec` ⇒ `bool(rec.get("parent_session_id"))`；否则 `text.lstrip().startswith(SUBAGENT_PREFIX)`。
- `:135` 的 user 分支加 `not _is_subagent_user(rec)`。

**Step 4: Run test to verify it passes**
- Run: same
- Expected: PASS

**Step 5: Commit**
- `fix(session-lesson-mining): exclude subagent-session prompts from user_correction`

### Task 4: 不回归适配 + selftest + 文档

**Files:**
- Modify: `skills/session-lesson-mining/scripts/selftest.sh`
- Modify: `tests/integration/test_session_lesson_mining.bats`
- Modify: `skills/session-lesson-mining/SKILL.md`
- Modify: `skills/session-lesson-mining/README.md`

**Step 1: Write the failing test**
- 既有「`--since`/`--list`/`--last` 与基线脚本逐字节一致」用例改写：`--list` 保持 `cmp`；
  `--since` / `--last` 改「逐行 `json.loads` → `pop("parent_session_id")` → 与基线逐行 dict 相等」；
  基线脚本取固定 commit sha（`git show <sha>:…`），不再用 `merge-base HEAD master`（合入后自比退化）。
- 文档断言（grep 字段名 / 常量名 / 判定口径段标题）：`parent_session_id`、`You are a subagent spawned`。
- `selftest.sh` 加 tool 行含纠正词不命中 / text+reasoning 正例命中 / `parent_session_id` 与前缀排除用例。

**Step 2: Run test to verify it fails**
- Run: `bats tests/integration/test_session_lesson_mining.bats`
- Expected: FAIL（新断言 / 文档未满足）

**Step 3: Write minimal implementation**
- 更新 `SKILL.md`（检测器表 + 判定口径段 + JSONL 字段说明）与 `README.md`；
- 改写既有基线对照用例与 selftest 用例。

**Step 4: Run test to verify it passes**
- Run: `bats tests/integration/test_session_lesson_mining.bats`
- Expected: PASS

**Step 5: Commit**
- `test(session-lesson-mining): cover kind/parent filters + adapt baseline compare + docs`
