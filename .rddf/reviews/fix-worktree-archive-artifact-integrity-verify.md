# 验收报告 — fix-worktree-archive-artifact-integrity

- **判据来源**：`openspec/changes/fix-worktree-archive-artifact-integrity/proposal.md` 的 `## Acceptance`（AC1–AC6 / AC9 / AC7，按 `parse_acs` 顺序映射为 AC-1…AC-8）
- **实现锚点**：`openspec/fix-worktree-archive-artifact-integrity` @ `ff5d147c`
- **判定载体**：`.rddf/state/verifier/.ac-verdict-fix-worktree-archive-artifact-integrity.json`（verdict cache v2，`failed_acs=[]`，`validate-cache-for-archive` ⇒ `{"complete": true, "problems": []}`）
- **已用轮次**：verifier 第 1 轮（上限 3）
- **架构面审稿**：critic 第 1 轮 **REJECT**（3 BLOCKER，全部闭合）→ 第 2 轮 **APPROVE_WITH_CONDITIONS / mergeable: yes**（4 条 SHOULD_FIX 已全部处置，见 improvement 的「critic 处置记录」）

## 逐条判定

| AC | 判定 | 证据 |
|---|---|---|
| AC-1（AC1 · 红→绿 · 同步） | **pass** | 端到端用例：worktree 内改 delta ⇒ **真的跑 `openspec archive`** ⇒ 主 spec 的该 requirement 下**恰好 1 条**该场景且 THEN 为 `new then`。**红侧实测**：同一 fixture 不跑同步 ⇒ `openspec archive` rc=0 但应用的是主仓陈旧 delta（`old then`） |
| AC-2（AC2 · 四格真值表） | **pass** | 5 个 fixture：worktree 改/主仓未改 ⇒ 覆盖；主仓改/worktree 未改 ⇒ 拒绝；两侧都改 ⇒ 拒绝；worktree 删除 ⇒ 主仓副本被删；无变化 ⇒ 不动。拒绝路径均断言**文件名出现在输出**（不只断言非零退出） |
| AC-3（AC3 · 守卫） | **pass** | delta 内重名场景 ⇒ 归档前拒绝并指名；**pin 测试**：主 spec 里存在两条同名场景时 `openspec validate --all` 仍 **passed**（钉住「validate 抓不到」⇒ 本地守卫必要）；同名替代（1 条）**不被误拒** |
| AC-4（AC4 · 面 C · 门看到实现后的 tasks） | **pass** | 同步后主仓 `tasks.md` 的完成项与 worktree 一致；同步调用点在 `archive_gate_check` 之前；门仍读 `$main_root`（未改根 —— 改传 `wt_path` 会让门内 file-presence guard 在 worktree 内静默失效） |
| AC-5（AC5 · 可恢复） | **pass** | 备份落 `.rddf/state/spec-backup/<change>/<cap>/spec.md`；模拟归档改写主 spec 后**从备份还原** ⇒ 原文回来（`REWRITTEN` 消失） |
| AC-6（AC6 · lightweight 非回归） | **pass** | 既有归档用例 **30/30** 绿；`sync_worktree_artifacts` 唯一调用点在 tracked=false 的 worktree 分支（`_lib/archive.sh:1269`）⇒ lightweight 路径不做同步（只接只读 preflight + 备份） |
| AC-7（AC9 · spec 侧） | **pass** | 生成器产出 **7 条** ADDED requirement（正文 496/364/277/342/336/376/370 字符，全部 ≤500 ⇒ 不进 very-long 冻结清单）；`validate_delta_targets` exit 0；`openspec validate --all` **170 passed / 0 failed**；**沙盒彩排**归档 ⇒ `+7 added`，归档后 7 requirement / 7 scenario、**无重名** |
| AC-8（AC7 · 门） | **partial** | `./test.sh --gates` ✅ ALL PASSED；`openspec validate --all` 170/0；pytest unit ✅ / integration ✅；**`--full --regression` ⇒ 8 条既有红**（细节见下） |

## AC-8 的 caveat（第五次同型）

`--full --regression` 在最终 tip `ff5d147c` 上的 8 条新增失败与前几次 change **逐条相同**：

- 7 条 verifier 过期判据（`fix-verifier-discovery-stale-assertions`）：`hook-provider ×2`、`scan_queue.sh ×2`、`skip ×3`
- 1 条 skill-layer1 文档引用（`fix-rdd-planner-skill-external-docs-ref`）

全部在**主仓 HEAD（无本次改动）复现**，且均已登记为独立改进项 ⇒ 本次 change 引入的回归 = **0**。不刷新 `KNOWN_FAILURES.txt` 吸收。

> 说明：上一次（改动前启动的）全量回归里唯一的「新增」是 `end to end: the worktree's delta is the one applied` —— 那是后台运行期间该用例正被我改到第三版，bats 读到了中间版本；最终 tip 的回归里它已绿。

## 归档后复核（2026-11-30 · master @ `4c968e75`）

归档把新 capability 的 spec 写进 `openspec/specs/`（tracked 面），因此归档后又跑了一次全量回归确认没有新增红：

| 检查 | 结果 |
|---|---|
| `./test.sh --full --regression` | rc=1；**已知失败 4 / 新增失败 8** —— 与归档前在分支 tip 上的 8 条**逐条相同**（hook-provider ×2、scan_queue ×2、skill-layer1 ×1、skip ×3）⇒ 归档引入的回归 = **0** |
| pytest unit / integration | ✅ 均 OK |
| 4 道本地门 + doctor structural + markdown drift + ADR shape | ✅ |
| `openspec validate --all` | **170 passed / 0 failed**（spec 数 169 → 170，新 capability valid） |

归档过程本身被门抓到两处**必须同提交更新**的冻结量：`test_v4_residue_check.py` 的 spec 文件数（169 → 170，hits/blocks/files 不变）与 `proposals_corpus_snapshot.json`（improvement 改动后刷新）。

## 面 B + 面 C 的净效果（实测）

| 面 | 修前 | 修后 |
|---|---|---|
| worktree 内改 delta / design / tasks 后归档 | 应用**主仓陈旧副本**（实测：归档后主 spec 出现 `old then`） | 应用 worktree（权威副本）；冲突（主仓被第三方改过 / 两侧都改）**fail-closed 并指名到文件** |
| worktree 内勾完 tasks 后归档 | 门读主仓 ⇒ `tasks_done=0` ⇒ 拒绝 | 先同步 ⇒ 门读到最新 `tasks.md` ⇒ 放行 |
| worktree 侧 change 目录整体缺失 | 会被当成「批量删除」⇒ 主仓 artifacts 被删（`openspec/` 未入库 ⇒ 不可恢复） | **fail-closed** 指名目录，主仓 artifacts 保留 |
| 无基线（记录失败等） | 静默跳过同步（面 B 静默失效） | 按权威副本**覆盖**（只覆盖不删除）+ 可见告警 |
| delta 内重名场景 | 归档后两条同名 + THEN 矛盾，`openspec validate` 仍绿 | 归档前拒绝并指名（+ pin 测试钉住 validate 抓不到） |
| ADDED 同名 requirement 已存在 | 结果不确定 | 归档前拒绝并指名 |

## 遗留清扫

| 检查 | 结果 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 / 调试日志 | 无（`git diff master..HEAD` 的 `_lib/` + `skills/` 增量逐行检查） |
| 被 skip 的新增测试 / `.only` | 无 |
| 临时 mock / 手工编辑 delta | 无（delta = 生成器产出 + 一次文档化的 `modifies:` 拆行变换） |
| 未登记的 deferral | 0 条 —— S3（`_carry_artifacts` 覆盖 worktree 同名文件）、S6（备份目录无清理策略）、主 worktree 分支 `git worktree add` 失败回落主仓却仍写 worktree 模式，三条**既有缺陷**已写入 improvement 的「备注（超出本 change 范围 · 只登记不处理）」 |
| 冻结哈希守卫 | `LOCKED_ARCHIVE_SH` 重捕（沿用该文件既有 recapture 惯例 + 日期说明） |

## 已知的归档产物形态（非本次引入）

- 归档后主 spec 的 requirement 正文里含 `modifies: <capability>` 行 —— 与仓内**既有 4 个主 spec** 同形态（本仓 delta 约定）；
- 新 capability 的 `## Purpose` 为 `TBD - created by archiving …` 占位 —— 仓内 **142/169** 个主 spec 同形态，`openspec validate` 只给 warning、不计 failed。
