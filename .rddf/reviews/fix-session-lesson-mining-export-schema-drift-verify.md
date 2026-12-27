# fix-session-lesson-mining-export-schema-drift — 验收报告

> 验收角色：verifier（主会话，role `general`）
> 验收对象：分支 `openspec/fix-session-lesson-mining-export-schema-drift` 的 tip `fa300e406b9e7b6e295465bf13f8c1513faf65ba`（已合入 master）
> 已用轮次：**1 / 3**（`RDDF_VERIFIER_MAX_LOOPS`）
> 记账落点：`.rddf/state/verifier/.ac-verdict-fix-session-lesson-mining-export-schema-drift.json`
> （`schema_version: 3`、`verification_state: passed`、`failed_acs: []`、`ac_fingerprint: 026d1e3f…`）
> 共享审计 `.rddf/state/verifier/.ac-verification.jsonl` 已追加 1 行。
> 完整性校验：`--validate-cache-for-archive` ⇒ `{"complete": true, "problems": []}`；`is_cache_fresh` ⇒ True。

## 零、AC 文本修订记录（验收前）

AC-2 原锚点 `ses_df1a2ace3ffeT461zmSDEt8mxf` 被标为「内联形状 / 修前 95 行不回归」，实施阶段实测它是
**2026-11-24 切换窗口内的混合形状**（`session_message` 690 行：assistant 614 = 内联 60 + 仅
`session_part` 553 + 既无 1；`session_part` 1295 行 = text 272 / reasoning 406 / tool 617）——
修前 95 行 = 14 user + 81 内联 part，修后 984 行 = 95 + `session_part` 新增 889 行（旧 95 行全保留）。
「= 95」与「内联 ∪ `session_part`」的修复目标互斥 ⇒ 经 `rddf feedback add --from rdd-builder --kind
needs-revision` 落 `feedback-20261227-001` 并 `rddf feedback resolve`，把 AC-2 改写为：
① 无 `session_part` 行的内联形状会话（如 `ses_e00cbde33ffe8vDRD6XSllTF4p`）导出输出与修前**逐字节一致**
（实测新旧均 58 行、byte-identical）；② 混合形状会话 `ses_df1a2ace…` 修前 95 行全部保留且行数增至
**984**。improvement 的关键场景 / 验收段与 `tests/fixtures/proposals_corpus_snapshot.json` 同步更新。
（本报告按修订后的 AC 判定。）

## 一、判据来源

- 优先级 2：`openspec/changes/fix-session-lesson-mining-export-schema-drift/proposal.md` 的
  `## Acceptance` 12 条（与 `.rddf/improvements/fix-session-lesson-mining-export-schema-drift.md`
  的 `## Acceptance` 一致；AC-2 为 `feedback-20261227-001` 修订后的文本）。
- 优先级 1（用户口头）：连续推进到验收归档；`git push` 仍需用户确认。

## 二、逐条判定

| AC | 判定 | 关键证据（工具可复核） |
|---|---|---|
| AC-1 最新含 `session_part` 会话：`kind=="tool"` 行数 == `session_part` `type=="tool"` 行数 | **pass** | 真库实测 `ses_d4a01032dffeIu66TwChR17qsg`（最新含 `session_part` 行）：`session_export.py --session … --max-text 0` ⇒ `lines=479, tool_out=464`；`select count(*) from session_part where session_id='ses_d4a01032…' and type='tool'` ⇒ `464`（相等）。bats 分离表夹具断言 `len(tools)==2`（== 夹具 `session_part` tool 行数），`ok 6` |
| AC-2 内联形状逐字节不回归 + 混合形状旧行全保留增至 984 | **pass** | 内联形状 `ses_e00cbde33ffe8vDRD6XSllTF4p`：修前导出器（`git show fa300e40^:…/session_export.py`）与修后输出均 58 行，`byte-identical: True`；混合形状 `ses_df1a2ace3ffeT461zmSDEt8mxf`：修前 95 行、修后 984 行，`old preserved: 95/95`（+889 行来自 `session_part`） |
| AC-3 V1-only 会话导出行数 > 0 | **pass** | 真库 `ses_ecfeb00c2ffeywHOIh4m0G1N3f`（V1 `part` 5 行 / `message` 2 行）：`导出 2 行`（text×2；step-start/step-finish 非正文、reasoning 默认排除）；bats `按会话探测形状（V1-only 会话可导出…）` `ok 10` 断言 `V1-BODY` 在输出中 |
| AC-4 `--list` / `--last` / `--since` 均列出 V1-only 会话 | **pass** | bats `list_sessions 列出 V1-only 会话（--list / --last / --since）` `ok 9`：`--list` 含 `ses_v1x`；`--last 10` / `--since 1970-01-01` 输出含 `v1 hi` |
| AC-5 混批次三形状各自导出、行数和相等 | **pass** | bats `按会话探测形状（…混批次三形状各自导出）` `ok 10`：一次命令传 inline+sep+V1 三 id ⇒ 3 行 == 各自单会话 1+1+1；真库混批次 `ses_df1a2ace(984) + ses_d4a01032(351) + ses_ecfeb00c(2)` ⇒ `lines=1337`（=984+351+2） |
| AC-6 有 `session_message` 行却只剩 user 行/0 行 ⇒ 非零 + stderr 告警 | **pass** | 实现 `_silent_empty()` + `main()` 静默守卫；bats `session_message 有行但导出只剩 user 行 ⇒ 非零退出 + stderr 告警` `ok 8`（`status != 0` + stderr 含「只导出 user / 会话 ses_s」） |
| AC-7 真库冒烟 bats（`--db`/`OPENCODE_DB`、不硬编码、skip+原因） | **pass** | `tests/integration/test_session_lesson_mining.bats:21-48`：`DB="${OPENCODE_DB:-${XDG_DATA_HOME:-$HOME/.local/share}/opencode/opencode.db}"`，`[ -f "$DB" ] || skip "真库不存在：$DB（skip ≠ pass）"`；无含 `session_part` 会话 ⇒ `skip "真库中无含 session_part 行的会话"`；选「最新含 `session_part` 行的会话」断言 `LINES > USERS`；实跑 `ok 2` |
| AC-8 `selftest.sh` 分离表夹具 + 断言（user/status/error/exit/中段）+ 既有内联与 7 检测器保留 | **pass** | `bash skills/session-lesson-mining/scripts/selftest.sh`：7 检测器 ✓ / 干净会话不误报 ✓ / exporter ✓ / `--max-text 0` 不截断 ✓ / `✓ exporter（分离表形状）：…` ⇒ `自测通过`；bats `挖掘器/导出器自测通过` `ok 1`（逐一断言 7 检测器名出现） |
| AC-9 只读（DB 字节不变）+ 幂等（两次输出逐字节一致） | **pass** | bats `坏输入不静默（缺列 / 畸形 JSON）+ 只读 + 幂等` `ok 7`：`sha256sum` 导出前后相同（`BEFORE == AFTER`），`cmp` 两次输出一致；实现 `connect()` 恒 `mode=ro` |
| AC-10 同 message 内联 + `session_part` 不重复（去重键 `(message_id, ordinal)`） | **pass** | bats `V2 导出 session_part 分离表（tool status/exit/error）且同 ordinal 不重复` `ok 6`：fixture 同 message 有内联 `content[0]` INLINE-TEXT 与 `session_part` ordinal 0 PART-TEXT ⇒ `PART-TEXT` 计数 1、`INLINE-TEXT` 计数 0（`_message_parts` 按 ordinal 合并） |
| AC-11 坏输入不静默（DB 打不开 / 缺列 / 畸形 JSON） | **pass** | bats `ok 7`：① 不存在的 DB ⇒ `status != 0` + `找不到会话库`；② `session_message` 缺 `type` 列 ⇒ `status != 0` + `会话库读取失败`（`sqlite3.Error` 捕获）；③ `session_part.data` 畸形 JSON ⇒ `status != 0` + `会话数据畸形`（`json.JSONDecodeError` 捕获） |
| AC-12 含工具错误的近期会话 ⇒ `mine_lessons.py` ≥ 1 条 `tool_error` | **pass** | bats `真库端到端：近期工具错误会话导出后 mine_lessons 出 ≥1 tool_error` `ok 3`：选近 200 条消息投影中含工具错误（`status=='error'` 或 `exit!=0`）的会话 ⇒ 导出 ⇒ `mine_lessons.py --detector tool_error --format json --out hits` ⇒ `len(hits["tool_error"]) >= 1` |

## 三、失败项与路由建议

无失败项（12/12 pass）。AC-2 的文本勘误已在实施阶段经 `rddf feedback` 落账（`feedback-20261227-001`，
resolved），验收按修订后文本判定。

## 四、遗留清扫复核（验证顺序第 5 步）

- 本次改动文件（`session_export.py` / `selftest.sh` / `test_session_lesson_mining.bats` /
  `SKILL.md` / `README.md`）grep `TODO|FIXME|XXX|HACK|breakpoint|pdb` ⇒ 无；`print(` 仅命中既有
  stderr/stdout 用户可读消息与测试夹具输出，无临时调试日志。
- 无注释掉的代码块、无未替换的 mock、无被 skip 的测试（bats 里 `skip` 仅真库缺失分支，
  且写明原因 `skip ≠ pass`）。
- 无半截实现：8 个 task 全勾（`tasks.md` 8/8），`phase2_5_review.sh` 报 `实现状态：tasks 8/8（已完成）`。
- 验证顺序 1–3 已跑：`bats tests/integration/test_session_lesson_mining.bats` 10/10 绿；
  `bash skills/session-lesson-mining/scripts/selftest.sh` 绿；归档前全量回归
  `./test.sh --full --regression` ⇒ `新增失败: 0` / `✅ ALL PASSED`（EXIT=0；已知失败 4 条为基线）。
- 范围外观察：全量回归中 `test_rdd_boot_brief_rename.bats` 的 `install.sh --global` 沙箱测试会经
  `$HOME/.agents/skills/_lib` symlink（指向仓内 `_lib`）把 `skills/_lib/{orchestrator_entry.sh,post_flow_wrap.sh}`
  写回仓内 `_lib/`（`cp -f` 穿过 symlink），导致 `_lib/post_flow_wrap.sh` 被脏写 —— 与本次 change 无关，
  已 `git checkout --` 还原、未纳入提交（不在本 change 范围，仅记录）。

## 五、已用轮次

1 / 3。
