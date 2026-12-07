# AC-5 负载鲁棒性取证 — fix-wallclock-perf-assertion-residue

**日期**: 2026-12-07
**判据来源**: `openspec/changes/fix-wallclock-perf-assertion-residue/proposal.md` AC-5（可判形式：空载单跑 + 人为抬负载单跑两轮都绿，记录落盘）

## 环境

- 机器 `nproc = 4`
- 负载构造：6 个 `while :; do :; done` 忙循环（**1.5× 超订**），先跑 2s 稳定后再执行用例

## 两轮结果

| 轮次 | 用例集（6 个迁移文件） | 墙钟耗时 | 结果 |
|---|---|---|---|
| 空载单跑 | `test_state_vector` / `test_flowchart` / `test_wave_compute_perf` / `test_sanitizer` / `test_issue_dedup` / `test_sanitizer_home_path` | **3.33s** | 53 passed |
| 人为抬负载单跑（6 burner / 4 核） | 同上 | **10.10s** | 53 passed |

## 判读

- 墙钟时间在负载下**涨约 3 倍**（3.33s → 10.10s）—— 旧判据正是在这种状态下误红（2026-12-03 实测 `10.18ms` vs `<10ms`）。
- 迁移后的 CPU 预算判据**两轮均绿**：`process_time()` 只计本进程 CPU，不含等待调度/争抢的时间片。
- 结论：AC-5 成立（**放宽的是噪声，不是判据**）——同一批站点的「变慢仍要能红」能力由 8 条自检用例另行钉住（见 AC-3 取证）。
