# wire-review-debt-gate-phase25 — 验收报告

> 验收角色：verifier（用户口令切换，`ses_d6f5827ecffeGsCmAfJy9zb1Rb`）
> 验收对象：分支 tip `69f87fcdbba46ecf6bba8d7765b67ca6d8bef6b7`（`openspec/wire-review-debt-gate-phase25`，非 HEAD）
> 已用轮次：**1 / 3**（`RDDF_VERIFIER_MAX_LOOPS`）
> 记账落点：`.rddf/state/verifier/.ac-verdict-wire-review-debt-gate-phase25.json`
> （`schema_version: 2`、`verification_state: failed`、`failed_acs: [AC-1, AC-7]`），
> 共享审计 `.ac-verification.jsonl` 已追加 1 行（append-only，69 行）。完整性由
> `_lib.verifier.protocol.validate_verdict_completeness` 校验：AC 8 ↔ verdict 8，无问题。

## 一、判据来源

优先级 1（用户本次口头条件）：无新增，沿用提案 AC 段。
优先级 2/3：`openspec/changes/wire-review-debt-gate-phase25/proposal.md` 的 `## Acceptance` 8 条（与 improvement 逐字节一致，per ADR-0065 AC-2）。
优先级 4：`ADR-0014`（债务登记语义）与 `ADR-0068` 决策 D1（注册层退役范围）用于判定 AC-7 的归属。

## 二、逐条判定

| AC | 判定 | 关键证据（工具可复核） |
|---|---|---|
| AC-1 阻断 + stderr 指名 debt 文件 | **fail** | bats ok 1：阻断路径与文案均成立，**但退出码是 8 不是 AC 写的 6**；`SKILL.md:513` 既有表中 6 = deps gate、7 = archive gate ⇒ 实现改用 8 并已把 8 写入该表 |
| AC-2 ticket 放行 + 与 doctor 同源 | **pass** | bats ok 2；`review_debt_check.py:41` 改为 `from _lib.review_debt_checker import _TICKETED_PATTERN, _TODO_PATTERN`（本地定义已删）；单测 `:154-159` 断言正反例 |
| AC-3 mtime 新鲜度（Scenario E） | **pass** | bats ok 3；时间源由「全仓无来源」改为 builder-handoff `updated_at` → `decided_at` → aware `now`，naive 一律补 tz |
| AC-4 skip 需理由 + 写审计 | **pass** | bats ok 4 / ok 5（含 `.bypass-audit.jsonl` 出现 `SKIP_REVIEW_DEBT` 行） |
| AC-5 实测 `found_count` 留档 | **pass** | 主仓 plan `:358` 记 38，并给出分布与「真实待办 0」的逐类判定；`cleanup-…-debt.md` 同步登记 |
| AC-6 判别力（调用点被删则测试必红） | **pass** | 实测 `sed` 改名后 ok 6 转 not ok，且第 2/3 条行为用例同红；还原后 8/8 |
| AC-7 `grep _check_review_debt_recorded` → 空 | **fail** | 实测 5 处命中（`_lib/gate.py` 定义体、`docs/architecture/improvement-check-mechanisms.md`、本 change 新增的「不得复活」断言自身引用该名、1 个 `.pyc`） |
| AC-8 bats 绿 + `--gates` 绿 | **pass** | bats 8/8；worktree 内 `./test.sh --gates` ✅ ALL PASSED（含 `openspec validate` 175 项 0 ERROR）；`pytest tests/unit/test_review_debt_checker.py` 13 passed |

## 三、失败项与路由建议

分类由项目真源给出（`_lib.verifier.classify.classify_failure` 与 `skills/rdd-verifier/scripts/classify_failure.sh` 结果一致）：

```
AC-1:proposal_drift
AC-7:proposal_drift
```

**两条都是 AC 文本问题，不是实现缺口**，因此按治理面 §verifier 产出契约路由 **planner 改 proposal**
（非回 builder 改代码）：

- **AC-1**：退出码需从 6 改 8。stale 的 `6` 目前散落在 **3 个工件 6 处**，且主仓与 worktree 各一份副本：
  - `proposal.md:64`（AC 本体）、`proposal.md:53`（Impact 缓解描述）
  - `design.md:97`（File Structure 表）
  - `specs/review-debt-recording/spec.md:9, 21, 41`（Requirement 正文 + scenario-1 + scenario-3）
  ⚠ spec delta 的 scenario 名必须保持不变（`openspec validate --strict` 要求 MODIFIED 保留原
  `scenario-1/2/3`，否则归档会静默丢判据）——改数值可以，改名不行。
- **AC-7**：该判据的对象（删 `_lib/gate.py` 死函数）已由 `ADR-0068` 决策 D1 移交
  `retire-gate-mechanism-registry`。建议**从本 change 移出**，或改写为可判且不越界的形态：
  「本 change 不得新增对 `_check_review_debt_recorded` 的**调用**」——现有 bats 的
  「不得复活」断言正是这个语义，已经绿。

## 四、遗留清扫复核（验证顺序第 5 步）

- 本次范围内无残留 TODO：实测 38 处命中全部是检测器词表与测试夹具，已逐类登记
  （`cleanup-wire-review-debt-gate-phase25-debt.md`）。
- 无注释掉的代码、无临时调试输出、无被 skip 的测试；上一版那条 skip 的历史 bats
  属 `test_rdd_verifier_self_contained.bats`，不在本 change 范围。
- 双根一致性：`tasks.md` 曾在主仓（已勾）与 worktree（未勾）分叉，导致
  `rddf rdd-verify --dry-run` 判「incomplete」——本次已把 worktree 副本对齐（5/5），
  两份现一致。这是 `ADR-0068` 之外另一条**双根陷阱**的现场证据。
- `.pyc` 命中（`_lib/__pycache__/gate.cpython-312.pyc`）属构建产物噪声，非本 change 引入。
- 未 push；三个提交均在本地（`69f87fcd` 分支 + `275dcec9`/`af88369e`/`b13188f6`/`bb63f614`/`66b4d343` 主仓）。

## 五、归档影响

`verifier_contract_check`（`_lib/archive.sh:712-724`）的语义是「canonical verdict cache 中**无 failed AC**」才算通过。
本判定为 `failed` ⇒ **P3 归档门会真实阻断**（不再只是缺记录时的 warning-only 兜底）。
这是期望行为：要归档必须先改 AC 文本并复验，而不是靠 `SKIP_VERIFIER_CONTRACT` 绕过——
该变量属于旁路，需理由且应写审计，本报告中不建议使用。

## 六、待用户确认（SKILL.md Step 4）

分类结果 `proposal_drift × 2` 需确认或改写（`y` / `n` / `e`）。确认后执行
`route_loop.sh wire-review-debt-gate-phase25 proposal_drift` 写入 loop 状态并路由。

## 七、追加：双审合并 + 修订清单勘正（2026-12-21）

对本报告 §三 的路由决定追加两轮外部审查，并按实测重开修订清单。

### 7.1 审查结论合并

| 审查者 | 结论 | 对本路由的判定 |
|---|---|---|
| critic（`ses_d6957634`，plan 档） | REJECT / mergeable: no | **方向成立**（`有条件成立`）：不构成「改判据以适应实现」；REJECT 的是**我给 planner 的修订清单不完备**（3 项 BLOCKER 级遗漏） |
| metis（`ses_d6957633`） | 材料 | 独立指出同一批遗漏，并额外发现**缓存失效机制**问题（§7.3，本报告作者已自验成立） |

### 7.2 作者原述被推翻之处（含本报告自身的数字，以及作者对 metis 的一次误驳）

与退出码 `6` 相关的**逐行清单**（合计 **16 行**；一行内多处者计为该行的修订面）：

| 工件 | 行数 | 具体行 |
|---|---|---|
| `openspec/changes/…/proposal.md` | 2 | `:53`（Impact 缓解）、`:64`（AC-1 本体） |
| `openspec/changes/…/design.md` | **6** | `:72,:85,:86,:87,:97,:98` |
| `openspec/changes/…/specs/review-debt-recording/spec.md` | 5 | `:9,:21,:41,:56,:64` |
| `.rddf/improvements/wire-review-debt-gate-phase25.md` | 3 | `:98`（What Changes 第 6 条）、`:108`（AC-1）、`:129`（Impact） |

另有 `.rddf/plans/wire-review-debt-gate-phase25.md` **9 行**（含 `:324` 那条
`grep -c "exit 6\|SKIP_REVIEW_DEBT"` 断言）——按 §7.5 第 6 条走**勘误注**，不逐处改写。

被推翻的原述：

- 本报告 §三 写「3 个工件 6 处」——错；本节初稿写「合计 18 处」也错。
- 本节初稿把 `proposal.md:34,:52` 计入 6 相关——**错**，那两行是「删 `_lib/gate.py` 死函数」的过期表述，
  属 §7.5 第 3 条的另一类修订，与退出码无关。
- 本节初稿反驳 metis「design.md 是 5 行不是 6 行，`:87` 实无 `6`」——**作者错**：
  `:87` 含「`SKIP_REVIEW_DEBT=yes` 无 reason ⇒ 6，有 reason ⇒ 非 6」。**metis 的 6 行是对的。**
- 计数依赖词形，任何「N 处」式汇总都不可靠：`spec.md:9` 写的是「exit code `6`」（`exit 6` 抓不到）；
  `improvement:160` 能被抓到，但那是**冲突记录与回填请求本身，必须保留原文**——它恰是本次修订的凭据。
  ⇒ **以本表逐行清单为准**，不复述聚合数。
- 行号引用错：`SKILL.md` 退出码表在 **`:510`**，非本报告 §三 写的 `:513`。
- 双根副本范围不止 `openspec/changes/`：`.rddf/improvements/` 在 worktree 下也有副本（实测存在）。

### 7.3 执行级陷阱：改 AC 不会让 verdict cache 失效（作者自验成立）

```
_lib/verifier/cache.py:183        is_cache_fresh = (cached["codebase_commit"] == 分支 tip)
_lib/verifier/protocol.py:335-357 validate_verdict_completeness 只比 ac_id 集合，不比文本
_cli/rdd_verify_cmd.py:437-445    无 --force / --fresh
.gitignore:47                     openspec/changes/ 不入库 ⇒ 改 AC 文本不可能改变分支 tip
```

⇒ 只要 AC 条数与 `AC-N` 编号不变，`rddf rdd-verify` 会**原样返回本次的 failed 判定与旧 AC 描述**，
看起来像「复验过」。这是比「有注册无调用」更隐蔽的同类缺陷（复用陈旧判定 ≠ 重新判定），
建议**单独立项**（本报告作者为 verifier，无权写 `_lib/`，故只登记不修）。

失效手段三选一（本次采 **(iii)**，不造无意义 commit、不动 `tasks.md` 以免重新引出双根分叉）：

(i) AC 条数由 8 减为 7 ⇒ 完整性报 missing ⇒ 自动判 stale；
(ii) 在实现分支落一个真实 commit；
(iii) 删除 `.rddf/state/verifier/.ac-verdict-wire-review-debt-gate-phase25.json`
（**保留** append-only 的 `.ac-verification.jsonl`，本次 69 行是 loop-1 的凭据）。

### 7.4 归档门的另一道前置（本次实测）

`_lib/verifier/archive_gate.py:241` 在比对缓存**之前**先看 registry 的 `state == "passed"`；
而 `.rddf/state/verifier/wire-review-debt-gate-phase25.json` **当前不存在**（`route_loop.sh` 尚未跑）。
⇒ 归档要绿需要两件事同时成立：registry 存在且 `state: passed`、canonical cache 无 failed AC。

### 7.5 修订清单（唯一有效版本，交 planner 执行）

1. **AC-1 数值 6→8**，按 §7.2 的逐行清单执行（16 行）：`proposal.md:53,64`；
   `design.md:72,85,86,87,97,98`；`spec.md:9,21,41,56,64`；`improvement:98,108,129`。
   ⚠ `improvement:160` 的 §Feedback 是冲突记录本身，**保留原文不得改**。
   行为断言**一字不动**（「经真入口跑」「stderr 含 `cleanup-<change>-debt.md`」「写审计」全部保留）。
2. **AC-7 原位改写、不缩减条数**（两位审稿一致倾向）：改 AC 文本于 `proposal.md:71` 与
   `improvement:115`，改为既有且现绿的机械形态——
   `grep -rn "_check_review_debt_recorded" skills/rdd-builder _lib/review_debt_checker.py` → 空
   （对应 bats `structural guard: the retired gate.py check is not revived here`）。
   理由：`openspec/changes/retire-gate-mechanism-registry` **尚未立项**（实测不存在），
   且 `wire-gate-mechanism-transitions.md:101` 写「检查实现一律保留」、`:119` 的 V-1 grep 串
   **不含该符号** ⇒ 移出即**零 owner**，等于把已登记的承诺弄丢。
3. **同族的过期表述随手修**（非 AC，4 行）：`proposal.md:34` 与 `improvement:72` 的
   「…；删 `_lib/gate.py::_check_review_debt_recorded`」子句、`improvement:103`（What Changes 第 8 条
   「删除 `_lib/gate.py:340` 的…」）、`proposal.md:52` 的「`_lib/gate.py`（删函数）」
   ⇒ 统一改为「不触碰 `_lib/gate.py`，删除随 `retire-gate-mechanism-registry`」，
   否则与 `proposal.md:57-60` 的决策回填并存即自相矛盾。
4. **spec delta 只改数值，不动 scenario 名与数量**（保留 `scenario-1/2/3` + 新增 3 条），
   `openspec validate --strict` 复核。
5. **improvement 与 proposal 的 `## Acceptance` 段必须逐字节一致**（`ADR-0065:75` +
   `proposal.md:3` 的 `ac_sharing: full`）；且该 improvement 文件 `:160` 的 §Feedback
   早已写明「请回填改进项 What Changes 第 6 条」——漏改无凭据。
6. **plan 的 9 处走勘误注，不逐处静默改写**（critic 建议）：plan 属实施记录，改写历史会与真源混淆；
   加一行「退出码已 6→8，依据 `SKILL.md:510` 既有表；`:324` 的 grep 断言同步失效」。
7. **双根同步**：`openspec/changes/…` 与 `.rddf/improvements/…` 各有主仓与 worktree 两份，
   写回后跑 `diff -r` 留证（当前 `openspec/changes/` 两侧一致，实测）。
8. **复验前置**：按 §7.3 (iii) 删 verdict cache → `route_loop.sh` 建 registry → 复验 →
   核对 `verdict[].description` 已是新文本、`failed_acs: []`、`verification_state: passed`、
   registry `state: passed`。loop 计数 2/3。

## 八、loop 2 复验结果（2026-12-21，验收闭合）

§7.5 八条全部执行完毕，并按 §7.3 的 (iii) 显式失效了缓存。

| 步骤 | 结果 |
|---|---|
| `route_loop.sh … proposal_drift` | registry 建立：`loop_count: 1`、`user_confirmed: true`、route `rdd-builder (P1 rewrite proposal, loop 1/3)` |
| 删 `.ac-verdict-*.json`（保留 `.ac-verification.jsonl`） | jsonl 由 69 行至 **70 行**（append-only 未破坏，loop-1 凭据保留） |
| AC 修订落点 | proposal 2 行、design **6** 行、spec delta 5 行、improvement 3 行；`improvement:169` 的 §Feedback 作为冲突凭据**保留原文**；意外残留 0 |
| 双根一致性 | `diff -r openspec/changes/…` 与 worktree 副本**完全一致**；`.rddf/improvements/` 两侧亦一致 |
| `openspec validate --strict` | `Change 'wire-review-debt-gate-phase25' is valid`；spec delta 的 **6 个 scenario 名与数量未变**（含原 `scenario-1/2/3`） |
| 复验证据（worktree 内实跑） | bats **8/8**；`grep -rn "_check_review_debt_recorded" skills/rdd-builder _lib/review_debt_checker.py` → **0**；`pytest tests/unit/test_review_debt_checker.py` 13 passed；`-k 'verifier or review_debt'` 223 passed |
| verdict 生成方式 | description 由项目自身 `parse_acs()` 产出（非手抄），经 `validate_verdict_completeness` 校验：8↔8、无问题 |
| registry 终态 | `state: passed`、`route: archive-ready`、`archive_ready: true`、`failed_acs: []`、`verdict_sha = 69f87fcd…`（= 分支 tip） |
| `check_archive_readiness()` | **`ready: true`**、`cache_present: true`、`cache_failed: false` |

### 复验中新发现并一并修掉的实现外问题

`design.md:85` 原写「`AUTO_APPROVE=1` 跑真脚本」——实测脚本 `:25-31` 会把该环境变量**无条件重置为 0**，
必须用命令行 `--auto-approve`。这是本会话做 bats fixture 时才暴露的，已连同 `design.md` 的退出码一起修订。

### 归档前置的状态

- AGENTS 明定的 `./test.sh --full --regression`：首轮已跑且 **✅ ALL PASSED**（bats 267/267 评估、
  未评估 0、已知失败 4、新增失败 0；pytest unit 4273、integration 201）；
  因 §7.5 修订发生在该轮之后，**已重跑第二轮**，结果待补记。
- 主仓存在未提交改动（improvement 内容、语料快照、plan 勘误、本报告）。归档会把分支合入 master，
  **脏工作树会导致 merge 失败或把无关改动混入**，故先提交再归档。
- 角色：本轮复验由 verifier 完成（窗口 `builder,verifier`，max 3，已用 1）；提交与 P3 归档需切回 builder。
