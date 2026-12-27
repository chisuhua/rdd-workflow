"""proposal `## Why` 长度收敛守卫（AC-1 / AC-2 / AC-3 / AC-5）。

为什么用 JS UTF-16 口径：上游 openspec 的 `MAX_WHY_SECTION_LENGTH = 1000` 是 zod `.max()`，
数的是 JS 字符串长度（UTF-16 code units）；Python `len()` 数 code point ⇒ emoji 会少算。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "skills" / "rdd-builder" / "scripts"))

_SCRIPT = _ROOT / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"
_spec = importlib.util.spec_from_file_location("gen_fp_why_len", _SCRIPT)
gen_fp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen_fp)

_js_len = gen_fp._js_len
MAX_WHY_CHARS = gen_fp.MAX_WHY_CHARS

# 契约 B：除 Why / 范围 外的生成器输入段（本文件聚焦 Why 长度收敛，其余段只需存在且非空）
_OTHER_SECTIONS = (
    "\n## 关键场景\n\n- GIVEN x WHEN y THEN z\n\n"
    "## Capabilities\n\n- MUST: x\n\n"
    "## Acceptance\n\n- [ ] AC-1\n"
)


def _why_of(proposal: str) -> str:
    """取 proposal 的 `## Why` 正文（上游可见区）—— 与 openspec 的计数口径同源。

    上游：section content 到**下一个 level ≤ 2 的标题**为止（围栏内的 `#` 不算标题），
    整体 trim ⇒ 用生成器自己的 `_upstream_visible` 判定，避免两套口径漂移。
    """
    rest = proposal.split("## Why", 1)[1]
    return gen_fp._upstream_visible(rest)


def test_js_len_counts_utf16_code_units() -> None:
    """ASCII 1 unit；BMP 中文 1 unit；emoji（代理对）2 units。"""
    assert _js_len("abc") == 3
    assert _js_len("中文") == 2
    assert _js_len("♻️") == 2  # U+267B + U+FE0F，均在 BMP ⇒ 2 units
    assert _js_len("😀") == 2  # 增补平面 ⇒ 代理对 2 units


def test_short_why_is_byte_identical() -> None:
    """短 Why ⇒ 输出逐字不变（不追加指针行、不加省略号）。"""
    md = "# fix-short\n\n## Why\n\nThe user wants a short reason.\n\n## 范围\n\n- A\n" + _OTHER_SECTIONS
    out = gen_fp.generate_full_proposal("fix-short", md)
    assert "The user wants a short reason." in out
    assert "完整 Why 见" not in out
    assert "…" not in out


def test_why_exactly_at_limit_is_not_truncated() -> None:
    """=1000 边界（UTF-16 口径）⇒ 不收敛（AC-2）。"""
    body = "A" * MAX_WHY_CHARS
    md = f"# fix-edge\n\n## Why\n\n{body}\n\n## 范围\n\n- A\n" + _OTHER_SECTIONS
    out = gen_fp.generate_full_proposal("fix-edge", md, improvement_name="fix-edge")
    assert _js_len(_why_of(out)) == MAX_WHY_CHARS
    assert "完整 Why 见" not in out


def test_heading_inside_why_does_not_trigger_convergence() -> None:
    """Why 正文里的 h1/h2 终止上游的 Why 段 ⇒ 上游只数前半段 ⇒ 不收敛。

    这是「按整段长度收敛」会踩的坑：上游根本没告警，却被砍掉内容（信息损失）。
    """
    md = (
        "# fix-h1\n\n## Why\n\n"
        "短。\n\n# 后续章节（不计入上游 Why 长度）\n\n"
        + "长。" * 800
        + "\n\n## 范围\n\n- A\n" + _OTHER_SECTIONS
    )
    out = gen_fp.generate_full_proposal("fix-h1", md, improvement_name="fix-h1")
    assert "完整 Why 见" not in out
    assert "长。" * 800 in out


def test_fenced_heading_does_not_terminate_why_section() -> None:
    """围栏代码块内的 `#` 行不是标题 ⇒ 不终止上游的 Why 段 ⇒ 仍计入长度。"""
    body = "```\n# 不是标题\n```\n" + "字" * 1200
    md = f"# fix-fence-h\n\n## Why\n\n{body}\n\n## 范围\n\n- A\n" + _OTHER_SECTIONS
    out = gen_fp.generate_full_proposal("fix-fence-h", md, improvement_name="fix-fence-h")
    why = _why_of(out)
    assert _js_len(why) <= MAX_WHY_CHARS
    assert ".rddf/improvements/fix-fence-h.md" in why


LONG_PARAGRAPH = "超长理由。" * 300  # 1500 chars ⇒ 必然超限


def test_overlong_why_is_converged_with_pointer() -> None:
    """超长 Why ⇒ 收敛到 ≤1000（UTF-16）+ 指针行 + 省略号（AC-1）。"""
    md = f"# fix-long\n\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n" + _OTHER_SECTIONS
    out = gen_fp.generate_full_proposal("fix-long", md, improvement_name="fix-long")
    why = _why_of(out)
    assert _js_len(why) <= MAX_WHY_CHARS
    assert "完整 Why 见 `.rddf/improvements/fix-long.md`" in why
    assert "…" in why


def test_overlong_why_sensitivity_is_explicit() -> None:
    """守卫敏感度（AC-5）：原始合并 Why > 1000 且结果 ≤ 1000 且含指针。"""
    md = f"# fix-long\n\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n" + _OTHER_SECTIONS
    raw = LONG_PARAGRAPH
    assert _js_len(raw) > MAX_WHY_CHARS
    out = gen_fp.generate_full_proposal("fix-long", md, improvement_name="fix-long")
    why = _why_of(out)
    assert _js_len(why) <= MAX_WHY_CHARS
    assert ".rddf/improvements/fix-long.md" in why


def test_pointer_uses_improvement_name_not_change_name() -> None:
    """派生 change（change 名 ≠ improvement 名）⇒ 指针仍指 improvement（AC-1）。"""
    md = f"# fix-derived\n\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n" + _OTHER_SECTIONS
    out = gen_fp.generate_full_proposal("fix-derived", md, improvement_name="src-improvement")
    why = _why_of(out)
    assert ".rddf/improvements/src-improvement.md" in why
    assert ".rddf/improvements/fix-derived.md" not in why


def test_no_improvement_name_keeps_original_text() -> None:
    """无 improvement 名 ⇒ 不截断（不静默丢信息）+ stderr 诊断。"""
    md = f"# fix-noname\n\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n" + _OTHER_SECTIONS
    out = gen_fp.generate_full_proposal("fix-noname", md)
    assert LONG_PARAGRAPH.strip() in _why_of(out)


FENCE_BODY = (
    "第一段说明。\n\n"
    "```python\n"
    "print('很长的一行代码 " + "x" * 900 + "')\n"
    "```\n\n"
    "收尾说明。"
)


def test_cut_never_leaves_unclosed_fence() -> None:
    """切点落在围栏内 ⇒ 回退到安全边界；产出不得有未闭合 fence（AC-1）。"""
    md = f"# fix-fence\n\n## Why\n\n{FENCE_BODY}\n\n## 范围\n\n- A\n" + _OTHER_SECTIONS
    out = gen_fp.generate_full_proposal("fix-fence", md, improvement_name="fix-fence")
    why = _why_of(out)
    assert _js_len(why) <= MAX_WHY_CHARS
    assert gen_fp._open_fence(why) is None


def test_cut_never_splits_a_table_row() -> None:
    """表格行不得被切开（切点必须落在行边界）。"""
    table = "| 列 A | 列 B |\n| --- | --- |\n" + "".join(
        f"| 行 {i} | {'值' * 60} |\n" for i in range(12)
    )
    md = f"# fix-table\n\n## Why\n\n{table}\n\n## 范围\n\n- A\n" + _OTHER_SECTIONS
    out = gen_fp.generate_full_proposal("fix-table", md, improvement_name="fix-table")
    why = _why_of(out)
    assert _js_len(why) <= MAX_WHY_CHARS
    for line in why.split("\n"):
        if line.lstrip().startswith("|"):
            assert line.rstrip().endswith("|"), f"表格行被切开：{line!r}"


def test_single_huge_paragraph_is_hard_cut() -> None:
    """首段 >1000（段落/行/句末都不可用）⇒ 硬截且仍 ≤1000 + 指针。"""
    huge = "字" * 3000
    md = f"# fix-huge\n\n## Why\n\n{huge}\n\n## 范围\n\n- A\n" + _OTHER_SECTIONS
    out = gen_fp.generate_full_proposal("fix-huge", md, improvement_name="fix-huge")
    why = _why_of(out)
    assert _js_len(why) <= MAX_WHY_CHARS
    assert ".rddf/improvements/fix-huge.md" in why


def test_cli_passes_source_improvement_to_pointer(tmp_path) -> None:
    """CLI：SOURCE_IMPROVEMENT 优先于文件名 basename（派生 change 场景）。"""
    import os
    import subprocess

    script = _ROOT / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"
    imp = tmp_path / "other-name.md"
    imp.write_text(
        f"# fix-x\n\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n" + _OTHER_SECTIONS, encoding="utf-8"
    )
    env = dict(os.environ)
    env.update(
        {
            "IMPROVEMENTS_PATH": str(imp),
            "CHANGE_NAME": "fix-x",
            "SOURCE_IMPROVEMENT": "src-improvement",
        }
    )
    res = subprocess.run(
        ["python3", str(script)], capture_output=True, text=True, env=env, timeout=60
    )
    assert res.returncode == 0, res.stderr
    assert ".rddf/improvements/src-improvement.md" in res.stdout


def test_cli_falls_back_to_improvement_basename(tmp_path) -> None:
    """CLI：未给 SOURCE_IMPROVEMENT ⇒ 回退 improvements 文件 basename。"""
    import os
    import subprocess

    script = _ROOT / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"
    imp = tmp_path / "my-improvement.md"
    imp.write_text(
        f"# fix-y\n\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n" + _OTHER_SECTIONS, encoding="utf-8"
    )
    env = dict(os.environ)
    env.update({"IMPROVEMENTS_PATH": str(imp), "CHANGE_NAME": "fix-y"})
    env.pop("SOURCE_IMPROVEMENT", None)
    res = subprocess.run(
        ["python3", str(script)], capture_output=True, text=True, env=env, timeout=60
    )
    assert res.returncode == 0, res.stderr
    assert ".rddf/improvements/my-improvement.md" in res.stdout


def test_other_sections_are_byte_identical() -> None:
    """超长收敛不得改动 `## Why` 之外的任何段（AC-3）。"""
    base = (
        "# fix-sec\n\n## Why\n\n{LONG}\n\n## 范围\n\n"
        "**In Scope**:\n\n- 改 A\n\n**Out of Scope**:\n\n- 不做 B\n\n"
        "## 关键场景\n\n- GIVEN x WHEN y THEN z\n\n"
        "## Capabilities\n\n- MUST：X\n\n## Impact\n\n- 影响 Y\n\n"
        "## Acceptance\n\n- [ ] AC-1：foo\n- [ ] AC-2：bar\n"
    ).format(LONG=LONG_PARAGRAPH)
    out = gen_fp.generate_full_proposal("fix-sec", base, improvement_name="fix-sec")
    assert "**In Scope**:\n\n- 改 A" in out
    assert "**Out of Scope**:\n\n- 不做 B" in out
    assert "## Capabilities\n\n- MUST：X" in out
    assert "## Impact\n\n- 影响 Y" in out
    assert "## Acceptance\n\n- [ ] AC-1：foo\n- [ ] AC-2：bar" in out


def test_acceptance_is_byte_identical_to_source() -> None:
    """`## Acceptance` 与源 improvement 逐字节一致（ADR-0065 AC-2）。"""
    md = (
        f"# fix-acc\n\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n\n"
        "## 关键场景\n\n- GIVEN x WHEN y THEN z\n\n"
        "## Capabilities\n\n- MUST: x\n\n"
        "## Acceptance\n\n- [ ] AC-1：foo\n- [ ] AC-2：bar\n"
    )
    out = gen_fp.generate_full_proposal("fix-acc", md, improvement_name="fix-acc")
    assert "## Acceptance\n\n- [ ] AC-1：foo\n- [ ] AC-2：bar" in out


DELTA_CARRIER = (
    "**delta**: added why-length-guard\n"
    "**语义要求**: proposal-why-length-is-bounded"
    " | 生成的 proposal 的 `## Why` 长度不超过上游阈值"
    " | Why 超长 | 维护者提交超长 Why | 生成结果被收敛且带指针\n\n"
)


def test_generate_spec_delta_does_not_read_why() -> None:
    """`generate_spec_delta` 不读 Why 正文（AC-6 的下游确认证据）。

    同一 carrier 下只改 `## Why` 的长度 ⇒ delta 输出必须逐字节一致。
    """
    short = f"# fix-d\n\n{DELTA_CARRIER}## Why\n\n短。\n\n## 范围\n\n- A\n"
    long = f"# fix-d\n\n{DELTA_CARRIER}## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n"
    assert gen_fp.generate_spec_delta(short, "why-length-guard") == (
        gen_fp.generate_spec_delta(long, "why-length-guard")
    )


def test_every_tracked_improvement_why_is_within_limit() -> None:
    """全语料不变量（AC-4）：每份 tracked improvement 生成的 Why ≤ 1000。

    **不依赖快照** ⇒ 即使有人「刷新快照把 bug 烘进去」，本用例仍然红。
    """
    import importlib.util as _ilu

    refresh = _ROOT / "tests" / "fixtures" / "refresh_proposals_corpus_snapshot.py"
    rspec = _ilu.spec_from_file_location("corpus_refresh_why", refresh)
    corpus = _ilu.module_from_spec(rspec)
    rspec.loader.exec_module(corpus)

    offenders = []
    for path in corpus.tracked_improvements():
        md = path.read_text(encoding="utf-8")
        try:
            out = gen_fp.generate_full_proposal(path.stem, md, improvement_name=path.stem)
        except gen_fp.MissingGeneratorInputError:
            continue  # 缺生成器输入段 ⇒ 生成器拒绝（契约 B），不参与 Why 长度不变量
        length = _js_len(_why_of(out))
        if length > MAX_WHY_CHARS:
            offenders.append((path.stem, length))
    assert not offenders, f"以下 improvement 的 Why 仍超限：{offenders}"


def test_upstream_constant_anchor() -> None:
    """上游常量锚定：openspec ≠ 1.14.3 时 xfail 提示复核（AC-6 的漂移可见性）。"""
    import pytest

    sys.path.insert(0, str(_ROOT))
    from _lib.openspec_version import current_version

    version = current_version()
    if version is None or version != (1, 14, 3):
        pytest.xfail(
            "openspec 版本不是 1.14.3 ⇒ 复核上游 MAX_WHY_SECTION_LENGTH "
            "(dist/core/validation/constants.js:8) 是否仍为 1000"
        )
    assert gen_fp.MAX_WHY_CHARS == 1000
