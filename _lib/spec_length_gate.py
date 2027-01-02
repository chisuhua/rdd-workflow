"""归档后 spec 体量门（fix-archive-chain-guardrails AC-6）。

`openspec archive` 会把 change delta 合进 `openspec/specs/`，Requirement 正文可能
随之跨过 500 字符阈值（`openspec validate` 的 `very long` WARNING）。既有守卫
`tests/unit/test_spec_requirement_length.py` 只在**全量回归**时才发现 ⇒ 发现点与
引入点相隔一整轮。

本模块在归档后当场做同一判定：
- **复用** `tests/unit/test_spec_requirement_length.py::_very_long_for`
  （含 `_strip_injected` 第二口径）—— **不重写解析**（技术约束）。
- 对比冻结清单 `FROZEN_VERY_LONG`：命中（新增 very long）⇒ **点名**
  spec id + `requirements[N]` + 当前字符数 + 冻结清单更新指引，返回 1。
- `openspec` CLI 缺失 / stdout 非 JSON / 冻结守卫模块缺失 / `openspec/specs/`
  缺失 ⇒ **可见 skip**（打印原因，返回 2）—— 不得静默 pass。

退出码：0 = 通过；1 = 体量门报红；2 = 跳过（无法评估，原因已打印）。
"""

from __future__ import annotations

import importlib.util
import re
import shutil
import sys
from pathlib import Path
from typing import Optional

__all__ = ["run_spec_length_gate", "requirement_texts", "utf16_len"]

_HEADER_LINE_RE = re.compile(r"^#{1,6}\s")
_REQUIREMENT_HEADING_RE = re.compile(r"^###\s+Requirement:\s*(.*)$")
_FENCE_OPEN_RE = re.compile(r"^\s*(```|~~~)")
_METADATA_LINE_RE = re.compile(r"^\*\*[^*]+\*\*:")
_SECTION_HEADING_RE = re.compile(r"^#{1,2}\s")


def utf16_len(text: str) -> int:
    """JS `String.length` 口径（UTF-16 code units）—— openspec 用 `.length`。"""
    return len(text.encode("utf-16-le")) // 2


def _requirement_blocks(spec_text: str) -> list[tuple[str, list[str]]]:
    """Parse `## Requirements` 下的 `### Requirement:` 块（文档顺序）。"""
    lines = spec_text.splitlines()
    has_req_section = any(
        _SECTION_HEADING_RE.match(ln) and ln.strip().lower().startswith("## requirements")
        for ln in lines
    )
    blocks: list[tuple[str, list[str]]] = []
    in_requirements_section = not has_req_section
    current_title: Optional[str] = None
    current_body: list[str] = []

    def flush() -> None:
        nonlocal current_title, current_body
        if current_title is not None:
            blocks.append((current_title, current_body))
        current_title = None
        current_body = []

    for line in lines:
        m = _REQUIREMENT_HEADING_RE.match(line)
        if m:
            flush()
            if in_requirements_section:
                current_title = m.group(1).strip()
            continue
        if _SECTION_HEADING_RE.match(line):
            # level 1/2 heading ends the current requirement block
            flush()
            in_requirements_section = line.strip().lower().startswith("## requirements")
            continue
        if current_title is not None:
            current_body.append(line)
    flush()
    return blocks


def _extract_requirement_body(body_lines: list[str]) -> str:
    r"""同 openspec `extractRequirementBody` 口径（1.14.3）：

    - fence（``` / ~~~）内的行跳过、且 fence 内的 `#` 不当作标题
    - 遇到首个标题行（`^#{1,6}\s`）即停（通常是 `#### Scenario:`）
    - 空行跳过；逐行 `trim()` 后以 `\n` 连接
    - `**X**:` 元数据行（如 `**ID**:` / `**Priority**:` / `**Rationale**:`）
      不算正文，只在没有正文时充当 body
    """
    captured: list[str] = []
    metadata: list[str] = []
    in_fence = False
    for line in body_lines:
        if _FENCE_OPEN_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if _HEADER_LINE_RE.match(line):
            break
        t = line.strip()
        if not t:
            continue
        if _METADATA_LINE_RE.match(t):
            metadata.append(t)
            continue
        captured.append(t)
    if captured:
        return "\n".join(captured)
    return "\n".join(metadata)


def requirement_texts(spec_file: Path) -> list[str]:
    """该 spec.md 的 requirements（文档顺序）的「Requirement text」（含空 body 回退标题）。"""
    try:
        text = spec_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    out: list[str] = []
    for title, body_lines in _requirement_blocks(text):
        body = _extract_requirement_body(body_lines)
        out.append(body if body else title.strip())
    return out


def _spec_file_for(specs_dir: Path, spec_id: str) -> Optional[Path]:
    for cand in (specs_dir / spec_id / "spec.md", specs_dir / f"{spec_id}.md"):
        if cand.is_file():
            return cand
    return None


def _char_count(specs_dir: Path, spec_id: str, path_label: str) -> Optional[int]:
    m = re.match(r"requirements\[(\d+)\]$", path_label)
    if not m:
        return None
    spec_file = _spec_file_for(specs_dir, spec_id)
    if spec_file is None:
        return None
    texts = requirement_texts(spec_file)
    idx = int(m.group(1))
    if 0 <= idx < len(texts):
        return utf16_len(texts[idx])
    return None


def _load_frozen_module(project_root: Path) -> Optional[Path]:
    pkg_root = Path(__file__).resolve().parent.parent
    candidates = [
        project_root / "tests" / "unit" / "test_spec_requirement_length.py",
        pkg_root / "tests" / "unit" / "test_spec_requirement_length.py",
    ]
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def run_spec_length_gate(project_root: str | Path, *, out=None) -> int:
    """Run the post-archive spec-length gate. Returns 0 / 1 / 2 (see module doc)."""
    stream = out if out is not None else sys.stdout
    root = Path(project_root)

    def skip(reason: str) -> int:
        print(f"⚠️  spec 体量门: 跳过（{reason}）", file=stream)
        return 2

    specs_dir = root / "openspec" / "specs"
    if not specs_dir.is_dir():
        return skip("openspec/specs/ 不存在")
    if shutil.which("openspec") is None:
        return skip("openspec CLI 不可用")

    module_path = _load_frozen_module(root)
    if module_path is None:
        return skip("tests/unit/test_spec_requirement_length.py 不存在（冻结守卫不可加载）")

    spec = importlib.util.spec_from_file_location("_rddf_spec_len_guard", module_path)
    if spec is None or spec.loader is None:
        return skip(f"无法加载冻结守卫模块（{module_path}）")
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as exc:  # noqa: BLE001 - visible skip, never silent pass
        return skip(f"加载冻结守卫模块失败: {exc}")

    very_long_for = getattr(mod, "_very_long_for", None)
    frozen = getattr(mod, "FROZEN_VERY_LONG", None)
    if not callable(very_long_for) or not isinstance(frozen, dict):
        return skip("冻结守卫模块缺少 _very_long_for / FROZEN_VERY_LONG")

    try:
        current = very_long_for(specs_dir)
    except BaseException as exc:  # noqa: BLE001 - pytest.fail() raises a BaseException subclass
        if isinstance(exc, (KeyboardInterrupt, SystemExit)):
            raise
        return skip(f"openspec validate 失败或输出非 JSON: {exc}")

    new_entries: list[tuple[str, str]] = []
    for spec_id in sorted(current):
        frozen_paths = set(frozen.get(spec_id, []) or [])
        for path_label in sorted(current.get(spec_id, []) or []):
            if path_label not in frozen_paths:
                new_entries.append((spec_id, path_label))

    if not new_entries:
        return 0

    for spec_id, path_label in new_entries:
        chars = _char_count(specs_dir, spec_id, path_label)
        count_txt = f"当前 {chars} 字符" if chars is not None else "当前字符数未知"
        print(
            f"❌ spec 体量门: {spec_id} {path_label} {count_txt}（>500 阈值，very long）",
            file=stream,
        )
    print(
        "   → 归档已完成（不回滚）。请在同一提交里更新 "
        "tests/unit/test_spec_requirement_length.py::FROZEN_VERY_LONG "
        "并说明「新增的 very long 是否可接受」。",
        file=stream,
    )
    return 1


def _main(argv: list[str]) -> int:
    root = argv[1] if len(argv) > 1 else "."
    return run_spec_length_gate(root)


if __name__ == "__main__":  # pragma: no cover - CLI entry
    raise SystemExit(_main(sys.argv))
