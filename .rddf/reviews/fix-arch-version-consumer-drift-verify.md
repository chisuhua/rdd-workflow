# fix-arch-version-consumer-drift — 验收报告（rdd-quick 旁路）

- **路径**：rdd-quick（ADR-0047 / ADR-0048 mode a，从 rdd-builder P0 选项 5 派发）
- **AC 来源**：`.rddf/plans/quick-fix-arch-version-consumer-drift.md` 的 `## Acceptance` 段（2 条；quick 路径的 AC 唯一来源，不取 proposal.md）
- **实现锚点**：`f3be09a5`
- **判定**：**2 pass / 0 fail / 0 partial**
- **复杂度**：simple（planner advisory = `recommended_route: simple`，AC ≤ 2 ⇒ 跳过 Metis/Oracle；用户 P1 确认 = 2026-12-08 口令「切 builder 开个小 change 清掉」）
- **已用轮次**：1（无重试）

## 逐条判定（verdict JSON，字段对齐 rdd-verifier 的 VERDICT_ITEM_SCHEMA）

```json
[
  {
    "ac_id": "AC-1",
    "description": "`arch_audit_check` 对 `version` 为 1 / 2 / 3 的 handoff **不产生** version finding；对未知版本（如 99）**仍产生**一条 WARNING（不误放行）。",
    "status": "pass",
    "confidence": 0.98,
    "evidence": [
      {
        "tool": "Bash",
        "query": "python3 -m pytest tests/unit/test_arch_audit_check.py -q",
        "result_summary": "22 passed（新增 3 条：v3 → INFO 摘要、version 1/2/3 均无 version finding、未知版本仍 WARNING 且文案含 expected 1, 2 or 3）"
      },
      {
        "tool": "Bash",
        "query": "grep -n 'not in (1, 2, 3)' skills/rdd-doctor/scripts/checks/arch_audit_check.py",
        "result_summary": ":197 命中 —— 版本接受集合已含 3；schema 侧 _lib/schemas/arch_handoff_schema.json 的 enum 为 [1,2,3]"
      }
    ],
    "reasoning": "先红后绿已实测：改前 v3 触发「unknown schema version: 3」WARNING（3 条新用例红），改后 22 passed；未知版本仍走同一 WARNING 分支，不误放行。"
  },
  {
    "ac_id": "AC-2",
    "description": "`_check_handoff_actionable` 的 docstring 不再出现「`version` is 1」，且明确写出接受 1 与 3；既有 `_check_handoff_actionable` / arch 门测试仍全绿（接受集合本身不变）。",
    "status": "pass",
    "confidence": 0.97,
    "evidence": [
      {
        "tool": "Bash",
        "query": "python3 -m pytest tests/unit/test_arch_quality_gate.py -q",
        "result_summary": "62 passed（含新增 docstring 一致性用例；改前该用例红）"
      },
      {
        "tool": "Bash",
        "query": "grep -n 'version. is 1 or 3' _lib/arch_quality_gate.py",
        "result_summary": ":708 命中 —— docstring 已写「version is 1 or 3 (consumer compatibility; the writer emits 3)」；实现仍是 not in (1, 3)，未改"
      },
      {
        "tool": "Bash",
        "query": "python3 -m pytest tests/unit/ -k 'arch_quality or arch_audit' -q",
        "result_summary": "92 passed（既有 arch 门与 doctor 用例不回归）"
      }
    ],
    "reasoning": "docstring 与实现已一致；接受集合本身未动（`(1, 3)`），行为面零变化，符合 AC 的「只改文档」边界。"
  }
]
```

## 遗留清扫（本次范围内）

- 无新增 TODO / FIXME / 注释掉的代码 / 临时调试输出。
- 无 skip 的测试。
- 改动共 2 个实现文件 + 2 个测试文件，均为最小改动；无新增依赖。

## 已知边界（不隐瞒）

1. **本 change 无 delta**（纯 tooling）⇒ 该 openspec change 的 `.openspec.yaml` 需 `skip_specs: true`，否则 `openspec validate` 报「Change must have at least one delta」。这是仓库既有的坑（P0 对无 delta 的 change 不落该字段，见 `.rddf/improvements/fix-wallclock-perf-assertion-residue.md` 的登记），本 change 手工补齐。
2. **本仓自身测不出这条**：本仓 `.rddf/state/.arch-handoff.json` 是 2026-08-15 的 **v2 旧件** ⇒ doctor 走的是「v2 valid」分支；新用例用 tmp fixture 覆盖 v3。
3. **其它可能的滞后消费者未扫**：本次只钉 doctor 这一处已实测的；ADR-0066 勘误段已登记「其它消费者另案」。

## 复现命令

```bash
python3 -m pytest tests/unit/test_arch_audit_check.py -q
python3 -m pytest tests/unit/test_arch_quality_gate.py -q
python3 -m pytest tests/unit/ -k "arch_quality or arch_audit" -q
./test.sh --gates && ./test.sh --quick
openspec validate fix-arch-version-consumer-drift --strict
```
