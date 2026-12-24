"""Rule layer for fix-deferral-registration-noise (AC-3..AC-9).

Covers the three implementation fixes in ``_lib/deferral_registration.py``:
  - registration forms: marker forms + real backtick slug (fake slug still reported)
  - document terminality: improvements reuse classify_improvement_status;
    .rddf/reviews/** is always historical; missing/unparseable status fails closed
  - quoted mentions (「」 / "" / `code` / term listing) are NOT deferrals
"""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from _lib.deferral_registration import (  # noqa: E402
    has_bare_phrase,
    has_registration_target,
    is_terminal_document,
    scan_project,
    scan_terminal_findings,
    scan_text,
    stale_exemptions,
)


def _project(tmp_path, files, exemptions=None):
    for rel, body in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    if exemptions is not None:
        exc = tmp_path / ".rddf" / "deferral-exemptions.txt"
        exc.parent.mkdir(parents=True, exist_ok=True)
        exc.write_text("".join(f"{e}\n" for e in exemptions), encoding="utf-8")
    return tmp_path


ACTIVE_IMP = "---\n优先级: P1\n状态: \"待审查\"\n---\n\n# x\n"


# --- AC-7: quoted mentions are not deferrals --------------------------------


def test_quoted_mentions_are_not_deferrals(tmp_path):
    body = (
        "这里的「另案」只是引用。\n"                             # 「」
        '讨论约定时写 "另案（已登记：fix-a）" 不构成欠账。\n'      # ""
        "代码形态 `另案` 也不算。\n"                             # backtick
        "措辞清单：另案 / 另立 / 另行立项。\n"                    # term listing
    )
    root = _project(tmp_path, {".rddf/improvements/fix-a.md": ACTIVE_IMP + body})
    assert scan_project(str(root)) == []


def test_bare_phrase_in_same_doc_is_still_reported(tmp_path):
    body = "这里的「另案」只是引用。\n这个缺陷裸写另案处理。\n"
    root = _project(tmp_path, {".rddf/improvements/fix-a.md": ACTIVE_IMP + body})
    findings = scan_project(str(root))
    assert len(findings) == 1
    assert findings[0].line == 8  # ACTIVE_IMP is 6 lines, then body starts at 7


def test_has_bare_phrase_distinguishes_quote_from_use():
    assert has_bare_phrase("「另案」") is False
    assert has_bare_phrase("`另案`") is False
    assert has_bare_phrase("另案处理") is True
    assert has_bare_phrase("另案 / 另立") is False  # term listing
    # a shorter phrase inside a longer one is one term, not a listing
    assert has_bare_phrase("后续另案处理") is True


def test_scan_text_signature_and_behaviour_unchanged():
    assert len(scan_text("这里另案处理。\n", "x.md")) == 1
    assert len(scan_text("这里另案处理。\n")) == 1
    assert scan_text("状态: 已推迟（2026-11-20）\n", "x.md") == []


# --- AC-3 / AC-4: registration forms + fake slug ----------------------------


def test_registration_forms_are_accepted(tmp_path):
    root = _project(tmp_path, {
        ".rddf/improvements/fix-carrier.md": ACTIVE_IMP,
        ".rddf/improvements/fix-a.md": ACTIVE_IMP
        + "A：另案（已登记：fix-b）处理。\n"
        + "B：另案（backlog：缓存层）处理。\n"
        + "C：这个缺陷已另案 `fix-carrier`。\n",
    })
    assert scan_project(str(root)) == []


def test_fake_slug_is_not_a_registration(tmp_path):
    root = _project(tmp_path, {
        ".rddf/improvements/fix-a.md": ACTIVE_IMP + "这个缺陷已另案 `not-a-real-slug`。\n",
    })
    findings = scan_project(str(root))
    assert len(findings) == 1, findings


def test_has_registration_target_without_project_root_only_accepts_markers():
    assert has_registration_target("另案（已登记：fix-b）") is True
    assert has_registration_target("另案（backlog：主题）") is True
    assert has_registration_target("已另案 `fix-b`") is False  # no root ⇒ no slug check


# --- AC-5: terminal rule ----------------------------------------------------

TERMINAL_SAMPLES = [
    "已拆分并全部交付（2026-12-01）",
    "✅ **已实施**（2026-12-18）",
    "✅ **已完成并归档**（2026-12-17 归档） · 原记录：待审查",
    "已合并到 fix-b",
    "已取代 by fix-b",
    "已拒绝（2026-12-01）",
    "已作废",
]


def test_terminal_samples_are_silent(tmp_path):
    files = {}
    for i, st in enumerate(TERMINAL_SAMPLES):
        files[f".rddf/improvements/t{i}.md"] = (
            f"---\n状态: \"{st}\"\n---\n\n裸写另案处理。\n"
        )
    root = _project(tmp_path, files)
    assert scan_project(str(root)) == []
    assert len(scan_terminal_findings(str(root))) == len(TERMINAL_SAMPLES)


def test_deferred_improvement_is_in_the_silent_set(tmp_path):
    root = _project(tmp_path, {
        ".rddf/improvements/d.md": "---\n状态: \"已推迟（2026-11-20）\"\n---\n\n裸写另案。\n",
    })
    assert is_terminal_document(".rddf/improvements/d.md", root) is True
    assert scan_project(str(root)) == []


def test_pending_and_approved_are_active(tmp_path):
    for st in ("待审查", "已批准（2026-12-24）"):
        root = _project(tmp_path, {
            ".rddf/improvements/a.md": f"---\n状态: \"{st}\"\n---\n\n裸写另案。\n",
        })
        assert scan_project(str(root)) != []
        assert scan_terminal_findings(str(root)) == []


def test_missing_or_garbage_status_fails_closed(tmp_path):
    for body in (
        "# no front matter\n\n裸写另案。\n",
        "---\n优先级: P1\n---\n\n裸写另案。\n",
        "---\n状态: 完全未知的词\n---\n\n裸写另案。\n",
    ):
        root = _project(tmp_path, {".rddf/improvements/x.md": body})
        assert scan_project(str(root)) != [], body  # conservative: reported


def test_reviews_surface_is_historical(tmp_path):
    root = _project(tmp_path, {
        ".rddf/reviews/some-review.md": "已知残留，另案。\n",
        ".rddf/improvements/fix-a.md": ACTIVE_IMP,
    })
    assert scan_project(str(root)) == []
    tf = scan_terminal_findings(str(root))
    assert [f.path for f in tf] == [".rddf/reviews/some-review.md"]


# --- AC-9: stale exemptions use the effective scan --------------------------


def test_stale_exemptions_use_the_effective_scan(tmp_path):
    root = _project(tmp_path, {
        ".rddf/improvements/term.md": "---\n状态: \"已完成并归档\"\n---\n\n裸写另案。\n",
        ".rddf/improvements/act.md": ACTIVE_IMP + "裸写另案。\n",
        ".rddf/improvements/reg.md": ACTIVE_IMP + "另案（已登记：fix-b）。\n",
    }, exemptions=[
        ".rddf/improvements/term.md",
        ".rddf/improvements/act.md",
        ".rddf/improvements/reg.md",
    ])
    stale = stale_exemptions(str(root))
    # terminal / registered ⇒ exemption no longer needed; active bare ⇒ still needed
    assert stale == [".rddf/improvements/term.md", ".rddf/improvements/reg.md"]


def test_debt_receipts_stay_active(tmp_path):
    """ADR-0014 D6: `.rddf/reviews/debt/**` is a live debt carrier, not history."""
    root = _project(tmp_path, {
        ".rddf/reviews/debt/chg.md": "这里有个裸的另案待定\n",
    })
    findings = scan_project(str(root))
    assert [f.path for f in findings] == [".rddf/reviews/debt/chg.md"]
    assert scan_terminal_findings(str(root)) == []
