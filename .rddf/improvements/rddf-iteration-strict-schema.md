---
优先级: P1
来源: "Session 复盘 2026-08-05 UsrLinuxEmu — AI 助手向 `.rddf/state/iteration.json` 写入 `archive_commit` / `feat_commit` / `tasks_note` 三个未声明字段，rddf 校验器静默把文件改名为 `.corrupt.<ts>` 并替换为空文件；用户无任何 stderr 提示"
阶段: v2.1
分类: infra-setup
类型: bug
状态: "✅ **已完成并归档**（2026-08-05 归档）"
---
**优先级**: P1 | **来源**: Session 复盘 2026-08-05 UsrLinuxEmu — AI 助手向 `.rddf/state/iteration.json` 写入 `archive_commit` / `feat_commit` / `tasks_note` 三个未声明字段，rddf 校验器静默把文件改名为 `.corrupt.<ts>` 并替换为空文件；用户无任何 stderr 提示
**阶段**: v2.1 | **分类**: infra-setup
**类型**: bug

## 架构依据

- **ADR-0017** (已采纳): iteration.json 是工作流核心状态文件，被 rddf 多处消费（status / iteration view / proposal status / iteration render）
- **`store.py::_backup_corrupt_file()`** 已有 corrupt 备份机制，但只在 `load()` 路径触发；read 路径（`_read_unlocked` / `state_reader.read_iteration`）对 schema 失败只返回 `None`
- **`fix-rddf-status-corrupt-message.md`** (P1, 2026-08-05) 解决了"corrupt 被误报为 not found"的 CLI 消息问题，但**没有解决 AI 写错字段时如何避免触发 corrupt 备份**
- **本提案范围**：fail-closed 策略本身正确（拒绝未知字段），但需要补 (a) 显式错误反馈 + (b) AI 写前预检 + (c) 合法字段白名单文档

### 本仓库实际复现 (2026-08-05 UsrLinuxEmu session 已验证)

```
$ ls -la .rddf/state/iteration*.json
-rw-r--r-- 1 ubuntu ubuntu 6568 Aug  5 23:59 .rddf/state/iteration.json

$ rddf status --iteration
📭 iteration.json not found
   initialize via: skill_use("propose", "<change-name>")
...
backed up corrupt iteration.json: /workspace/project/UsrLinuxEmu/.rddf/state/iteration.json -> /workspace/project/UsrLinuxEmu/.rddf/state/iteration.corrupt.20260805T155839844190
```

**触发链**：
1. AI 写入 `archive_commit` / `feat_commit` / `tasks_note` 三个额外字段
2. rddf schema 校验（jsonschema `additionalProperties: false`）抛 `ValidationError`
3. `_backup_corrupt_file()` 静默 rename 文件为 `.corrupt.<ts>` 并**清空** iteration.json
4. CLI 继续运行，`rddf status` 报 "not found"（误导信息 — fix-rddf-status-corrupt-message 正在修复）
5. 用户 / AI 还原只能 `git checkout -- .rddf/state/iteration.json`，**但 backup 文件留在工作区成为隐形垃圾**

## 范围

- **In Scope**:
  - `skills/_lib/cli/status_cmd.py`：在 `_mode_a` / `_mode_b` / `feature_cli` 三处**显式打印** schema 校验失败原因（`jsonschema.ValidationError.message` + 字段路径），不再折叠为 "not found"
  - 新增 `rddf iteration lint <path>` 命令：read-only 校验，不写备份，只输出哪些字段被禁止、哪些缺失
  - 新增 `rddf iteration allowed-fields` 命令：打印当前 schema 允许的所有字段名（per-change item 级别）
  - `skills/_lib/iteration/store.py::_backup_corrupt_file()` 失败时返回非零退出码 + 把原错误信息写入 `.corrupt.<ts>.reason.txt`（同一 ts）
  - 单元测试：覆盖 schema 校验失败时的 stderr 输出、lint 命令输出格式、backup 文件保留 reason
- **Out Scope**:
  - 不修改 iteration.json schema（任何 schema 演进留给独立 ADR）
  - 不修改 corrupt 备份的 `.corrupt.<ts>` 命名格式（已经有先例）
  - 不动 `fix-rddf-status-corrupt-message.md` 已经在做的 CLI 消息修复 — 本提案是它的**互补**（修消息 + 提供预检）

## 关键场景

- GIVEN iteration.json 含有 schema 不允许的字段（如 `archive_commit`），WHEN `rddf status --iteration` 运行，THEN stderr 显式打印 `"ValidationError: Additional properties are not allowed ('archive_commit' was unexpected) at path: ['changes', 9]"`，并打印 `Allowed fields: name, status, phase, ...`
- GIVEN iteration.json 含 schema-invalid 字段，WHEN `rddf iteration lint .` 运行，THEN 退出码非零，stdout 列出全部非法字段及合法字段白名单；不写 `.corrupt` 备份
- GIVEN `store.py::_backup_corrupt_file()` 被调用，WHEN 备份完成，THEN `iteration.corrupt.<ts>.reason.txt` 与 `.corrupt.<ts>` 文件并存，AI / 用户能精确诊断
- GIVEN AI 调用 `rddf iteration allowed-fields`，WHEN 返回字段白名单，THEN AI 写入前可对照（推荐路径：`rddf iteration allowed-fields >> allowed.txt`）

## 技术约束

- MUST 沿用 `jsonschema.Draft7Validator`（项目已有依赖）
- MUST NOT 修改 `additionalProperties: false` 策略（fail-closed 是设计选择）
- MUST 把 lint / allowed-fields 暴露为 rddf 子命令，而非只有 Python API
- SHOULD 在 `rddf status` 输出末尾增加一行 `Hint: run 'rddf iteration lint' to diagnose`，方便用户自检

## 验收标准

- 3 个新 rddf 子命令（`status` 增强 / `lint` / `allowed-fields`）可用
- 1 个回归测试：手工制造 schema-invalid 字段 → 运行 `rddf iteration lint` → 退出码 1 + 错误信息明确
- 1 个回归测试：手工制造 schema-invalid 字段 → 运行 `rddf status` → stderr 含具体 ValidationError 消息
- `.corrupt.<ts>.reason.txt` 在所有 corrupt 备份路径上自动生成
- 所有现有 bats / pytest 测试通过
