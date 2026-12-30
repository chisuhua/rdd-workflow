"""skills/guide-design/scripts/generate_full_proposal.py — D2 mapping.

Reads an improvement file (5 sections: —— 路径由调用方经 IMPROVEMENTS_PATH 传入；ADR-0065 后不再隐含「文件名 == change 名」的约定（派生 change 可指向兄弟 improvement） 架构依据 / 范围 / 关键场景 / 技术约束 / 验收标准)
plus head fields (阶段 / 分类 / 类型), emits a complete openspec proposal.md draft.

D2 mapping:
  架构依据       -> ## Why
  范围 + 关键场景 -> ## What Changes (In Scope / Out of Scope)
  技术约束       -> ## Capabilities / ## Impact
  验收标准       -> ## Acceptance (markdown checkboxes preserved)

Output is a draft only; the caller (guide-design SKILL.md D1) must show it
to the user for confirmation before any disk write.
"""
import os
import re
import sys
from pathlib import Path

# 形态判据的**单一真源**（2026-11-27）：生成器与仓库的形态守卫必须引用同一份判据，
# 否则「守卫改 A、生成器仍按 B 判」⇒ 退化形态持续流入归档期（AC10）。
# ⚠ 仓库根 = 本脚本上溯 3 层（skills/rdd-builder/scripts → 仓库根）；全局安装布局同理。
_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from _lib.delta_carrier import (  # noqa: E402
    classify_delta_field,
    describe_legal_forms,
    parse_semantic_requirements,
)
from _lib.improvement_section_contract import (  # noqa: E402
    GENERATOR_INPUT_CANDIDATES,
    generator_input_problems,
)
from _lib.issue_refs import issue_refs_fragment  # noqa: E402
from _lib.openspec_version import native_scenario_conservation_available  # noqa: E402
from _lib.spec_requirement_form import describe_degradation  # noqa: E402


class MissingGeneratorInputError(ValueError):
    """5 段生成器输入缺失或正文空白 ⇒ 拒绝生成（CLI exit 1）。"""

    def __init__(self, problems: list[str]):
        self.problems = list(problems)
        super().__init__(
            "proposal: 缺少生成器输入段 ⇒ 拒绝生成：\n"
            + "\n".join(f"  - {p}" for p in self.problems)
        )


_HEAD_RE = re.compile(r"\*\*(阶段|分类|类型)\*\*:\s*([^|\n]+)")
_SECTION_RE = re.compile(r"^## (.+)$", re.MULTILINE)
# A list item inside the 范围 section: bullet ("- x") or ordered ("1. x" / "1) x").
# The ordered form matters because the repo's improvements write In Scope that way —
# without it a numbered list parses to zero items and the caller's fallback swallows
# the whole section (Out of Scope included).
_SCOPE_ITEM_RE = re.compile(r"^(?:-\s+|\d+[.)]\s+)(.*)$")
# A scope block header, in every spelling that occurs in .rddf/improvements:
# `**In Scope**:`, `- **Out Scope**:`, `### In Scope`, `### Out of Scope`,
# `## Out Scope`. Decorations (bullet / heading marks / bold / colon) optional.
#: ⚠ **尾部注解容忍**（2026-11-27）：本仓的 improvement 写成 `**In Scope（6 项 · contract 面）**`
#: ⇒ 旧正则（尾部只允许空白/冒号）**认不出它是标题** ⇒ 其后的条目无处归属（表格范围节会解析成 0 条）。
#: 注解形态：圆括号 / 方括号 / 圆括号中文式，可含任意非换行文本；其后允许残留的 `**` 与冒号。
_SCOPE_HEADER_RE = re.compile(
    r"^[\s#*\-]*((?:out\s+of|out|in)\s+scope)"
    r"(?:[\s（(\[【][^\n]*?)?"
    r"[\s*]*[\s*:：]*$",
    re.IGNORECASE,
)

#: markdown 表格行（以 `|` 开头且以 `|` 结尾）。
_TABLE_ROW_RE = re.compile(r"^\|.*\|$")
#: markdown 表格的**对齐行**（`|---|---|` / `|:--:|---|`）—— 不是数据行。
_TABLE_ALIGN_RE = re.compile(r"^\|[\s:|-]+\|$")


def validate_improvements_head(md: str) -> dict[str, str]:
    """Extract 阶段/分类/类型 from .rddf/improvements head.

    Falls back to safe defaults when missing:
      阶段  -> default
      分类  -> general
      类型  -> feature

    Returns the dict with the three keys always present.
    """
    head: dict[str, str] = {}
    for key, val in _HEAD_RE.findall(md):
        head[key] = val.strip()
    head.setdefault("阶段", "default")
    head.setdefault("分类", "general")
    head.setdefault("类型", "feature")
    return head


def _extract_section_raw(md: str, title: str | list[str]) -> str:
    """原样取出 '## <title>' 段的正文（**不 strip**）。

    ADR-0065 AC-2 要求派生 proposal 的 `## Acceptance` 段与源 improvement
    **逐字节相同** ⇒ 提取时不能丢掉尾部的空行（`_extract_section` 会 strip）。
    """
    for t in ([title] if isinstance(title, str) else list(title)):
        pattern = re.compile(
            rf"^## {re.escape(t)}\s*$(.*?)(?=^## |\Z)",
            re.MULTILINE | re.DOTALL,
        )
        m = pattern.search(md)
        if m:
            return m.group(1)
    return ""


def _extract_section(
    md: str, title: str | list[str], *, warn_ambiguous: bool = False
) -> str:
    """Extract content under '## <title>' up to next '## '. Returns '' if missing.

    `title` may be a single string or a list of candidates. When a list is
    given, the first matching title wins (priority order). This handles
    `## 验收` vs `## 验收标准` style variants in `.rddf/improvements/*.md`.

    `warn_ambiguous=True` ⇒ 多个候选**同时命中**时写一行 stderr（点名歧义 + 取了谁）。
    ⚠ 只对**范围节**开启：`架构依据` + `Why` 的双命中是**有意的合并**（见
    `generate_full_proposal()` 的 why_head/why_legacy 合并），不是歧义。
    """
    titles = [title] if isinstance(title, str) else list(title)
    if warn_ambiguous:
        hits = [c for c in titles if re.search(rf"^## {re.escape(c)}\s*$", md, re.M)]
        if len(hits) > 1:
            print(
                f"⚠️  proposal: 范围节候选歧义（{hits}）⇒ 取候选序靠前者（{titles[0]}）",
                file=sys.stderr,
            )
    for t in titles:
        pattern = re.compile(
            rf"^## {re.escape(t)}\s*$(.*?)(?=^## |\Z)",
            re.MULTILINE | re.DOTALL,
        )
        m = pattern.search(md)
        if m:
            return m.group(1).strip()
    return ""


def _is_table_data_row(stripped: str) -> bool:
    """是否为 markdown 表格的**数据行**（排除对齐行）。"""
    if not _TABLE_ROW_RE.match(stripped):
        return False
    return not _TABLE_ALIGN_RE.match(stripped)


def _table_row_to_item(stripped: str) -> str:
    """表格数据行 → 单条 item（**去掉 `|`**，各列以 ` — ` 连接，不折行）。

    为什么不保留 `|`：条目会被再拼进 proposal 的 bullet 列表，保留 `|` 会让下游把这一行
    误读成新的表格行（并再次触发逗号/表格切分类缺陷）。为什么不丢列：逐列丢弃会丢信息
    （如「改动 | 落点」两列都需要）。
    """
    cells = [c.strip() for c in stripped.strip().strip("|").split("|")]
    return " — ".join(c for c in cells if c)


def _extract_scope_items(scope_md: str) -> tuple[list[str], list[str]]:
    """Split the 范围 section into (in_scope_items, out_scope_items).

    Recognizes every scope-header spelling found in .rddf/improvements:
    "**In Scope**:", "- **Out Scope**:", "### In Scope", "### Out of Scope".
    Items may be bullets ("- x") or ordered ("1. x" / "1) x"); items appearing
    before any header default to in-scope.

    Nesting: the indent of the first item after a header is that header's base
    level — items at that indent are siblings, deeper ones are attached to the
    item above (openSpec spec `generator-scope-extraction`
    § numbered-item-subitems-attached). Without the base level, one of the two
    shapes in this repo collapses: `- **In Scope**:` + 2-space children would
    fold every child into the header instead of emitting them as items.

    Continuation lines that belong to a bullet (markdown tables, indented
    sub-items, wrapped paragraphs) stay with that bullet instead of being
    dropped. A table under a bullet is part of the item, not a separate
    item — dropping it silently loses spec content (e.g. the field-definition
    table and the judgement table of a layout-manifest improvement).
    """
    in_items: list[str] = []
    out_items: list[str] = []
    current: str | None = None  # "in" | "out" | None
    pending: str | None = None  # bullet text, flushed when the next bullet starts
    pending_scope: str | None = None
    # Indent of the FIRST item after a header. Items at that indent are
    # siblings; deeper items attach to the item above them (openSpec spec
    # `generator-scope-extraction` § numbered-item-subitems-attached). Both
    # shapes occur in .rddf/improvements: `1. item` + `   - sub` (sub-items),
    # and `- **In Scope**:` + `  - child` (the children ARE the items).
    # Using a per-header base indent is what tells the two apart.
    base_indent: int | None = None

    def flush() -> None:
        nonlocal pending, pending_scope
        if pending is not None:
            (out_items if pending_scope == "out" else in_items).append(pending)
        pending = None
        pending_scope = None

    # 纯表格节（该节至今**没有任何** bullet/编号条目）⇒ 表格行**各自成条目**；
    # 一旦本节出现过 bullet/编号条目 ⇒ 其后的表格**归该条目**（沿既有 spec
    # `generator-scope-extraction`「bullet 下的表格归该 bullet」的语义，不改）。
    seen_item_in_section = False
    table_rows: list[str] = []  # 当前表格块缓冲（纯表格模式）

    def flush_table_block() -> None:
        """把缓冲的表格行转成条目（每行一条）。"""
        nonlocal table_rows
        for row in table_rows:
            text = _table_row_to_item(row)
            if not text:
                continue
            (out_items if current == "out" else in_items).append(text)
        table_rows = []

    for raw in scope_md.splitlines():
        stripped = raw.strip()
        if not stripped:
            continue
        header = stripped[2:].strip() if stripped.startswith("- ") else stripped
        header_match = _SCOPE_HEADER_RE.match(header)
        if header_match:
            flush()
            flush_table_block()
            # "Out Scope" (no "of") is the spelling most .rddf/improvements use;
            # only recognizing "Out of Scope" sent every out-of-scope item into
            # the in-scope block (measured: many files parsed to out=0).
            current = "out" if header_match.group(1).lower().startswith("out") else "in"
            base_indent = None
            seen_item_in_section = False
            continue
        if _is_table_data_row(stripped) and not seen_item_in_section:
            # 纯表格节 ⇒ 数据行各自成条目（表格头行紧跟的对齐行 ⇒ 头行不是数据行）
            if _TABLE_ALIGN_RE.match(stripped):
                continue
            table_rows.append(stripped)
            continue
        if _TABLE_ALIGN_RE.match(stripped) and table_rows:
            # 对齐行 ⇒ 它的上一行是**表头** ⇒ 丢弃表头（不是数据行）
            table_rows.pop(0)
            continue
        item = _SCOPE_ITEM_RE.match(stripped)
        if item:
            expanded = raw.expandtabs(4)
            indent = len(expanded) - len(expanded.lstrip(" "))
            if base_indent is None:
                base_indent = indent
            if indent <= base_indent:
                base_indent = indent  # dedent back to a shallower level: sibling
                flush()
                flush_table_block()
                pending = item.group(1).strip()
                pending_scope = current
                seen_item_in_section = True
                continue
            # deeper than the base level ⇒ sub-item, handled as a continuation
        if pending is None:
            flush_table_block()
            continue  # prose before the first bullet — not an item (unchanged)
        if stripped.startswith("|"):
            # Markdown table belonging to the current bullet. A table needs a
            # blank line before it, otherwise it is parsed as paragraph text.
            if not pending.endswith("\n\n"):
                pending = pending.rstrip("\n") + "\n\n"
            pending += raw.rstrip() + "\n"
            continue
        pending += "\n" + (raw.rstrip() if raw[:1] in (" ", "\t") else stripped)
    flush()
    flush_table_block()
    return in_items, out_items


def shape_labels(text: str) -> dict[str, int]:
    """按**行首形态**统计行数（table_row / bullet / numbered / other）。

    为什么按「行首形态」而不是按文件名：语料回归的差异必须能被**机判**归类
    （「本次修复改变了哪一类形态」），否则「差异白名单」只能靠人眼分类
    ⇒ 白名单可被同 PR 修改 ⇒ 判别力为零。

    - ``table_row``：markdown 表格数据行（排除对齐行）
    - ``bullet``：``- `` 开头的条目
    - ``numbered``：``1. `` / ``1) `` 开头的条目
    - ``other``：其余非空行
    """
    counts = {"table_row": 0, "bullet": 0, "numbered": 0, "other": 0}
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if _is_table_data_row(s):
            counts["table_row"] += 1
        elif re.match(r"^-\s+", s):
            counts["bullet"] += 1
        elif re.match(r"^\d+[.)]\s+", s):
            counts["numbered"] += 1
        else:
            counts["other"] += 1
    return counts


def _extract_bullet_items(section_md: str) -> list[str]:
    """Pull bullet or numbered list items from a section body.
    
    Supports bullets ("- "), numbered ("1. " / "1) "), and sub-items.
    """
    items: list[str] = []
    # Define list item prefixes: bullets and numbered (1-9 with dot or paren)
    prefixes = ["- "] + [f"{n}. " for n in range(1, 10)] + [f"{n}) " for n in range(1, 10)]
    current_item = None
    for line in section_md.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        # Attach indented sub-items before checking top-level prefixes.
        if current_item is not None and line.startswith("   - "):
            sub_text = line.strip()[2:]
            current_item += f"\n   - {sub_text}"
            continue
        # Check if line is a top-level list item (bullet or numbered).
        for prefix in prefixes:
            if stripped.startswith(prefix):
                if current_item is not None:
                    items.append(current_item)
                current_item = stripped[len(prefix):]
                break
    # Append final item
    if current_item is not None:
        items.append(current_item)
    return items


def _split_capabilities_impact(constraint_items: list[str]) -> tuple[list[str], list[str]]:
    """Split constraint items into Capabilities (MUST) and Impact (MUST NOT)."""
    capabilities = []
    impact = []
    for item in constraint_items:
        stripped = item.strip()
        if stripped.startswith("MUST NOT"):
            impact.append(item)
        else:
            capabilities.append(item)
    return capabilities, impact


#: 上游 openspec 的 Why 长度上限（**硬编码，无配置项**）：
#: `@fission-ai/openspec` v1.14.3 `dist/core/validation/constants.js:8`
#: ⇒ `MAX_WHY_SECTION_LENGTH = 1000`；判定点 `dist/core/schemas/change.schema.js:20`（zod `.max()`）。
#: 计数口径 = JS UTF-16 code units（见 `_js_len`）。上游升级 ⇒ 该值可能变；
#: `tests/unit/test_generate_full_proposal_why_length.py::test_upstream_constant_anchor` 会 xfail 提示。
MAX_WHY_CHARS = 1000


def _js_len(s: str) -> int:
    """JS 字符串长度（UTF-16 code units）—— 与 zod `.max(1000)` 同口径。

    Python 的 `len()` 数 code point ⇒ emoji / 增补平面会少算 2× ⇒ 不能用。
    """
    return len(s.encode("utf-16-le")) // 2


def _why_pointer(improvement_name: str) -> str:
    """指向源 improvement 的指针行（信息兜底：完整 Why 留在 improvement）。"""
    return f"> 完整 Why 见 `.rddf/improvements/{improvement_name}.md`"


def _cut_tiers(body: str, limit: int) -> list[list[int]]:
    """降级链候选切点：段落 → 行 → 句末标点；每档内按位置倒序（最靠后优先）。"""
    window = body[: limit + 1]
    para = sorted({m.start() for m in re.finditer(r"\n\n", window)}, reverse=True)
    lines = sorted({m.start() for m in re.finditer(r"\n", window)}, reverse=True)
    sent = sorted({m.end() for m in re.finditer(r"[。！？.!?](?=\s|$)", window)}, reverse=True)
    return [para, lines, sent]


#: 开围栏行：行首（可带空白）+ ≥3 个 ` 或 ~；**允许**尾随内容（语言标识等）。
#: 与上游 `@fission-ai/openspec` v1.14.3 `dist/core/parsers/code-fence.js::getFenceMarker` 同口径。
_OPEN_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
#: 闭围栏行：行首（可带空白）+ ≥3 个同字符围栏 + **只允许尾随空白**（带 info string 的行不算闭合）。
_CLOSE_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})\s*$")
#: markdown 标题行（与上游 `/^(#{1,6})\s+(.+)$/` 同口径）。
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")


def _scan_fences(lines: list[str]) -> list[bool]:
    """逐行标记「该行是否在代码围栏内」（上游 `buildCodeFenceMask` 的等价实现）。

    上游规则（v1.14.3 `code-fence.js`）：
    - 开围栏只在**无活动围栏**时识别；行首可带空白，尾随允许语言标识；
    - 活动围栏期间**不再识别新开围栏**，逐行判闭围栏：同字符类型且长度 ≥ 开围栏长度，
      且闭围栏行**只允许尾随空白**；
    - 围栏内每一行（含开/闭围栏行本身）都算围栏内；未闭合 ⇒ 直到文件末尾都在围栏内。
    """
    mask = [False] * len(lines)
    active: tuple[str, int] | None = None
    for i, line in enumerate(lines):
        if active is None:
            m = _OPEN_FENCE_RE.match(line)
            if m:
                run = m.group(1)
                active = (run[0], len(run))
                mask[i] = True
            continue
        mask[i] = True
        m = _CLOSE_FENCE_RE.match(line)
        if m:
            run = m.group(1)
            if run[0] == active[0] and len(run) >= active[1]:
                active = None
    return mask


def _upstream_visible(why: str) -> str:
    """上游看到的 `## Why` 段正文（与 openspec 的 `parseSections` 同口径）。

    上游规则（`@fission-ai/openspec` v1.14.3 `dist/core/parsers/markdown-parser.js`）：
    - 标题行 = `^(#{1,6})\\s+(.+)$`，**围栏代码块内的行不算标题**；
    - `## Why` 的正文到**下一个 level ≤ 2 的标题**为止（`###` 子节属于本段）；
    - 正文整体 trim。

    ⚠ Why 正文里若含 h1/h2，其后的内容**不计入**上游的长度校验 ⇒ 不能按整段长度收敛，
    否则会把上游根本没告警的 Why 砍掉（信息损失 + 快照大面积漂移）。
    """
    lines = why.strip().split("\n")
    inside = _scan_fences(lines)
    out: list[str] = []
    for line, fenced in zip(lines, inside):
        if not fenced:
            hm = _HEADING_RE.match(line)
            if hm and len(hm.group(1)) <= 2:
                break
        out.append(line)
    return "\n".join(out).strip()


def _open_fence(text: str) -> str | None:
    """未闭合的围栏标记（` ``` ` / `~~~`）；全部闭合 ⇒ None。

    与 `_scan_fences` 同一套判定 ⇒ 切点安全性检查与可见区计算口径一致。
    """
    active: tuple[str, int, str] | None = None
    for line in text.split("\n"):
        if active is None:
            m = _OPEN_FENCE_RE.match(line)
            if m:
                run = m.group(1)
                active = (run[0], len(run), run)
            continue
        m = _CLOSE_FENCE_RE.match(line)
        if m:
            run = m.group(1)
            if run[0] == active[0] and len(run) >= active[1]:
                active = None
    return active[2] if active else None


def _in_table_row(text: str, pos: int) -> bool:
    """切点是否落在表格行内部（表格行 = 行首 `|`）。"""
    line_start = text.rfind("\n", 0, pos) + 1
    return text[line_start:pos].lstrip().startswith("|")


def _hard_cut(body: str, limit: int) -> str:
    """按 UTF-16 边界硬截到 ≤ limit units（不劈开代理对）；尽量落在行边界。"""
    out: list[str] = []
    used = 0
    for ch in body:
        width = 2 if ord(ch) > 0xFFFF else 1
        if used + width > limit:
            break
        out.append(ch)
        used += width
    text = "".join(out).rstrip()
    nl = text.rfind("\n")
    if nl > 0:
        text = text[:nl].rstrip()
    return text


def _assemble_why(head: str) -> str:
    """拼装收敛后的 Why 正文：截断内容 + 省略号 +（必要时）闭合围栏。

    ⚠ 省略号**单独成行**：若把 `…` 追加到闭围栏行尾（"```…"），该行不再匹配上游的
    闭围栏正则 ⇒ 围栏被判为未闭合 ⇒ 其后的指针行会被上游吞进代码块。
    """
    marker = _open_fence(head)
    if marker:
        return f"{head}\n…\n{marker}"
    return f"{head}\n…"


def _converge_why(why: str, improvement_name: str | None) -> str:
    """把 Why 正文收敛到 ≤ MAX_WHY_CHARS（UTF-16 口径），超长时追加指针行。

    短 Why 原样返回（逐字不变）。无 improvement 名 ⇒ 不收敛（不静默丢信息）。
    长度只按**上游可见区**判定（Why 正文里的 h1/h2 之后的内容不计入）。
    """
    body = why.strip()
    visible = _upstream_visible(body)
    if _js_len(visible) <= MAX_WHY_CHARS:
        return body
    if not improvement_name:
        print(
            "⚠️  proposal: 未提供 improvement 名 ⇒ 跳过 Why 长度收敛",
            file=sys.stderr,
        )
        return body
    pointer = _why_pointer(improvement_name)
    budget = MAX_WHY_CHARS - _js_len(pointer) - 2  # 2 = 指针前的 "\n\n"
    limit = budget - _js_len("…") - 1  # 1 = 省略号独占一行的换行
    # 切点只在**上游可见区**内找（其后的内容不计入长度 ⇒ 截它无意义）。
    for tier in _cut_tiers(visible, limit):
        for cut in tier:
            if cut <= 0 or cut > limit:
                continue
            if _in_table_row(visible, cut):
                continue
            head = visible[:cut].rstrip()
            if _open_fence(head) is not None:
                continue
            cand = _assemble_why(head)
            if _js_len(cand) <= budget:
                return f"{cand}\n\n{pointer}"
    # 段落 / 行 / 句末都不可用 ⇒ 硬截（按 UTF-16 边界切，回退到行边界，必要时闭合围栏）
    hard = _hard_cut(visible, limit)
    cand = _assemble_why(hard)
    if _js_len(cand) > budget:  # 省略号 / 闭合围栏吃掉了预算 ⇒ 再切一次
        extra = _js_len(cand) - budget
        hard = _hard_cut(visible, max(limit - extra, 0))
        cand = _assemble_why(hard)
    return f"{cand}\n\n{pointer}"


def generate_full_proposal(
    change_name: str, improvements_md: str, improvement_name: str | None = None
) -> str:
    """Build a full proposal.md draft per D2 mapping.

    Args:
        change_name: The change name (e.g. 'move-proposal-creation-to-design').
        improvements_md: The full content of .rddf/improvements/<name>.md.

    Returns:
        Complete markdown draft. The caller is expected to ask the user to
        confirm before writing to disk.

    Section title candidates (priority order — first match wins):
      why         -> ["架构依据", "Why"] (+ "Why" merged in when both exist)
      scope       -> ["范围", "What Changes", "Scope"]
      scenarios   -> ["关键场景", "Scenarios"]
      constraints -> ["技术约束", "Capabilities", "Constraints"]
      acceptance  -> ["验收", "验收标准", "Acceptance", "Acceptance Criteria"]

    Per fix-v4-rdd-planner-scope-over-assignment (B1): v4 improvements may
    use either 中文 section names (legacy guide-design era) or English names
    (current convention). We accept both, with Chinese taking priority to
    preserve the original ADR-0025 D2 mapping contract.

    Per fix-proposal-generator-section-merge: when an improvement carries
    BOTH "## Why" (5-段 convention) and "## 架构依据" (legacy convention),
    neither is dropped — "## Why" comes first and "## 架构依据" follows as
    the supporting evidence.
    """
    validate_improvements_head(improvements_md)
    cand = GENERATOR_INPUT_CANDIDATES
    contract_problems = generator_input_problems(improvements_md)
    if contract_problems:
        raise MissingGeneratorInputError([
            (
                f"缺少生成器输入段 `{seg}`"
                if reason == "missing"
                else f"段 `{seg}` 存在但为空"
            )
            + f"（可接受来源标题：{' / '.join(cand[seg])}）"
            for seg, reason in contract_problems
        ])

    why_head = _extract_section(improvements_md, [cand["why"][0]])
    why_legacy = _extract_section(improvements_md, [cand["why"][1]])
    if why_head and why_legacy and why_head != why_legacy:
        why = f"{why_head}\n\n{why_legacy}"
    else:
        why = why_head or why_legacy
    # 上游 openspec 对 `## Why` 有 1000 字符硬上限（zod `.max()`，UTF-16 口径）⇒
    # 超长时收敛 + 追加指回 improvement 的指针行（完整论证留在 improvement）。
    why = _converge_why(why, improvement_name)

    scope = _extract_section(improvements_md, cand["scope"], warn_ambiguous=True)
    scenarios = _extract_section(improvements_md, cand["scenarios"])
    constraints = _extract_section(improvements_md, cand["constraints"])
    # ADR-0065 AC-2：派生 proposal 的 `## Acceptance` 段与源 improvement **逐字节相同**
    # （条数一致还不够 —— 尾部空行被 strip 掉就会差字节，判据无法机械比对）。
    # 模板在正文前后各补一个换行 ⇒ 这里去掉首尾各一个换行，模板负责补回。
    # 「缺失 / 空白」判据以**组装实际采用值** `_extract_section_raw(...).strip()` 为准
    # （已由上面的 contract_problems 统一判定）。
    _acceptance_raw = _extract_section_raw(improvements_md, cand["acceptance"])
    acceptance = _extract_section(improvements_md, cand["acceptance"])
    if (
        _acceptance_raw.strip()
        and _acceptance_raw.startswith("\n")
        and _acceptance_raw.endswith("\n")
    ):
        acceptance = _acceptance_raw[1:-1]

    in_scope_items, out_scope_items = _extract_scope_items(scope)
    if not in_scope_items and scope:
        # ⚠ **不再按逗号切分**（2026-11-27）：逗号兜底会把**多行文本**（含 markdown 表格）
        # 切碎 —— 实测（2026-11-26 CppTLM）：表格第 2 行的 `x.hh:43-53,56,79-89,106-113`
        # 被切成 4 个条目、**Out of Scope 整段重复两遍**。
        # ⇒ 解析不出条目时**保留原文** + 一行 stderr 诊断（不猜）。
        in_scope_items = [scope.strip()]
        print(
            "⚠️  proposal: 范围节未解析出条目 ⇒ 保留原文（不再按逗号切分）",
            file=sys.stderr,
        )
    in_scope_block = "\n".join(f"- {item}" for item in in_scope_items) if in_scope_items else "- (no items specified)"
    if scenarios:
        in_scope_block += "\n\n### 关键场景\n\n" + scenarios

    out_of_scope_block = "\n".join(f"- {item}" for item in out_scope_items) if out_scope_items else "- (no items specified)"

    constraint_items = _extract_bullet_items(constraints)
    capabilities, impact = _split_capabilities_impact(constraint_items)
    capabilities_block = "\n".join(f"- {item}" for item in capabilities) if capabilities else "- (no items specified)"

    impact_section_text = _extract_section(improvements_md, ["影响", "Impact"])
    if impact:
        impact_block = "\n".join(f"- {item}" for item in impact)
    elif impact_section_text:
        # Emit the section as-is: it is already a bullet list, so prefixing a
        # single "- " would produce "- - item" (double dash).
        impact_block = impact_section_text.strip()
    else:
        impact_block = "- (no items specified)"

    references = _extract_section(improvements_md, ["参考", "Reference", "References"])
    references_block = ""
    if references:
        references_block = f"\n## References\n\n{references}\n"

    priority_match = re.search(r"\*\*优先级\*\*\s*:\s*(P[012])", improvements_md)
    priority_line = ""
    if priority_match:
        priority_line = f"\n**优先级**: {priority_match.group(1)}\n"

    return (
        f"# {change_name}{priority_line}\n\n"
        f"## Why\n\n"
        f"{why or '(TBD — 架构依据 from .rddf/improvements 头部未提供)'}\n\n"
        f"## What Changes\n\n"
        f"**In Scope**:\n\n"
        f"{in_scope_block}\n\n"
        f"**Out of Scope**:\n\n"
        f"{out_of_scope_block}\n\n"
        f"## Capabilities\n\n"
        f"{capabilities_block}\n\n"
        f"## Impact\n\n"
        f"{impact_block}\n\n"
        f"## Acceptance\n\n"
        f"{acceptance or '- [ ] (TBD — 验收标准 from .rddf/improvements 头部未提供)'}\n"
        f"{references_block}"
    )


class DeltaNotRequested(Exception):
    """improvement **未声明** `**delta**` ⇒ **不生成 delta**（P0 跳过，不算失败）。

    为什么是「opt-in」而不是「总是生成」：旧行为（总是生成）正是退化形态的来源 ——
    没有载体时只能产出 `acceptance-N` + 恒真 WHEN。改为「声明了才生成」：
    - 不声明 ⇒ 不产出 delta（**没有产物就没有退化产物**），存量 300+ improvement 不受影响；
    - 声明了但载体缺/不足 ⇒ **拒绝生成**（exit ≠ 0，指名缺什么）。
    """


# ── 载体（design D-1：粗体头行，与 ADR-0025 D6 的「头部」一致）────────────
#: 粗体头行：`**<键>**: <值>`（与 `_HEAD_RE` 同一形态族，但键不限枚举）。
_HEAD_FIELD_ANY_RE = re.compile(
    r"^\*\*(?P<key>[^*]+)\*\*\s*[:：]\s*(?P<value>.+?)\s*$", re.MULTILINE
)
#: 多条语义要求之间的分隔符（`;;` —— 避免逗号歧义：逗号切分正是本 change 修掉的缺陷）。
_SEMANTIC_SEP = ";;"


def _project_root() -> Path:
    """项目根：优先 `PROJECT_ROOT` 环境变量（`phase0_approval.sh` 传入）⇒ 回退 cwd。"""
    env = os.environ.get("PROJECT_ROOT")
    return Path(env) if env else Path.cwd()


def _head_field(text: str, key: str) -> str | None:
    """读粗体头行（`**delta**: ...` / `**语义要求**: ...`）；找不到 ⇒ None。"""
    for m in _HEAD_FIELD_ANY_RE.finditer(text):
        if m.group("key").strip() == key:
            return m.group("value").strip()
    return None


def delta_target_capability(text: str) -> str | None:
    """`**delta**: modified <capability>` ⇒ `<capability>`；未声明 ⇒ None。

    调用方（`phase0_approval.sh`）用它决定 delta 的落点目录（`specs/<capability>/`）。
    """
    raw = _head_field(text, "delta")
    if not raw:
        return None
    m = re.match(r"^(?:modified|added)\s+(.+)$", raw.strip(), re.IGNORECASE)
    return m.group(1).strip() if m else None


def _main_spec_block(capability: str, requirement: str) -> str | None:
    """从 main spec 复制 requirement 块（**含全部既有 Scenario**）；找不到 ⇒ None。"""
    path = _project_root() / "openspec" / "specs" / capability / "spec.md"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    m = re.search(
        rf"^### Requirement: {re.escape(requirement)}\s*$(.*?)(?=^### Requirement:|^## |\Z)",
        text,
        re.MULTILINE | re.DOTALL,
    )
    return m.group(0).strip() if m else None


def _split_scenarios(block: str) -> tuple[str, list[tuple[str, str]]]:
    """requirement 头 + [(场景名, 场景块)]；场景块保留原有非空行（空行丢弃，与旧行为一致）。"""
    lines = block.split("\n")
    scen_idx = next(
        (i for i, line in enumerate(lines) if line.startswith("#### Scenario:")), len(lines)
    )
    header = "\n".join(lines[:scen_idx]).rstrip()
    groups: list[list[str]] = []
    for line in lines[scen_idx:]:
        if not line.strip():
            continue
        if line.startswith("#### Scenario:"):
            groups.append([line[len("#### Scenario:"):].strip(), line])
        elif groups:
            groups[-1][1] = groups[-1][1] + "\n" + line
    return header, [(name, body.rstrip()) for name, body in groups]


def assert_scenarios_conserved(main_block: str, out_block: str) -> None:
    """既有场景名集合 ⊆ 输出场景名集合；否则拒绝（**不依赖 openspec 版本**）。

    openspec ≥1.7.0 在归档时自带同一判据；<1.7.0 **没有** ⇒ 本函数是唯一守卫。
    允许「按场景名替代」之后，守恒不再由「逐字复制」免费得到，必须显式检查。
    """
    _, existing = _split_scenarios(main_block)
    _, produced = _split_scenarios(out_block)
    produced_names = {name for name, _ in produced}
    missing = [name for name, _ in existing if name not in produced_names]
    if missing:
        raise ValueError(
            "MODIFIED 丢掉了既有 Scenario：" + " / ".join(missing)
            + " ⇒ 拒绝生成（本地守恒守卫）"
        )


def _compose_modified(main_block: str, req: dict[str, str]) -> str:
    """MODIFIED 块 = **作者的新正文** + **按场景名**保留/替代的既有 Scenario + 新增 Scenario。

    实测（openspec 1.14.3）：守恒检查按**场景名**键控 ⇒ 作者场景名命中既有场景名时，
    用作者版本**替换**该条正文是合法替代；删掉场景名会被 abort；逐字复制 + 追加会留下
    **两条同名且 THEN 矛盾**的场景（validate 仍报 valid ⇒ 静默自相矛盾）。
    """
    header, existing = _split_scenarios(main_block)
    # ⚠ `header` = 第一个 `#### Scenario:` 之前的**全部行**（标题 + 主 spec 旧正文）。
    # 正文语义是「作者正文**替换**旧正文」⇒ 只取标题行；把 header 整段拼进去会让
    # requirement 同时断言两套语义，而 openspec validate 不报（静默矛盾）。
    title = header.splitlines()[0].rstrip()
    if not title.startswith("### Requirement:"):
        raise ValueError(f"main spec 块的首行不是 requirement 标题：{title!r}")
    author_name = req["scenario"].strip()
    author_block = (
        f"#### Scenario: {author_name}\n\n"
        f"- **WHEN** {req['when']}\n"
        f"- **THEN** {req['then']}"
    )
    out = [title, "", req["body"], ""]
    matched = False
    for name, body in existing:
        if name == author_name:
            out += [author_block, ""]
            matched = True
        else:
            out += [body, ""]
    if not matched:
        out += [author_block, ""]
    return "\n".join(out).rstrip()


def generate_spec_delta(source_md: str, sub: str) -> str:
    """生成 change-local spec delta（形态守卫 + 载体 + MODIFIED 语义）。

    载体（design D-1，**粗体头行**，与 ADR-0025 D6 的「头部」一致）::

        **delta**: modified <capability>
        **语义要求**: <requirement> | <body> | <scenario> | <WHEN> | <THEN>

    - **缺 `**语义要求**`** ⇒ 拒绝生成（指名缺什么）—— 绝不回退到 `acceptance-N` + 恒真 WHEN；
    - `**delta**: modified <cap>` ⇒ 输出 `## MODIFIED Requirements`，块内**按场景名**保留 main spec
      的既有 Scenario（同名 ⇒ 用作者版本替换正文），并追加作者的新场景；
    - 否则 ⇒ `## ADDED Requirements`；
    - 产出后过**形态守卫**（与仓库守卫同一份判据）⇒ 命中退化形态即拒绝生成。
    """
    delta_field = _head_field(source_md, "delta")
    # ADR-0065 的载体契约是「**delta** 头行的取值」，不是「头行是否存在」：
    # 显式声明「不需要 delta」必须被识别为「未请求 delta」，而不是被推进
    # 「必须给 **语义要求**」的死路（那会让作者收到指向错误病因的报错，
    # 甚至诱导他为不需要 delta 的 change 硬造一个退化 delta）。
    delta_kind = classify_delta_field(delta_field)
    if delta_kind in ("absent", "none"):
        raise DeltaNotRequested(
            "improvement 未请求 spec delta"
            + ("（显式声明不需要 delta）" if delta_kind == "none" else "")
            + " ⇒ 不生成 spec delta"
            "（如需 delta，请提供 `**delta**: added|modified <capability>` 与 `**语义要求**`）"
        )
    if delta_kind == "invalid":
        raise ValueError(
            f"**delta** 字段的取值非法：{delta_field!r}"
            f" ⇒ 合法取值：{describe_legal_forms()}"
        )

    parsed = parse_semantic_requirements(source_md)
    if parsed.header_count == 0:
        raise ValueError(
            "缺少 **语义要求** 载体"
            "（`**语义要求**: <requirement> | <body> | <scenario> | <WHEN> | <THEN>`，"
            "多条以 ;; 分隔）⇒ 无法生成非退化 delta ⇒ 拒绝生成"
            "（不会产出 acceptance-N / capability-N / 恒真 WHEN）"
        )
    if parsed.nonempty_chunk_count == 0:
        line = parsed.header_lines[0] if parsed.header_lines else 0
        raise ValueError(
            f"**语义要求** 载体为空（第 {line} 行的头行值为空或只有空条目）"
            "⇒ 无法生成非退化 delta ⇒ 拒绝生成"
        )
    if parsed.problems:
        details: list[str] = []
        for p in parsed.problems:
            if p.reason == "empty_header":
                details.append(f"第 {p.line} 行 **语义要求** 头行值为空")
            elif p.reason == "field_count":
                details.append(
                    f"第 {p.index} 条（第 {p.line} 行）实际 {p.found} 段，期望 5 段"
                )
            else:  # empty_field
                details.append(
                    f"第 {p.index} 条（第 {p.line} 行）字段 #{p.field_index} 为空（期望 5 段均非空）"
                )
        raise ValueError(
            "**语义要求** 格式错误：" + "；".join(details)
            + "。期望 5 段（requirement | body | scenario | WHEN | THEN）；"
            "`|` 是字段分隔符，字段内不得出现 `|`（当前无转义机制）⇒ 拒绝生成"
        )
    reqs = parsed.requirements

    target = delta_target_capability(source_md)
    is_modified = (delta_kind == "modified")

    lines: list[str] = []
    if is_modified:
        assert target is not None  # for type-checkers
        lines += ["## MODIFIED Requirements", ""]
        for req in reqs:
            block = _main_spec_block(target, req["requirement"])
            if block is None:
                raise ValueError(
                    f"MODIFIED 目标 requirement 不存在：{target} :: {req['requirement']}"
                    " ⇒ 拒绝生成（MODIFIED 必须保留既有场景名）"
                )
            composed = _compose_modified(block, req)
            assert_scenarios_conserved(block, composed)
            lines.append(composed)
            lines.append("")
    else:
        lines += ["## ADDED Requirements", ""]
        for req in reqs:
            lines += [
                f"### Requirement: {req['requirement']}",
                "",
                req["body"],
                "",
                f"#### Scenario: {req['scenario']}",
                "",
                f"- **WHEN** {req['when']}",
                f"- **THEN** {req['then']}",
                "",
            ]

    out = "\n".join(lines).rstrip() + "\n"

    problems = describe_degradation(out)
    if problems:
        raise ValueError("delta 形态退化 ⇒ 拒绝生成：" + "；".join(problems))

    if not native_scenario_conservation_available():
        print(
            "⚠️  delta: 本机 openspec < 1.7.0（无原生「MODIFIED 须含既有 Scenario」检查）"
            " ⇒ 本地预检是唯一守卫",
            file=sys.stderr,
        )
    return out


if __name__ == "__main__":
    import os
    import sys

    improvements_path = os.environ.get("IMPROVEMENTS_PATH", "")
    change_name = os.environ.get("CHANGE_NAME", "")
    if not improvements_path or not os.path.exists(improvements_path):
        print("ERROR: IMPROVEMENTS_PATH missing or file not found", file=sys.stderr)
        sys.exit(2)
    if not change_name:
        print("ERROR: CHANGE_NAME not set", file=sys.stderr)
        sys.exit(2)
    text = open(improvements_path, encoding="utf-8").read()
    if os.environ.get("OUTPUT_MODE") == "spec-delta":
        # D3 delta output: openspec v1.4 change-local spec delta
        # (## MODIFIED / ## ADDED Requirements + Requirement + Scenario).
        # `exit 3 + SKIP:` = **未声明 delta**（调用方据此跳过，不算失败）。
        try:
            print(generate_spec_delta(text, change_name))
        except DeltaNotRequested as exc:
            print(f"SKIP: {exc}", file=sys.stderr)
            sys.exit(3)
    elif os.environ.get("OUTPUT_MODE") == "target-capability":
        # 只打印 delta 的目标 capability（`specs/<capability>/` 的落点决策用；空 = 未声明）。
        print(delta_target_capability(text) or "")
    elif os.environ.get("OUTPUT_MODE") == "roadmap-meta":
        # 只打印 roadmap-meta.yaml 的**顶层 issue 关联键**（空 = 无 issue 关联）。
        # canonical P0 路径据此产出该文件（ADR-0027 §6.3 的写侧 —— design D-D）。
        # ⚠ 传播源 = IMPROVEMENTS_PATH（调用方按 **improvement 名**解析 ⇒ 派生名场景也正确）。
        sys.stdout.write(issue_refs_fragment(improvements_path))
    else:
        # ADR-0065 Decision 5 / ADR-0025：源 improvement 名 = `SOURCE_IMPROVEMENT` 优先，
        # 回退 improvements 文件 basename —— **在生成 proposal 之前**算好：
        # 生成器要用它产出指回 improvement 的 Why 指针（派生 change 时 change 名 ≠
        # improvement 名 ⇒ 指针不得用 change 名代替）。
        source = os.environ.get("SOURCE_IMPROVEMENT", "").strip()
        if not source:
            source = os.path.splitext(os.path.basename(improvements_path))[0]
        try:
            body = generate_full_proposal(change_name, text, improvement_name=source)
        except MissingGeneratorInputError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            sys.exit(1)
        # ADR-0065 Decision 5: 派生 change 的 AC 归属必须是**机读**字段，不能只靠散文注释
        # —— 否则 verifier 对兄弟 change 已交付的 AC 会做仪式性通过，归档记录也会把交付
        # 记到错误的 change 名下。幂等：已存在 ac_sharing 时不重复注入。
        if "**ac_sharing**:" not in body:
            siblings = []
            for item in (x.strip() for x in os.environ.get("SIBLING_CHANGES", "").split(",")):
                if not item:
                    continue
                parts = item.split(":")
                entry = {"change": parts[0]}
                if len(parts) > 1 and parts[1]:
                    entry["archived_at"] = parts[1]
                if len(parts) > 2 and parts[2]:
                    entry["commit"] = parts[2]
                siblings.append(entry)
            rendered = ", ".join(
                "{" + ", ".join(f"{k}: {v}" for k, v in s.items()) + "}" for s in siblings
            )
            header = (
                "**ac_sharing**: full\n"
                f"**source_improvement**: {source}\n"
                f"**siblings**: [{rendered}]"
            )
            lines = body.splitlines()
            if lines and lines[0].startswith("# "):
                lines = [lines[0], "", header] + lines[1:]
            else:
                lines = [header, ""] + lines
            body = "\n".join(lines)
        print(body)
