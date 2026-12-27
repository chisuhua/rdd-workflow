# rddf_session_events_fragment（有界历史片段）

- 截取来源：本机 `.rddf/state/` 实测片段（2026-12-27 截取，脱敏）
- 日期：2026-12-27
- 约束：只含结构字段（`session_id` / `kind` / `ts` / `state` / `end_reason`），不含会话正文、命令与绝对路径
- 覆盖三类历史漂移最小样本：**悬空 stage**（`rds_000000000001`，orphaned 无 `phase_completed`）、
  **缺父 verify**（`rds_000000000002`，`phase_started` context 带 `parent_missing: true`）、
  **已终态但无事件**（`rds_000000000003`，completed 无 `phase_completed`）
