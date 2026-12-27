# workflow_signals fixture

- 截取来源：构造夹具（非真实数据，按 `.rddf/state/` 的 events/sessions 结构生成）
- 日期：2026-12-27
- 约束：只含结构字段（`session_id` / `kind` / `ts` / `state` / `end_reason`），不含会话正文、命令与绝对路径
- 用途：`mine_workflow_signals.py` 流程信号检测器的夹具
  - 根目录 `events.jsonl`：`phase_retry` 反例（同 owner `ses_retry_owner` + 同 kind `stage_builder`，24h 窗口内 2 次 `phase_started`，相隔 20h）
  - `clean/events.jsonl`：干净事件流（所有 `phase_started` 都有 `phase_completed`、verify 有父、同 owner 同 kind 只起 1 次）⇒ 4 个检测器均不命中
