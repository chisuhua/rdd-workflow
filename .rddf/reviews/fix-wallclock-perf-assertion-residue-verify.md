# 验收报告 — fix-wallclock-perf-assertion-residue

**验收者**: verifier（单会话内切换角色，见「局限」）
**日期**: 2026-12-07
**锚（codebase_commit）**: `990cf0f36813d869f5bb54f973508de952b89cb2`（实现分支 `openspec/fix-wallclock-perf-assertion-residue` tip）
**判据来源**: `openspec/changes/fix-wallclock-perf-assertion-residue/proposal.md` 的 `## Acceptance`（8 条，AC-1/AC-4 已于 2026-12-07 由 planner 更正数字）

## 逐条判定

| AC | 判定 | 证据（命令 → 结果） |
|---|---|---|
| AC-1 分类落地 | **pass** | `grep -l _perf_budget <6 文件>` → 6；`grep -c assert_cpu_within` → 每文件 2 处；白名单 3 条覆盖 6 处命中 |
| AC-2 仍断言上界 | **pass** | `_perf_budget.py:52` `assert cpu_seconds < budget_seconds`（唯一出口）；迁移点全部经该出口 |
| AC-3 自检 ≥7 | **pass** | 8 条（6 站点 `test_cpu_budget_still_*` + 2 helper 级）；`pytest` → 12 passed |
| AC-4 机判终态 | **pass** | `grep -rnE "assert.*(elapsed\|per_op).*<…" --include=*.py tests/` → **6** == 白名单声明 **6** |
| AC-5 负载鲁棒 | **pass** | 空载 53 passed / 3.33s；6 burner 压 4 核 53 passed / 10.10s（见 `fix-wallclock-perf-assertion-residue-ac5-load.md`） |
| AC-6 范围更正段 | **pass** | `grep -c 范围更正（2026-12-07` → 1；`git show --numstat` → 13 insertions / **0 deletions**（正文未改写） |
| AC-7 死锁探针保真 | **pass** | 4 处仍 `assert elapsed < 1.0` + `(nested lock?)`；该文件 7 passed；书面论证：阻塞不耗 CPU ⇒ CPU 判据恒绿，必须留墙钟 |
| AC-8 门 + 回归 | **pass** | `./test.sh --gates` → ALL PASSED；`./test.sh --full --regression` → ALL PASSED（unit 4021 / integration 201 / bats 无新增失败） |

**失败项**: 无。**失败分类**: 不适用。

## 遗留清扫复核

- TODO / 半截实现：无（`grep -rn "TODO\|FIXME" tests/unit/_perf_budget.py tests/unit/_wallclock_scan.py tests/unit/test_no_wallclock_perf_assertions.py` 无命中）
- 临时日志 / 调试输出：无
- 被 skip 的测试：未新增 skip
- 未替换的 mock：无（monkeypatch 仅用于自检用例注入慢路径，属正常用法）
- 临时 fallback：无

## 局限（须记入）

- 本次验收在**同一会话**内以 verifier 角色完成（单会话流程的既有做法；非独立第三方）。独立性弱于跨会话验收，故每条 AC 均保留可直接复跑的命令，便于复核。

## 已用轮次

1 / 3（`RDDF_VERIFIER_MAX_LOOPS=3`）
