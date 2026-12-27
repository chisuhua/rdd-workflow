# rddf_session_consistency fixture（构造夹具）

- 截取来源：构造夹具（非真实数据），按 `.rddf/state/` 的 sessions / events 结构生成
- 日期：2026-12-27
- 约束：只含结构字段（`session_id` / `kind` / `ts` / `state` / `end_reason`），不含会话正文、命令与绝对路径
- 用途：AC-5 两面一致性核对函数的一致性夹具 —— 终态 session 数 == 有 `phase_completed` 的 session 数（missing = 0）
