---
优先级: P1
priority: P1
来源: 2026-12-21 change wire-review-debt-gate-phase25 归档现场（本会话实测触发）
阶段: phase-2
分类: quality-gate
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-22 归档） · 原记录：待审查"
生成时间: 2026-12-21
主题: 阶段步骤化执行
依赖: ADR-0034, ADR-0035, ADR-0065
objective_ref: objective-proposal-lifecycle-truth
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# verdict-cache-ac-text-fingerprint

**主题**: 阶段步骤化执行

## 审稿记录（2026-12-21）

- **metis 1 轮**（用户点名）。采纳的 P0 结论：
  ① 候选结构从「三选一」改为「**A 必做 + C 可选**」，B（逐字比 `description`）移入 Out Scope 并给否决理由
  （`description` 在 `VERDICT_ITEM_SCHEMA` 里可选、38/58 是混合量、会逼人抄写或批量重写历史 cache）；
  ② 补齐了原稿缺的**三条风暴护栏**（缺指纹=unknown、不 bump `schema_version`、旧 cache ready 结果不变），
  并点明反噬路径：判 stale → staging → registry 写 `pending` → `archive_gate.py:241-245` not ready；
  ③ 要求指纹**路径无关**（归档后 proposal 换目录不得导致失效）。
- **本会话自验补充**：`rdd_verify_cmd.py:272-283` 确实写 pending、`read_verdict_cache`
  对 `schema_version != 2` 确实 fail-closed（`:155-171`）、`--re-verify-archived` 确为空壳
  （`:500-519` 只打印名单即 return 0）——三条都已转为 AC 或反 AC。
- **oracle 未成**：额度耗尽，未重试；相应结论由主会话自查给出，标注为非独立证据。
- 本 improvement 的 metis 预算 1 轮已用尽。

## 架构依据

verdict cache 的「新鲜」判定只看代码位置，不看**判据文本**：

```
_lib/verifier/cache.py:183          is_cache_fresh = (cached["codebase_commit"] == 分支 tip)
_lib/verifier/protocol.py:319-357   validate_verdict_completeness 只比 ac_id 集合，不比 description
_lib/cli/rdd_verify_cmd.py:437-445  无 --force / --fresh
.gitignore:47                       openspec/changes/ 不入库 ⇒ 改 AC 文本不可能改变分支 tip（仅 tracked=false 仓）
```

⇒ 只要 `AC-N` 编号不变，改完 AC 文本再跑 `rddf rdd-verify` 会**原样返回旧判定与旧描述**，
看起来像复验过。本会话现场触发：归档前把退出码 6→8 写回 `proposal.md`，缓存仍判 fresh，
我靠**人工删 cache** 才拿到真实复验（见 `.rddf/reviews/wire-review-debt-gate-phase25-verify.md` §八）。

`ADR-0065:75` 规定 proposal 的 `## Acceptance` 段与源 improvement **逐字节一致**（`ac_sharing: full`），
也就是说 AC 文本是**一等契约内容**；而它的变更对验收缓存完全不可见。

**规模证据（混合量，只作论据不作判据）**：抽查 58 份现存 cache，38 份的 `description`
与其 proposal 现文不一致。原因混杂——部分是历史判定者写的是**摘要**而非逐字
（`description` 在 `VERDICT_ITEM_SCHEMA`（`protocol.py:66`）里本就是可选字段），
部分才是文本后续被改。**事后无从区分**，这本身即是缺陷。

## 范围

- In Scope：给 cache 增加**可选**的 AC 文本指纹，并让 `is_cache_fresh` 在同根可判的前提下变严。
- Out Scope：**不**逐字比对 `description`（见备选 B 的否决理由）；**不** bump `schema_version`；
  **不**改 `archive_gate.py:179-284` 的判定输入；**不**顺手修 `ac_verdict_cache_schema.json`
  的既有漂移（另案，见末尾 §另案登记）。

## Why

验收凭据的可追溯边界应当是「这份判定评的是这份文本」。现在它只保证「评的是这份代码」，
而 AC 文本与代码不同源、且在本仓配置下不入库。缺了这一维，任何 AC 修订后的「复验」
都可能只是在重放旧结论——比漏验更糟，因为它给了复验的假象。

## What Changes

1. **指纹定义（必须钉死，否则实现者会各写一套）**：
   - 输入 = 由 `_lib/verifier/protocol.py::parse_acs` 派生的有序 `[(ac_id, description)]`
     经规范化（strip + 统一换行）后的 sha256。**禁止新增第二套 AC 解析**（违反单一真源纪律）；
   - 根 = 与验证时同一个 `resolve_artifact_path`（worktree 优先、回落主仓，
     `_lib/worktree_paths.py:198-217`）——计算与判定必须是**同一解析函数**，不得两处各自拼路径；
   - 存储 = cache 顶层**可选**字段 `ac_fingerprint`；
   - 判定 = 字段缺失 ⇒ **unknown ⇒ 沿用现有 tip 规则**，绝不判 stale。
2. `is_cache_fresh` 改为：`tip 相等` ∧（`双方指纹都存在时指纹相等`，否则不参与判定）。
3. 写 cache 时同时写指纹；**判 fresh 的路径不得写盘**（刷新只能发生在显式验证动作里）。
4. 归档后 proposal 路径从 `openspec/changes/<name>/` 变为 `archive/<date>-<name>/`
   ⇒ 指纹只吃 AC **文本**、与路径无关，否则「归档即失效」。
5. 可选（C）：`rddf rdd-verify --force` 仅作用于 `is_cache_fresh` 一处，
   **不进** archive_gate、**不写** bypass 审计（它是重算，不是旁路）。

## Acceptance

护栏优先——缺了就会把诊断缺陷换成生产事故：

- [ ] **风暴护栏（三条必须同时成立）**：(i) 无 `ac_fingerprint` 的旧 v2 cache ⇒ fresh 判定退化为
      「tip 相等」且**零新增告警**；(ii) **本 change 不** bump `schema_version`（落地时保持 2；后续
      `align-gate-at-archive` 按 ADR-0068 D7 为 `ac_source` 将写入 schema 升到 3，v2 仍可读；
      `read_verdict_cache` 对未知版本 fail-closed 返回 None，一 bump 就是自造全量 stale）；
      (iii) 回归断言：在 `openspec_tracked=false` 仓里放入无指纹旧 cache，
      `check_archive_readiness` 的 ready 结果集合前后**完全不变**
- [ ] **不被 pending 反噬**：判 stale 会走 staging，而 `rdd_verify_cmd.py:272-283` 会把 registry 写成
      `state: pending / archive_ready: False`，进而让 `archive_gate.py:241-245` 变 not ready
      ⇒ 断言：只有**真改过 AC 文本**的 change 才允许走这条路；指纹缺失/不可判时**不得**降级为 pending
- [ ] **判别力正例**：改 `proposal.md` 的 `## Acceptance` 文本且不 commit ⇒ `is_cache_fresh` 返回 False
- [ ] **判别力反例**：文本与代码均未改 ⇒ 返回 True（不得变成「每次验证都强制重跑」）
- [ ] **id 不变、文本变 ⇒ stale**（这是本方案相对「逐字比 description」的判别力所在；
      现有完整性只比 id 集合，抓不到）
- [ ] **归档不失效**：同一 AC 文本在 `openspec/changes/<name>/` 与 `archive/<date>-<name>/`
      两个位置算出的指纹相同（路径无关性）
- [ ] **同根一致**：验证时与判 fresh 时调用的是同一个解析函数（断言调用同一入口，而非两处拼路径）
- [ ] **本会话归档的 cache 在新规则下仍判 fresh**：写成单测，以归档目录的 proposal 重算指纹
      == cache 内指纹。**不得**用 `--re-verify-archived` 当证据
      （实测 `rdd_verify_cmd.py:500-519` 只打印名单即 `return 0`，是空壳）
- [ ] **审计连续性**：`.ac-verification.jsonl` 既有行字节不变（前后 sha256），只允许追加
- [ ] `./test.sh --gates` 绿；`pytest tests/unit -k "verifier or cache"` 不回归

## Capabilities

- **MUST**：一条 verdict 能证明它评的是当时那份 AC 文本（同根、路径无关、可重算）。
- **MUST**：AC 解析与路径解析各只有一处真源（`parse_acs` / `resolve_artifact_path`）。
- **MUST NOT**：不得用「缺指纹 ⇒ 判 stale」实现严格化（那会引发大面积 not ready）。
- **MUST NOT**：不得把 `description` 逐字一致性当判据——它是可选字段，且 38/58 的混合现实会把
  实现逼向「批量重写历史 cache」或「让 agent 抄写 description」两种假动作。

## Impact

- 触及：`_lib/verifier/cache.py`、`_lib/verifier/protocol.py`（或新增指纹派生函数）、
  `_lib/cli/rdd_verify_cmd.py`、对应单测。
- 不受影响：`_lib/verifier/archive_gate.py` 的判定输入（它比 registry `verdict_sha` vs 分支 tip；
  cache 只用于 `cache_has_failed_ac`）⇒ 若实施者把它接进 gate，须**单列**一条 AC 说明
  新的 `not ready` 理由串，否则等于偷偷改变归档语义。
- 配置差异：本仓 `openspec_tracked=false` 缺陷成立；在 `true` 的仓里 proposal 入库、改文即动 tip
  ⇒ 缺陷不存在。**fixture 必须显式设仓配置**，否则在 `true` 下测出的 fresh 是假绿。
- 存量：`.rddf/state/verifier/.ac-verdict-*.json` 现场约百份，全部无指纹 ⇒ 必须由护栏 (i) 兜住。

## 备选方案

| 备选 | 结论 | 理由 |
|---|---|---|
| B 逐字比 `description` | **拒绝** | `description` 在 schema 里可选；38/58 是「历史摘要 + 后续改文」的混合量，无法归因；上线即把历史上正确验收全判 stale，或逼人抄写 |
| C 只加 `--force` | **拒绝（作为唯一方案）** | 只解决人工覆盖，静默复用依旧；可作为可选逃生阀与 A 并存 |
| bump `schema_version` 到 3 来区分有无指纹 | **拒绝** | `read_verdict_cache` 对未知版本 fail-closed 返回 None ⇒ 现存 cache 全部失效，等于自造风暴 |
| 让 AC 文本入库（取消 `openspec/changes/` 的 gitignore） | **拒绝（本项不做）** | 与 `ADR-0036` 的 `openspec_tracked` 配置语义冲突，影响面远超本项；若要改应另案走 ADR |
| A 可选指纹字段 + 同根重算 + 缺失即 unknown | **接受** | 严格化只作用于「双方都有指纹」的情形，存量零冲击 |

## 另案登记（本项不修，留痕于此）

起草本项时顺带实测到第三个问题，性质与前两者都不同——**规格文档本身在说谎，且无人校验它**：

```
_lib/schemas/ac_verdict_cache_schema.json
  顶层 version.const           = "v1"
  properties.version.const     = 1        ← 要求 cache 的 version 为 1
实际 cache（按 skills/rdd-verifier/SKILL.md Step 5 写）  version = 2, schema_version = 2
jsonschema.validate(实际 cache, schema) → False: ValidationError（"1 was expected"）
运行时真源：_lib/verifier/cache.py:155-171 只看 schema_version（1/缺失/未知 ⇒ 不可用）
全仓引用：仅 tests/unit/test_ac_verdict_cache_schema.py 读该 schema，无任何生产代码校验
docs/schemas/README.md:98,104 声称该 schema「已从 v1 → v2」
```

即：**verdict cache 的格式契约目前由 SKILL.md 散文 + `cache.py` 的两行判断撑着，
JSON schema 是一份已经与真实格式矛盾、且没有约束力的文档**。
它与本项正交（本项只新增一个可选字段，不依赖 schema 生效），所以：

- 不在本项 AC 里修它（避免把「加指纹」和「恢复规格可信性」两件事绑成一个 change）；
- 后续若要修，方向二选一：**把 schema 真正接进写入/读取校验**，或
  **明确降级为文档并修正 `properties.version.const` 与 README 的 v2 说法**——
  两者都必须回答「谁校验、校验失败是告警还是阻断」，属判据变更 ⇒ 需 architect 定；
- 本项的指纹字段落地时，**不得**以「schema 已描述」为理由跳过对 `cache.py` 读写两侧的改动。
