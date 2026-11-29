# 验收报告 — fix-canonical-root-wrapper-spec

- **判据来源**：`openspec/changes/archive/2026-11-30-fix-canonical-root-wrapper-spec/proposal.md` 的 `## Acceptance`（AC1–AC8）
- **实现锚点**：`openspec/fix-canonical-root-wrapper-spec` @ `f19b3389`（合并 `e1e0be67`）
- **判定载体**：`.rddf/state/verifier/.ac-verdict-fix-canonical-root-wrapper-spec.json`（verdict cache v2，`failed_acs=[]`）
- **已用轮次**：verifier 第 1 轮（上限 3）

## 逐条判定

| AC | 判定 | 证据 |
|---|---|---|
| AC1 token 级 allowlist（常驻） | **pass** | 自检脚本 exit 0；**模拟归档后的主 spec 残留 toplevel 表述 = []**；本 spec 加入 `tests/unit/test_resolve_project_root_toplevel_allowlist.py` 的 TARGETS（收口 commit 落地）⇒ 该文件与 frozen-list 测试合计 5 passed |
| AC2 场景守恒（有序列表） | **pass** | **实测**（delta 块 → 主 spec 副本后比对）⇒ 场景列表逐条相同；delta 内 3 个场景全在 |
| AC3 归档前 fail-fast | **pass** | `python3 _lib/validate_delta_targets.py fix-canonical-root-wrapper-spec` ⇒ **exit 0**；自检脚本对**两份** capability 都 exit 0 |
| AC4 同义（可判） | **pass** | 三分支关键词（canonical project root / main repo root / submodule）齐备 |
| AC5 very-long **-1** | **pass** | **实测**：模拟归档后全仓 very-long 命中 **61 → 60**；`FROZEN_TOTAL` 61→60、冻结清单删 1 条 ⇒ `test_spec_requirement_length.py` 绿 |
| AC6 结构不倒退 + 范围门 | **pass** | `git diff --stat openspec/specs/` ⇒ **恰 1 个文件**（5 insertions / 9 deletions，只落在 1 个 requirement 正文 + 1 个场景块）；该 capability 剩余 openspec issue 仅「Purpose 占位符」（warning，范围外） |
| AC7 归档后收口 commit | **pass** | 本仓 `git.openspec_tracked=false` ⇒ 归档**不提交** `openspec/specs/**`；收口 commit 已含主 spec 改动 + allowlist TARGETS 扩展 + very-long 冻结清单 -1 + improvement 标已落地 |
| AC8 门 | **partial** | `./test.sh --gates` ✅；`openspec validate --all` 170 passed / 0 failed；pytest unit + integration ✅；**`--full --regression` ⇒ 8 条既有红** |

## AC8 的 caveat（第四次同型）

`--full --regression` 的 8 条新增失败与前几次 change **逐条相同**：
7 条 verifier 过期判据（`fix-verifier-discovery-stale-assertions`）+ 1 条 skill-layer1（`fix-rdd-planner-skill-external-docs-ref`），
全部在**主仓 HEAD（无本次改动）复现** ⇒ 本 change 引入回归 = **0**；不刷新 `KNOWN_FAILURES.txt` 吸收。

## 段 2 两份合起来的净效果（实测）

| 面 | 归档前 | 归档后 |
|---|---|---|
| 两份 capability 主 spec 里「把 toplevel 表述为 project root」 | 4 + 2 处 | **0**（A 的 3 处**场景标题**旧名仍在 —— 守恒规则的已知代价，见下） |
| very-long 冻结清单 | 62 | **60**（两条 requirement 压到阈值内） |
| 漂移判据 | 一次性检查 | **常驻 pytest**（两份 spec 都在 allowlist 的 TARGETS 里） |
| CI 的 delta target 校验 | 不适用（生成器拼接旧正文） | 两份 change 的 delta 均 **exit 0** |

## 遗留清扫

| 检查 | 结果 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 / 调试日志 | 无 |
| 被 skip 的新增测试 | 无 |
| 变异残留 / 手工编辑 delta | 无（delta = 生成器产出 + 一次文档化的 `modifies:` 拆行变换） |
| 未替换的 mock | 无 |
| 未登记的 deferral | 0 条 |

## 已知残留（明确不在本 change）

- **`consolidate-…` 的 3 处场景标题仍含 `toplevel`**：openspec 的场景守恒按**名字**键控 ⇒ 改名会让旧场景被逐字保留
  + 新场景被追加 ⇒ 两条 THEN 矛盾而 validate 仍绿（D 形态）⇒ 取舍「标题留旧名 **优于** 留矛盾正文」；
  将来 openspec 支持场景改名（或放宽守恒守卫）后另案清理。
- 两份 capability 的 `## Purpose` 仍是占位符（全仓 150/165，已有独立立项结论）。
