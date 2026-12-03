# ADR-0065 审稿记录

> **审稿对象**: `docs/adr/ADR-0065-p0-input-contract.md`（rdd-builder P0 输入契约）
> **档位**: arch（ADR 产物）
> **预算**: oracle 1 轮 + critic 1 轮；出现 BLOCKER 允许 1 次复审（只验闭合）
> **意图检查点**: 意图与范围边界由用户指令链给出（「先 ADR-0049 裁决再立项」→ 形态 A），无 ≥2 种合理解读的意图缺口 ⇒ 未额外调 metis

## 第 1 轮 · oracle（会话 `ses_dc55444e8ffeptNggU2lJL3soF`）

**输入**：可判定意图陈述（解决「一 improvement 拆 2 change 时第二个 change 无法立项」）+ 范围边界（只裁 P0 输入契约与 0049/0050 状态归置；不实施改名；不改 rdd-quick 契约与 improvement 7 段格式）+ 9 条实测事实 + 三个候选形态（A 新增 ADR / B 增补 0049 / C 只改实现）。

**判定**：`APPROVE`（对象 = 形态 A：新增 ADR 首次立契 + 同一 change 内归置 0049/0050 状态；**B、C 否决**），附三硬条件。

采纳进 ADR 的结论：

| 结论 | 落点 |
|---|---|
| 定性是「契约从未存在」，不是「实现回归 ADR-0049」 | ADR 背景段 |
| 主备矛盾应按**用途分治**消解：生成真源 = improvement，AC 计数源 = proposal 优先 | Decision 1 |
| 来源解析四级（CLI > handoff 持久化 > basename > fail-loud），且优先级形状照抄 `feedback_resolver` 但**不复用其单数 `change:` 字段**（基数方向相反，表达不了 N:1） | Decision 2 |
| fail-loud 必须落在**脚本入口、auto-pick 之前**，否则「都缺」从 case 5 溜走 | Decision 3 |
| `grep -c … \|\| echo 0` 的双打印是独立 bug，同批修 | Decision 4 |
| 多 change 派生选「全量共享 + 机读标记」，拒绝纯散文注释；子集分配登记为后续挂点 | Decision 5 + 后续挂点表 |
| 0049/0050 状态归置**同批完成**，未核实项须用 README 既有词表「已采纳，状态待核实」 | Decision 6 |

**oracle 给出的「已排除替代方案」**（B 增补 0049 / C 只改实现 / 整体复用 feedback_resolver / 复制 improvement / 入口无条件 fail-loud / 全面 proposal-primary / 只修数字归一）连同真实代价，全部收录进 ADR 备选方案表。

## 主会话对 oracle 的两处纠偏（不照抄）

1. **分支归属**：oracle 首轮沿用了我当时提供的（错误的）分支表。我自己的 bash 实测随后证明其说法反了 —— 正确实测：两文件都缺 ⇒ `AC_COUNT=0`（`:54` 初值）⇒ 走 **case 5**；「文件存在但 0 条 checkbox」⇒ `"0\n0"` 比较报错 ⇒ 走 **case 1**。oracle 在补充轮次中给出的推导与我的实测一致，最终结论以**实测**为准（ADR 背景段的分支表即实测版本）。
2. **新增事实**：`ADR-0050:86` 的标题自称「AC count 数据源 (per ADR-0049 Decision 4)」，而 `:88-89` 写的主备顺序恰与 `ADR-0049:55` 相反 —— 由我核实并写入背景段，成为「双待采纳已在作者侧造成实际转写错误」的证据（也是否决 B 的一条论据）。

## 第 1 轮 · critic（会话 ses_dc5478e37ffeh5weSRnJMvAKTn）

**判定**：`APPROVE_WITH_CONDITIONS` · `mergeable: yes` · `scope_exceeded: false` · 无架构级 BLOCKER。

critic 已对读 ADR-0047/0048/0049/0050/0060/0064、README 状态词表、`phase0_approval.sh` 全文、rdd-builder / rdd-quick SKILL 相关段与本篇全部引用行号。三个 focus 的逐项结论：

| focus | 结论 |
|---|---|
| 1 `Supersedes` 与「从未生效」是否自证循环 | **不矛盾、非循环**：归置必要性的依据是「矛盾文档持续误导 + 无机制捕获」，不依赖「归置后被本篇取代」这一结果；未核实项有 README 降级词兜底（词表条目实存于 `docs/adr/README.md:250`） |
| 2 豁免集合可否绕过 / 误堵现网路径 | 不冲突：治理面 `build.md:536` 早已登记「缺 improvement 只留骨架……不得写成已决」，本篇即该登记项的契约化；E3 与 `skills/rdd-quick/SKILL.md:94-96`（`--from-builder` 复用 rdd-builder 已生成的 proposal.md）同向，只是把隐式依赖上提为 fail-loud；ADR-0048 `:153-155` 只规定反馈路由 2/3/4 的退出码，与 E1 给执行路由新增的非零退出正交，且被 E4 显式豁免 |
| 3 未决写成已决 / 采纳范围越界 | Decision 5 属**披露充分的分期**（正文明说「实为不可判」+ 缓解 + 根治挂点）；Decision 6 的「已实施」主张经抽查成立，D4 有意排除在实施清单之外 |

### finding 逐条处置

| # | finding | 处置 |
|---|---|---|
| SF-1 | 元数据 `Supersedes` 未注记「同批归置后取代」次序 ⇒ 单读元数据（索引抓取、他 ADR 引用）者会得到「推翻两个生效契约」的不准确图景 | **已修**：拆为 `Supersedes` + `取代性质` 两行，写明「被取代的两条出自待采纳候选稿 ⇒ 本篇是首次立契」，并指向 Decision 6 |
| SF-2 | 正文称机读字段「由 `generate_full_proposal.py` 发射……缺口在 bash 调用侧」事实不准：该脚本无任何 `ac_sharing` / `source_improvement` 发射逻辑（`:135/:153` 的 siblings 是缩进解析注释），`IMPROVEMENTS_PATH` 只说明源可读 | **已修并经本仓复核**（`grep -c "ac_sharing\|source_improvement"` = 0）：改为「缺口在两侧 —— python 侧新增发射 + bash 侧传入 improvement 名与兄弟 change」，避免立项估工踩空 |
| SF-3 | Decision 6 的行号与 Decision 编号映射不精确 | **已修并重新核实**：D1/D2 → `SKILL.md:98`（标头即记 per Decision 1,2,4）；D3 → `SKILL.md:150`（同名标题「Conflict 兜底：planner advisory 优先」）；D5 → `SKILL.md:257/:295` + `phase0_approval.sh:316-349` + `test_rdd_builder_phase0_llm.bats` |
| NIT | `siblings: [...]` 元素结构未定义，V-6 只断言字段存在 ⇒ 两次实施可能产出不同形状 | **已修**：Decision 5 定死 `{change, archived_at, commit}`；未归档的兄弟只填 `change` |

### 归置执行中的一次自纠

0049 / 0050 的 Status 改写脚本**被本仓形态门的 `status_line_too_long`（>200 字符）判据当场拦停**：我为 `Supersedes` 加的次序注记含「状态」二字、长 282 字符 ⇒ 校验在写入 0049/0050 之前即退出（索引当时仍显示两者「待采纳」）。修正为「不含关键词的独立短行」后重跑：三份 ADR 合规、`_lib/adr_index_generator.py --write` 重生成索引（0049/0050 已转「已采纳」带取代注记，0065 为「已采纳，未实施」），`./test.sh --gates` 全绿（形态增量门新增 0）。

### 预算

oracle 1 轮 + critic 1 轮 ⇒ 用满既定预算；无 BLOCKER ⇒ 不触发复审。3 条 SHOULD_FIX 与 1 条 NIT 全部当场修毕，未进 backlog。

## 形态门与门禁现状

- `./test.sh --gates`：✅ ALL PASSED（含 ADR 形态增量门「新增 0」；索引 `--check` rc=0；`openspec validate --all` 171 passed）
- ADR-0065 正文 137 行（预算 ≤250）；章节词表已对齐形态门（`## 背景` 而非 `## 背景与问题`，`## Verification` 为 h2）
