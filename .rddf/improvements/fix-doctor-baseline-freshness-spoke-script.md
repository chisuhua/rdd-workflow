---
优先级: P3
来源: 2026-12-14 CppHDL spoke 实测 —— `rddf doctor --category baseline-freshness` 报 `tests/KNOWN_FAILURES.txt
  does not exist`，fix_hint 指向 `bash tests/scripts/refresh_known_failures.sh` —— 该脚本只存在于产品仓，未随包分发到
  spoke；且 spoke 内该基线零消费者。
阶段: phase-4
分类: bug-fix
类型: fix
主题: rdd-doctor / spoke 可移植性
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-14 · planner 批次审查通过 + 修订（三选一收敛为 opt-in 单一开关）· metis 真审查 1 轮）"
roadmap_ref:
  project_id: 多方对称 + 回归 (P1-P3, 后续)
  phase: phase-4
---

**优先级**: P3 | **来源**: CppHDL spoke 反馈（2026-12-14） | **阶段**: phase-4 | **分类**: bug-fix | **类型**: fix

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 10 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M9-1 **「三选一」实为至少 4 种实现** | 草稿写「三选一（建议 ①）」，但 ① 里又有「文件存在」vs「`project.yaml` 开关」二选一 ⇒ AC 对全部实现都绿 | **采纳（收敛）**：**只留 option 1**，且「采纳」信号定为 **`project.yaml` 的显式开关**（`doctor.baseline_freshness.enabled: true`），**不用「文件存在」**（文件存在不足以说明有消费者） |
| M9-2 **② / ③ 不是同一目标下的可选实现** | ② = 交付一个 spoke **无消费者**的脚本；③ = 指向一个**还不存在**的 `rddf` 子命令 ⇒ 两者是额外工作量，不是同一目标的实现方式 | **采纳**：写入 **Rejected alternatives**（② 交付无消费者的脚本；③ 需要新 `rddf` 子命令，属另一提案） |
| M9-3 **「fix_hint 可执行」不可机判** | 该 AC 需要执行环境才能验 | **采纳**：该 AC **删除**（随 option 3 一并否决）；若实施期保留 option 3，必须改成「`rddf` 子命令注册表命中 / `rddf <sub> --help` 退出 0」这种可机判形态 |
| M9-4 **必须区分「未启用」与「静默关掉」** | 未采纳 ⇒ 应**无** `baseline-freshness.missing-file`；是否给一条 INFO「未启用基线」必须二选一（两者都算过） | **采纳**：定案为**给一条 INFO**（`baseline-freshness.disabled`）⇒ 「未启用」可与「静默关掉」区分 |
| M9-5 **缺「本仓不回归」门** | 唯一能防「顺手把整个 category 关掉」的判据 | **采纳**：新增 **AC-3（本仓逐条不变）**（本仓有 `tests/KNOWN_FAILURES.txt` ⇒ 该 category 的既有 findings 必须逐条不变） |
| M9-6 **边界** | ① baseline 存在但**空文件** / 只有 placeholder reason / `_latest_refresh_date` 解析失败（返回 None ⇒ `no-refresh-summary` WARNING）；② spoke 真建了 `tests/KNOWN_FAILURES.txt` 却**无消费者** ⇒ 开始报 stale ⇒ 「采纳」信号不能是「文件存在」；③ `_CRITICAL_DAYS` 超期 ⇒ CRITICAL ⇒ 一个**可选**工件能把 doctor 的退出码推高 | **采纳**：①②写入 design 的边界清单（**改判据不改**）；③ 写入 AC-4（未采纳的仓**不受** baseline 的严重度影响） |

## 背景与问题（Why）

`skills/rdd-doctor/scripts/checks/baseline_freshness_check.py:77` 以 `<spoke>/tests/KNOWN_FAILURES.txt`
为基线；缺失时 `:85` / `:98` / `:115-116` 的 fix_hint 一律指向
`bash tests/scripts/refresh_known_failures.sh`。但该脚本只存在于**产品仓**
`tests/scripts/refresh_known_failures.sh`（本仓实测存在 7792B），spoke 项目（如 CppHDL）
既无该脚本、也无任何 `KNOWN_FAILURES.txt` 消费者
⇒ spoke 每轮 doctor 吃一条**无法按提示修复**的 WARNING。

## 变更内容（What Changes）

**单一方案（2026-12-14 planner 复核 / metis M9-1 收敛）**：

1. **opt-in 化（主选）**：`baseline-freshness` 仅当项目**显式采纳了基线**时才检查 ——
   采纳信号 = **`.rddf/project.yaml` 的 `doctor.baseline_freshness.enabled: true`**（⚠ **不用「文件存在」**：
   spoke 可能建了 `tests/KNOWN_FAILURES.txt` 却**没有任何消费者** ⇒ 那时反而会开始报 stale）；
   默认（未声明 / `false`）⇒ 不报 `baseline-freshness.missing-file`，改给一条 **INFO**（`baseline-freshness.disabled`）
   ⇒ 「**未启用**」与「**被静默关掉**」可区分。
   - **Rejected alternative ②**：把 `refresh_known_failures.sh` 作为**模板随包分发**到 spoke —— 交付一个 spoke **无消费者**的脚本（spoke 内该基线零消费者），不解决「判据分级」这个真问题 ⇒ 否决。
   - **Rejected alternative ③**：fix_hint 改为指向「产品侧提供的命令」（如尚未存在的 `rddf` 子命令）—— 需要新 `rddf` 子命令（属另一提案），且「fix_hint 可执行」这条 AC 本身**不可机判**（需要执行环境）⇒ 否决。

## 验收标准（Acceptance）

- [ ] **AC-1（未采纳 ⇒ 无 missing-file，但有 INFO）** 未采纳基线的 spoke（无 `project.yaml` 开关）⇒ **不产生** `baseline-freshness.missing-file`，**产生**一条 `baseline-freshness.disabled` 的 INFO。
- [ ] **AC-2（采纳后行为不变）** 采纳基线（`project.yaml` 显式 `enabled: true` 且存在 `tests/KNOWN_FAILURES.txt`）时：过期 / 占位仍按**原严重度**报。
- [ ] **AC-3（本仓不回归，唯一能防「顺手关掉整个 category」的门）** `rdd-workflow` 自身跑该 category ⇒ findings 与改动前**逐条相同**（本仓有 baseline 文件 ⇒ 走「采纳」路径）。
- [ ] **AC-4（可选工件不得推高退出码）** 未采纳的 spoke ⇒ **不出现** `_CRITICAL_DAYS` 超期导致的 CRITICAL（一个**可选**工件不应能抬高 doctor 的退出码）。
- [ ] **AC-5（判别力）** 伪造一个 >30 天的 refresh summary ⇒ 仍报 stale。

## 影响与边界（Impact / Out of Scope）

- 不改基线解析 / 新鲜度算法（`_latest_refresh_date` / `_count_placeholder_reasons`）。
- **边界（2026-12-14 planner 复核 / metis M9-6，写入 design）**：① baseline 存在但**空文件** / 只有 placeholder reason / `_latest_refresh_date` 解析失败（返回 None ⇒ `no-refresh-summary` WARNING）—— 判据**不改**，只记录现状；② spoke 建了 `tests/KNOWN_FAILURES.txt` 却无消费者 ⇒ 「采纳」信号用**显式开关**而非「文件存在」正是为了这一条。
