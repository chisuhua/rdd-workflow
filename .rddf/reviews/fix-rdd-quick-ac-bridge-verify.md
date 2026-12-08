# fix-rdd-quick-ac-bridge — 验收报告（rdd-quick 旁路）

- **路径**：rdd-quick mode a（rdd-builder P0 选项 5 派发）
- **AC 来源**：`.rddf/plans/quick-fix-rdd-quick-ac-bridge.md` 的 `## Acceptance`（4 条）
- **实现锚点**：`98210c92`
- **判定**：**4 pass / 0 fail / 0 partial**
- **已用轮次**：1

## 流程留痕（固定三行，per metis 建议 15）

- **起草者**：builder（代 planner）· 2026-12-08
- **批准人**：用户 · 2026-12-08 · 口令原文「按你推荐的路径实施」
- **写入者**：builder（`improvement-approved.md` 的批准行与 `.planner-handoff.json` 的 `awaiting_builder` 由 builder 写；后者会被下一次 planner stage exit 整文件重写，故留痕以本报告为准）

## 逐条判定

| AC | 判定 | 证据 |
|---|---|---|
| AC-1 AC 正则两态 | pass | `bats test_rdd_quick_verifier_compat.bats` 第 7 条：混写 `- [ ]` / `- [x]` / `- [X]` ⇒ 同步 3 条、段内全 `- [ ]`、原文勾选态不残留。改前该用例红（同步 0 条） |
| AC-2 消费端可达 + 负控制 | pass | 第 8 条：同步后 `_lib.verifier.protocol.parse_acs` 返回 2 条且 description 非空。**负控制**：旧正则对 `## Acceptance (from rdd-quick plan)` 命中 0、新正则命中 1 ⇒ 判据有判别力 |
| AC-3 幂等到字节 | pass | 第 9 条：连跑两次 `sha256(proposal.md)` 一致；既有 6 条（含精确段头计数）全绿 |
| AC-4 不回归 + 锁 | pass | `--gates` + `--quick` 全绿；quick 四 bats 9/2/28/6/16 全绿；`check_test_isolation.sh` 通过；`test_rdd_quick_isolation.bats`（sha256 锁）无失败 |

## 实施期发现（已修，值得记）

`Generated:` 的保留用 `rf"{header}.*?^Generated: (.+)$"` + `DOTALL` 捕获 —— `.+` 在 DOTALL 下跨行，把时间戳之后的**整段**都当成 timestamp 回写，导致第二次同步反而产生重复块。改用 `([^\n]+)$`。这个 bug 是被 AC-3 的**字节幂等**断言抓出来的（原先只断言「标记不重复」的话不会暴露）。

## 遗留清扫（本次范围内）

- 无新增 TODO / FIXME / 注释掉的代码 / 临时日志；无 skip 的测试。
- `skills/rdd-quick/scripts/sync_ac_to_proposal.py` 的 docstring 仍写「appends ... segment」，与「幂等替换」语义一致，无需改。
- 未动锁定文件（`_lib/archive.sh` / `select_worktree.sh` / `tasks_writeback.sh`）。

## 未纳入本 change（已另案）

1. **`.rddf/improvements/fix-rdd-quick-closeout-gaps.md`**（P2，**需 architect 先做 ADR-0047 增补**）：mode (a) 归档后 iteration / planner-handoff / builder-handoff 的收口；该稿已并入 metis 18 条。阻塞点：ADR-0047 正文写「quick 不接入 iteration.json」，与收口要求相反。
2. Stage 1 Hook 缺失检测 —— 本次已按 skill 要求先调 `rddf_session_hook_entry stage_quick`（上一轮漏了），但没有机器检测手段，登记待裁决。

## 复现命令

```bash
bats tests/integration/test_rdd_quick_verifier_compat.bats
python3 -m pytest tests/unit/test_rdd_verifier_protocol.py -q
bats tests/integration/test_rdd_quick.bats tests/integration/test_rdd_quick_isolation.bats
./test.sh --gates && ./test.sh --quick
openspec validate fix-rdd-quick-ac-bridge --strict
```
