# ADR-0064 增补 A/B 审稿记录（2026-12-15 · architect）

> 审查对象：`docs/adr/ADR-0064-session-layering-contract.md` 文末「## 增补（2026-12-15 · architect 裁决）」段
> 触发：improvement `sync-session-field-rename-propagation`（AC-2）与 `cleanup-rddf-session-residue`（AC-4）的「前置：architect 裁决」
> 预算：oracle 1 轮（可随修订重跑同一轮）+ critic 2 轮（第 1 轮 REJECT → 修订 → 第 2 轮只验闭合）

## 轮次摘要

| 轮 | 审查者 | 结论 | 处置 |
|---|---|---|---|
| 1 | oracle | REJECT（判定：两处推理不成立 + 事实错误 + 未对账不变量） | 全部 finding 并入第 2 版（见下） |
| 1 | critic（arch 档） | REJECT / mergeable=no（1 BLOCKER + 7 SHOULD_FIX + 4 NITS） | 全部 finding 并入第 3 版（见下） |
| 2 | critic（arch 档） | 只验第 1 轮 BLOCKER/SHOULD_FIX 闭合 | 见文末 |

## oracle 第 1 轮 finding 与处置

| # | finding | 处置 |
|---|---|---|
| O-1 | 增补 A 推理倒置：「本仓无读路径 ⇒ 归一化无落点」与「改名是 breaking」互相抵消；`ls .rddf/state` 无 state_vector 文件、真实路径是 `.rddf/state/state-vector.json`、doctor 映射键名不匹配 ⇒ 校验路径本身是死的 | 采纳：改为**取证分级**（已证事实：无读者/写者、无数据文件、校验路径死；未证假设：spoke 存量不可取证）⇒ 结论表述为「本仓改名零破坏面，但正名收益也为零」 |
| O-2 | events 侧「有意不对称」的三条理由（派生流可重建 / 历史键固化 / 活写者）在 state_vector 一条都不成立 | 采纳：改述为**有意的范围裁剪**，删「与 events 侧同族」 |
| O-3 | 缺 revisit 触发条件；`active_sessions[]` 装不下 Decision 5 的四字段记录 | 采纳：新增「revisit 触发条件（出现写者/读者即重开 + 同批补三字段）」 |
| O-4 | 判据 3 无目标措辞，可能诱导改公开参数名；improvement 把容器写成 `sessions[]`（实际 `active_sessions[]`） | 采纳：给出目标措辞 + 「不得改公开参数名」；并把 `sessions[]` 错处登记为「已知错处（实施时勿照抄）」 |
| O-5 | 增补 B「metrics 从未是版本 bump」被归档记录否证（两个 change 各自声称 v2→v3） | 采纳：改述为**「约定选择，非勘误」**，并列两份归档记录为「两次声称」 |
| O-6 | 增补 B 自相矛盾：const=v3 又宣称不承载谱系；真源串把 `version.const=v3` 写进句子 ⇒ 两轴重新耦合 | 采纳：谱系串与 const 解释**拆开**（谱系串只写谱系） |
| O-7 | 三条仓内不变量未对账（doctor `const != v1` WARNING / README「必须 bump」规则 + 表列 v1 / ADR-0016 全文无 `version.const`） | 采纳：补「对账已存在的仓内不变量」段；并把 const 约定的出处改指归档 change `fix-schema-version-field` D3 |
| O-8 | 备选集缺「回退 v1」；未引用 `test_schema_version_field.py:29` 白名单 | 采纳：补第三选项及其成本（`test_session_metrics.py` 钉 v3），并引用白名单 |
| O-9 | 「三处」未指名 + 真源串有损（丢了 v3 的 intent/`last_seen_offset` 与 v4 intents） | 采纳：真源串改为 `properties.version.description` **原文逐字**；「三处」点名到 `file:field` |

## critic 第 1 轮 finding 与处置

| # | finding | 处置 |
|---|---|---|
| C-1（BLOCKER） | 与已签批 **ADR-0040**（`schema v3 add session metrics opt-in 字段`，已采纳 2026-09-01）冲突：其 Decision 明写「v2 → v3」且 `e6b95a1b` 把顶层 `version.const` 改成 v3；增补只引两个 archived change，遗漏权威主张者 ADR-0040 ⇒ 「v3 无从分辨」的证据枚举不完整 | 采纳：增补 B 增设**「本增补修订 ADR-0040 的版本声明」**段（其**字段决策不变**），并查明真相：`v3` 实际先指向 metrics（`e6b95a1b` 2026-09-01），ADR-0055:14 记「ADR-0040 声称的 v3 metrics 未落地」是**当时的事实错误**；ADR-0064 头部 `Amends` 行增列 ADR-0040；ADR-0040 文件加修订指针行 |
| C-2 | README 措辞「改载荷结构时 bump `properties.version`」与 Decision 5「数据 version 恒为 1」相冲 | 采纳：改为「更新 `properties.version.description` 的**能力谱系**（载荷 `version` 值恒 1，per Decision 5）」 |
| C-3 | 谱系串不含 `metrics`，而 cleanup 的 AC-3 默认出口是**删除** `metrics` ⇒ 条件互斥；删除路径还撞 `test_no_stale_dup_layer.py:148` 守卫 | 采纳：增补 B 增设**「`metrics` 的谱系归属（条件式）」**段（两出口各自要求 + 守卫同步），并声明「两出口都必须保证谱系串 ↔ schema 实际字段相符」 |
| C-4 | Decision 5 字段表未限定作用域，与增补 A 并读像互斥指令 | 采纳：表后加「作用域限定（2026-12-15 增补 A 补记）」 |
| C-5 | 审稿过程日志写进 ADR 正文（违 ADR-0060 形态契约） | 采纳：从依据行删除轮次记录，改为指向本审稿记录文件 |
| C-6 | Status 行未反映增补待实施 | 采纳：新增独立「增补状态」行（不改 `**状态**` 行 ⇒ ADR 索引表不变） |
| C-7 | 缺独立「后果 / 代价」小节；缺承重安全事实（顶层 `version` 是 JSON Schema **未知关键字**，校验器忽略 ⇒ 回退 const 零校验影响） | 采纳：新增「后果 / 代价」小节并写入该事实 |
| C-8 | README「Version」列口径未裁决（state_vector / ac_verdict_cache / sessions 三行混读两轴） | 采纳：增补 B 明确该列 = **载荷契约版本**；本增补只订正 sessions 行，其余既存偏差（ac_verdict_cache v2 vs payload 1、state_vector v1 vs payload 2.0、state_vector 路径写 `.state-vector.json` vs 真实 `state-vector.json`）**登记为 follow-up**，不在本次范围 |
| C-9 | cleanup AC-3 删 `metrics` 会撞 `test_no_stale_dup_layer.py:148` 守卫 | 采纳：写入 C-3 的条件式段（属 cleanup change 的实施范围） |
| N-1 | 坐标应为 `state_vector_schema.json:120`（字段本体）/`:104`（容器） | 采纳 |
| N-2 | 「Decision 5 明文保留的公开参数名」措辞略强 | 采纳：改为「公开参数名（保留以免破坏调用方，per `_commands.py:204`）」 |
| N-3 | 「为何不升 v4」两条理由次序 | 采纳：决定性理由（两轴耦合）置前，白名单成本置后 |
| N-4 | 「不是 ADR-0016」括注易被误读 | 采纳：改为「ADR-0016 不是该约定的出处 —— 它的 `:146` bump 条款针对 handoff 载荷版本，与本轴同向且不冲突」 |

## 本次交付的验证锚点（实施批次的回归命令）

```bash
python3 -m pytest tests/unit/test_schema_version_field.py tests/unit/test_session_metrics.py \
  tests/unit/test_no_stale_dup_layer.py tests/unit/test_sessions_schema_v3.py \
  tests/unit/test_session_schema_v2.py -q
bash skills/rdd-arch/scripts/adr_shape_check.sh docs/adr/ADR-0064-session-layering-contract.md
python3 _lib/adr_index_generator.py --check
grep -rn "sessions_schema.json" docs/ skills/ | grep -i "v[0-9]"
```

## 遗留登记（不在本次范围）

- `doctor-state-schema-version-metadata`：`state_schema_check.py:78` 的 version 元数据子检查恒死（`resolve_real_lib_path("schemas")` 传目录）—— 修好后将按本裁决口径（const 恒 v1）判，故 sessions 不应新增告警（可作回退正确性的反向验证）。
- `docs/schemas/README.md` 其余行的 Version / 路径偏差（见 C-8）。
- `state_vector_schema.json` 若出现写者/读者 ⇒ 重开增补 A（revisit 触发条件）。
