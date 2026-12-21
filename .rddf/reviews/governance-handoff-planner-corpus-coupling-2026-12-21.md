# 治理面移交：planner 写集与 improvement 语料账本的耦合

> 性质：**待决**（交 architect 判，属 `~/.config/opencode` 治理仓，不在本仓 rdd-workflow 内）
> 记录时间：2026-12-21｜记录者角色：builder（应用户「B」授权，为完成本次提交而临时切换）
> 本文件是执行期证据，按 `ADR-0014` 决策 6 的命名空间约定落 `.rddf/reviews/`。

## 症状

`add-improve` / planner 的 HARD-GATE 要求 planner **产出并维护** `.rddf/improvements/*.md`；
而测试账本 `tests/fixtures/proposals_corpus_snapshot.json` 把每份 improvement 的**生成物指纹**锁进
`tests/**` —— **该路径不在 planner 写集内**。结果是：planner 无法独立完成一次 improvement 修订提交。

本会话三次实测撞到同一堵墙（均为 commit-gate 实跑输出，非推断）：

| # | 触发动作 | 守卫报错 | 需要的补救 | 谁能做 |
|---|---|---|---|---|
| 1 | 新建 4 份 improvement 后提交 | `快照缺 add-test-coverage-baseline-gate ⇒ 同 PR 必须刷新快照` | 跑 `tests/fixtures/refresh_proposals_corpus_snapshot.py` | builder/general（planner 被写集拒） |
| 2 | P2.5 落债务回执（执行期证据） | 同上，语料 385→386，**两次**拒提交 | 同上 | builder |
| 3 | 回填决策到 2 份 tracked improvement（本次） | `test_generated_output_matches_golden_snapshot`：`debt-record-path-corpus-collision 的形态标签与快照不一致` | 同上 | builder |

第 2 项已由本仓侧裁决解决（回执迁出提案目录，见 `docs/adr/ADR-0014-…md` 决策 6）。
**第 1、3 项是治理面的**：只要 improvement 内容被授权角色修改，就必须有人同时能写 `tests/**`。

## 证据锚点

- planner 写集（机读投影，见 `~/.config/opencode/prompts/build.md` 的 `role-write-set:planner` 块）：
  `.rddf/roadmap`、`.rddf/roadmap.md`、`.rddf/improvements`、`improvement-suggestions.md`、
  `improvement-approved.md`、`.rddf/state/.planner-*`、`openspec/changes/*/proposal.md` —— **无 `tests/**`**。
- 账本的触发条件：`tests/fixtures/refresh_proposals_corpus_snapshot.py:36-46` 只统计
  **git 已知**文件（`git ls-files`），故「草稿不 add 就不红、一 add 或一改就红」——
  守卫把「提交动作」与「另一个角色的写权」绑在了一起。
- 断言位置：`tests/unit/test_generate_full_proposal_corpus.py:78`（缺项）、`:82`（形态标签不一致）。
- 本仓先例：`ADR-0064 增补 A` 用 `.rddf/reviews/ADR-0064-amendment-review.md` 承载修订证据
  （本文件沿用同一落点约定）。

## 候选（planner 不拍板，交 architect 选）

| 方案 | 代价 | 风险 |
|---|---|---|
| (i) 把 `tests/fixtures/proposals_corpus_snapshot.json` 单独加入 planner 写集 | 改一处政策投影 + 守卫测试 | 让 planner 拥有测试账本文件；范围若写宽成 `tests/**` 则等于放开 planner 改测试——**必须**是单文件粒度 |
| (ii) 放宽账本锁的粒度：只锁「语料计数 + 形态枚举分布」，不锁逐份内容指纹 | 改守卫与快照 schema | 会漏掉「提案写歪了但计数没变」这一类，判别力下降 |
| (iii) 把语料账本从 `tests/fixtures/` 移到 agent 层可写目录（如 `.rddf/config/` 或 `.rddf/reviews/`） | 迁移 + 路径引用改动 | `.rddf/config/` 在 layout manifest 是 `external-tool` owner，语义不符；放 reviews 又与「测试账本」定位冲突 |
| (iv) 承认为既定分工：improvement 修订提交一律由 builder/general 随刷随提，并在 `build.md` 的 planner 行显式写明该耦合 | 只改文档 | 隐成本被显式化，但 planner 仍不能独立交付；每次多跑一轮门（本会话实测 5-10 分钟） |

**本会话可观察到的成本**：方案 (iv) 的现状形态已经让我们为同一批内容跑了三轮完整门
（`--gates` + `--quick`），其中一次还因绝对路径被 `test_no_hardcoded_workspace_paths` 拒过。

我倾向 **(i)**（单文件粒度扩权）+ 附带把「刷新账本」写成 planner 的一句可执行动作；
但这是治理面判断，**留给 architect**，且实施需走治理面的 oracle → critic 双审
（`build.md` §审查配对 治理面行：改 `lib/**` 无豁免）。

## 本仓侧已做与未做

- 已做：债务回执迁出提案目录（`ADR-0014` 决策 6）；本次快照已刷新（388 条）；
  三次触发全部留痕于本文件。
- 未做（不在本仓权限）：`lib/role-policy.ts` 的 planner 写集、`prompts/build.md` 的投影块、
  以及 `build.md` planner 行对该耦合的说明。
