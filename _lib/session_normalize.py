"""字段归一化单一真源（ADR-0064 Decision 5）。

**为什么存在**：`sessions_schema.json` 把 `owner_opencode_session_id` 正名为
`execution_session_id`（记的是**执行体**，不是发起者），而存量 `sessions.json`
记录仍带旧字段名。schema 的 session 级 `additionalProperties: false` +
`required` 会把旧记录判为不合规 ⇒ 读取路径必须在 **jsonschema 校验之前**做
字段归一化。

**契约（护栏 G-1 / AC-1）**：
- **纯函数**：不改写入参，返回新对象；
- **幂等**：`normalize(normalize(x)) == normalize(x)`；
- **不写回**：本模块**不碰文件系统** —— 写回由调用方决定，且本 change 明确禁止读时写回。

**落点为什么在中性目录**：`_lib` 不能反向 import dash 命名的
`skills/rddf-session/...`（那会再生成一份 dash-bridge —— 正是本 change 要消除的债）；
`skills/rddf-session/scripts/rddf_session_pkg/` 与 `_lib/` 都能 import 本模块。
"""
from __future__ import annotations

from typing import Any, Dict

#: 旧字段名（存量记录用）→ 新字段名
OLD_OWNER_FIELD = "owner_opencode_session_id"
NEW_OWNER_FIELD = "execution_session_id"

#: 归一化时补默认值的可选字段（缺省即「非 delegate / 未知来源」）
_OPTIONAL_DEFAULTS: Dict[str, Any] = {
    "front_session_id": None,
    "owner_source": None,
    "execution_scope": "local",
}


def normalize_session_record(rec: Dict[str, Any]) -> Dict[str, Any]:
    """归一化单条 session 记录（纯函数 · 幂等 · 不改入参）。"""
    if not isinstance(rec, dict):
        return rec
    out = dict(rec)
    if NEW_OWNER_FIELD not in out and OLD_OWNER_FIELD in out:
        out[NEW_OWNER_FIELD] = out[OLD_OWNER_FIELD]
    out.pop(OLD_OWNER_FIELD, None)
    for key, default in _OPTIONAL_DEFAULTS.items():
        out.setdefault(key, default)
    return out


def normalize_sessions_document(doc: Dict[str, Any]) -> Dict[str, Any]:
    """归一化整个 sessions 文档（纯函数 · 幂等 · 不改入参）。

    ⚠ **不补造 `sessions` 键**：文档级 `required: [version, sessions]` 是格式门，
    若归一化替缺失的 `sessions` 补上空数组，损坏的状态文件就会被伪装成合法
    ⇒ doctor 不再报 CRITICAL。只归一化**已存在且是数组**的 `sessions`。
    """
    if not isinstance(doc, dict):
        return doc
    out = dict(doc)
    sessions = out.get("sessions")
    if isinstance(sessions, list):
        out["sessions"] = [normalize_session_record(s) for s in sessions]
    return out


__all__ = [
    "OLD_OWNER_FIELD",
    "NEW_OWNER_FIELD",
    "normalize_session_record",
    "normalize_sessions_document",
]
