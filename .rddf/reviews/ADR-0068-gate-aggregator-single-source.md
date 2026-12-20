# ADR-0068 审稿报告 —— 门控聚合层单一真源收敛 + 架构判据的验收边界

> 对象：`docs/adr/ADR-0068-gate-aggregator-single-source.md`（218 行，形态自检 ✓）
> 审查链：oracle 1 轮 → critic 第 1 轮（REJECT，2 BLOCKER）→ 改稿 → critic 第 2 轮（APPROVE，只验闭合）
> 预算：oracle 1/1、critic 2/2（已用尽，不再复审）
> 角色：architect（用户口令切换，`ses_d6f5827ecffeGsCmAfJy9zb1Rb`）；审查者均为只读 subagent，无降级（两次调用均成功，未启用内置自检清单替代）

## 一、意图检查点处置（§oracle 调用前的意图检查点）

| 情形判定 | 处置 |
|---|---|
| 意图是否明确且无 ≥2 种合理解读 | **是**。意图 = 消除「门控实现完整但流程不触发」+「验收判据面不含架构承诺」；范围边界由上游审计文档给定。⇒ 直接调 oracle，未走 metis（本 ADR 不占 improvement 级 metis 预算） |
| 是否需要问用户 | 需要，且已问：立项批准范围 + G-4 决策时机（`question` 两问）。用户结论：「批准全部 4 份，按建议顺序落盘」+「先落草稿，决策留到 architect 回合」⇒ 本回合即该回合 |
| 审查域声明 | 声明 `审查域: 其他审查`。本仓（rdd-workflow 项目根）**不是** `~/.config/opencode` 治理仓 ⇒ 不属治理面，判定行词表用 `判定:` 而非 `治理面判定:`，符合口径 |

## 二、oracle 第 1 轮（`ses_d6f2f4895ffe8ObVuz2L2bsxxc`）

**判定行原文**

- 决策点 A（G-4）：`判定: REJECT（等价调用方要求的 BLOCK）` —— (b) 的输入面在 CI 上为空
  （`git ls-files openspec/changes` = 0、`.rddf/state/` 被 `.gitignore:10` 排除），且 arch_done 4/4、
  ship_done 3/3 已有活执行点，接 CI 只会造出第三真源与恒绿 step。
- 决策点 B（G-1）：`判定: APPROVE（等价 PASS，附 2 个必闭条件）` —— exclude-with-presence 与治理面
  已生效契约同向，但「presence」必须升级为**映射闭合**，否则等于没门。

**主会话采纳与否决**

| oracle 结论 | 采纳情况 | 备注 |
|---|---|---|
| 否决「接 CI」(b) | **采纳**，改判 `chosen: c` | 决定性事实经本会话复核：`.gitignore:47` 排除 `openspec/changes/`、跟踪数 0 |
| arch_done 4/4 已有活执行点 | **采纳** | 据此**更正了自己的审计文档**（见第五节） |
| fail-open 全局翻转不可执行 | **采纳** | 本仓无 `state-vector.json` ⇒ 改为 D3 三态分级 |
| 「聚合器可达」取代「注册即可达」 | **采纳** | D4；键源不得用 `get_registered_check_names()`（D1 后该方法不存在） |
| 两个新 change 不得合并 | **采纳** | D8，理由是可判别力证据留档需要 |
| 存量数字 239 | **修正为 238** | 本会话用 `^[[:space:]]*[-*][[:space:]]*\[[ xX]\]` 逐文件循环自测得 238，ADR 采自测值并写明口径 |
| 归档 ADR 计数（451/336）| **采纳**（与本会话方法独立复算一致） | — |

oracle 自报：本回合两次 shell 被权限拒绝，已改用 `read`/`grep` 取同等证据。主会话未因此降档判定。

## 三、critic 第 1 轮（`ses_d6f23c5f0ffeD478FVBx2W2hiI`）

结论：`REJECT` / `mergeable: no` / `scope_exceeded: false`。BLOCKER 2 条（均属 arch BLOCKER 3/4 族：自相矛盾、把未决写成已决）。

- **BLOCKER-1**：处置表 #9 `deps_analyzed` / #10 `plan_review_dismissed` 标「迁至 change 粒度（见 D2）」，
  但 D2 唯一落点 `ChangeAlignmentReport.verify` 只含 ADR-0019 三项；两项在 `gate.py` 之外无任何执行点
  ⇒ 同一决策自相矛盾，实施方无法判断是迁移还是静默删除。
- **BLOCKER-2**：D3 引入 `skipped-missing-input` 却未定其对门结果的作用 / 退出码 / 如何进入
  `ChangeAlignmentReport` 的布尔结构；且现实现是 defensive-pass，而 In Scope 只写「调用方适配」⇒ 三处口径互斥。
  同族洞在「design.md 缺 ADR 引用 ⇒ 打印而非静默通过」处重复：打印完到底过不过未定。

**本会话复核**：两条均成立。且复核中发现比原述更硬的事实——#10 的判据读 state vector
（`gate.py:284`），而本仓 `.rddf/state/state-vector.json` 不存在 ⇒ 这两项过去从未产生过任何可观测拦截，
正确处置是**如实标「删」并登记覆盖损失**，而不是补一个落点。

SHOULD_FIX 5 条 + NIT 2 条**全部成立并修入**，其中一条是新增漏洞而非原稿瑕疵：
`archive_gate_check:778-780` 的 `FORCE_ARCHIVE_INCOMPLETE=yes` 为裸 `return 0` 且不写审计
⇒ D2 新门若置于其后即自带无痕旁路，与 D7 的豁免纪律不对称。已规定 D2 调用必须早于该早退，
并给该变量补 `audit_bypass_log`（V-2/V-5 承接）。

## 四、critic 第 2 轮（`ses_d6f1a0d71ffexXD0gkPRK81oIA`，只验 BLOCKER 闭合）

结论：`APPROVE` / `mergeable: yes` / `scope_exceeded: false`。

- BLOCKER-1：**已闭合**（`:67-68` 处置改「删」并如实标执行点为无；`:75-78` 新增处置理由段声明「不是零损失」；
  `:80-89` D2 只承接三项；备选表新增「#9/#10 迁到 change 粒度 → 拒绝」；Consequences 登记覆盖损失）。
- BLOCKER-2：**已闭合**（D3 四列判定表定义到作用层：默认进 `warnings` + `detail.severity="skipped"`、
  strict 进 `failed_checks` ⇒ 阻断、退出码沿用 0/1；In Scope 改列 `_lib/change_alignment.py` 为实质改动面；
  新增 V-7 使三态可验收。报告字段方案与现有字段集吻合，未承诺不存在的字段）。
- 新增 diff 未引入新 BLOCKER。
- 遗留 NIT（不入返工队列）：元数据 `AC 映射: 暂缺` 括注需在两个 change 立项后按「后续待办」回填。

## 五、本审查连带修正的上游材料

1. `.rddf/reviews/verify-gap-audit-2026-12-20.md` 追加「七之补 勘误」：原述「17 项全无执行点」为**过度陈述**
   ——`arch_done` 4 项与 `propose_quality_checks` 均有活路径（`ArchQualityReport.verify:857-860` 与
   `gate.py:381-383` 是同一批函数对象）。真缺口只有 ADR-0019 三项。教训：**grep 到定义 ≠ 没有执行点**。
2. 同一勘误补两个实测数：零 checkbox 归档 proposal 238/451、写过 `AC 映射` 的 ADR 9/67、`关联 change` 11/67。

## 六、收口动作与状态

| 动作 | 落点 | 状态 |
|---|---|---|
| ADR-0068 状态转「已采纳」 | `docs/adr/ADR-0068-*.md:3` | ✓（本文件即其指针） |
| ADR-0007 → 已替代 | 状态行 | ✓ |
| ADR-0019 In-Scope 载体条目加关系注（Decision 与判据仍有效） | `:90` | ✓ |
| ADR-0014 决策 5 与 In Scope 的 `register_gate_check` / `ship_done` 载体加注 | `:113,:128` | ✓ |
| ADR-0011「与门控机制的关系」段加归属更新 | `:343` 下 | ✓ |
| 关联 change | 以 `backlog:` 占位（D8 两个命名） | ✓（立项后由 planner 回填） |
| ADR 索引 / 链接 / 形态 / 一致性 | `adr_index_generator --write`、`check_md_links.py`、`adr_shape_check.sh`、doctor `docs-consistency` | 收口后重跑，见下 |

## 七、未纳入本决策（明确不做，非静默省略）

- **治理面文本对齐**：`~/.config/opencode/prompts/build.md:294-299` 的「判据来源第 4 项」与 D6 的
  `exclude + 映射闭合` 一致（映射本就是它要求的），但「ADR 判据不并入 AC 集」这一层需在该文件写明。
  属另一仓的治理面 ⇒ 登记为移交项，本会话未改。
- **Tier 2 代码级对齐**：承 `ADR-0019:95-97`，`暂不修复`。
- **56 份缺 Verification 章的 ADR 存量收敛**：`未来参考`，单立 convergence change；ADR-0060:86,93 明文不追溯。
- **`deps_analyzed` / `plan_review_dismissed` 的将来恢复**：`暂不修复`，恢复前须先设计 change 粒度输入面。
