# 验收报告 — fix-canonical-root-contract-spec

- **判据来源**：`openspec/changes/archive/2026-11-29-fix-canonical-root-contract-spec/proposal.md` 的 `## Acceptance`（AC1–AC8；对应已批准的 improvement）
- **实现锚点**：`openspec/fix-canonical-root-contract-spec` @ `41dac008`（合并 `ba090dd4`）
- **判定载体**：`.rddf/state/verifier/.ac-verdict-fix-canonical-root-contract-spec.json`（verdict cache v2，`failed_acs=[]`）
- **已用轮次**：verifier 第 1 轮（上限 3）

## 逐条判定

| AC | 判定 | 证据 |
|---|---|---|
| AC1 token 级 allowlist（常驻） | **pass** | `python3 tests/scripts/check_canonical_root_spec_alignment.py` ⇒ exit 0；主 spec 加入 `tests/unit/test_resolve_project_root_toplevel_allowlist.py` 的 TARGETS（**收口 commit 落地**）⇒ 该文件 3 passed |
| AC2 场景守恒（有序列表） | **pass** | **实测**（把 delta 块应用到主 spec 副本后逐 requirement 比对）⇒ 场景列表逐条相同；delta 内 10 个场景全在 |
| AC3 归档前 fail-fast | **pass** | `python3 _lib/validate_delta_targets.py fix-canonical-root-contract-spec` ⇒ **exit 0**；自检脚本 exit 0 |
| AC4 同义（可判） | **pass** | 4 个 invariant id 在 `contract-file-defines-4-invariants` 内**各 1 次**；canonical project root / main repo root / submodule 三关键词齐备 |
| AC5 very-long **-1** | **pass** | **实测**（模拟归档后在临时仓跑 `openspec validate --all --json`）⇒ 全仓 very-long 命中 **62 → 61**；`FROZEN_TOTAL` 62→61、冻结清单删 1 条（收口 commit 落地）⇒ `test_spec_requirement_length.py` 2 passed |
| AC6 结构不倒退 + 范围门 | **pass** | `git diff --stat openspec/specs/` ⇒ **恰 1 个文件**（21 insertions / 28 deletions，只落在 4 个 requirement 正文 + 4 个场景块）；该 capability 的剩余 openspec issue 仅「Purpose 占位符」（warning，范围外） |
| AC7 归档后收口 commit | **pass** | 本仓 `git.openspec_tracked=false` ⇒ 归档流程**不提交** `openspec/specs/**`；收口 commit 已含：主 spec 改动 + allowlist 守卫 TARGETS 扩展 + very-long 冻结清单 -1 + 自检脚本的归档后路径解析 + improvement 标已落地 |
| AC8 门 | **partial** | `./test.sh --gates` ✅；`openspec validate --all` 170 passed / 0 failed；pytest unit + integration ✅；**`--full --regression` ⇒ 8 条既有红** |

## AC8 的 caveat（第三次同型）

`./test.sh --full --regression` 报 **8 条新增失败**（已知失败 4），与前两次 change 的清单**逐条相同**：

| 条数 | 归属 | 登记 |
|---|---|---|
| 7 | verifier 发现改为 disk 派生后的过期判据（`scan_queue` / `skip` / `hook-provider`） | `fix-verifier-discovery-stale-assertions` |
| 1 | `skills/rdd-planner/SKILL.md:60` 引用仓库内 `docs/`（违反 skill 层自包含） | `fix-rdd-planner-skill-external-docs-ref` |

全部在**主仓 HEAD（无本次改动）复现** ⇒ 本 change 引入回归 = **0**；不采用「刷新 `KNOWN_FAILURES.txt` 吸收失败」。

## 遗留清扫

| 检查 | 结果 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 / 调试日志 | 无 |
| 被 skip 的新增测试 | 无 |
| 变异残留 / 手工编辑 delta | 无（delta = 生成器产出 + 一次文档化的 `modifies:` 拆行变换） |
| 未替换的 mock | 无 |
| 未登记的 deferral | 0 条（姊妹 change `fix-canonical-root-wrapper-spec` 已批准并在队列中） |

## 实施期修正的两处判据口径

1. **invariant id 计数**：初版按全 delta 计数 ⇒ `invariant_env_override` = 2（requirement 4 的「CLI 层例外」也提到它）
   ⇒ 口径精确为「**invariant 清单那个 requirement 内**各一次」，并同步改了 improvement 的 AC4 措辞；
2. **`openspec validate --all --strict` 不是本仓的门**（全仓恒红 25/145）⇒ 本稿统一用 `--all`（170/0）。

## 已知残留（明确不在本 change）

- **场景标题里的 `toplevel`**：`#### Scenario: bash helper returns git toplevel` 等 3 处仍在 ——
  openspec 的场景守恒按**名字**键控，改名会让旧场景被逐字保留 + 新场景追加 ⇒ 两条 THEN 矛盾而 validate 仍绿
  （`fix-commit-gate-generator-fake-green` 修掉的 D 形）⇒ 取舍：**标题留旧名优于留矛盾正文**；
  将来 openspec 支持场景改名（或放宽守恒守卫）后再另案清理。
- `## Purpose` 仍是占位符：全仓 150/165 如此，已有独立立项结论。
