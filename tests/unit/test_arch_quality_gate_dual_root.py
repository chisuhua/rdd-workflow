"""ADR-0066 Decision 1：`ArchQualityReport.verify` 必须双根。

artifact 扫描（`arch_alignment` 等）用 ``project_root``；handoff（state）从
``state_root`` 读。单根实现会二选一地坏：

- 传 artifact 根 ⇒ canonical 的 handoff 读不到（``arch_handoff_actionable`` 假红）；
- 传 state 根 ⇒ ADR 扫描落在 canonical（本树的 ghost 检不出，假绿）。

另覆盖 ``version in (1, 3)``：写者产 ``version: 3``，消费者历史上只接受 1 ⇒
每次真实 run 一条永久 warning。
"""

import json
from pathlib import Path

from _lib.arch_quality_gate import ArchQualityReport


def _make_trees(tmp_path: Path) -> tuple[Path, Path]:
    art = tmp_path / "artifact-tree"
    st = tmp_path / "state-tree"
    (art / "docs" / "adr").mkdir(parents=True)
    (art / "docs" / "architecture").mkdir(parents=True)
    (st / ".rddf" / "state").mkdir(parents=True)

    # 存在的 ADR（artifact 树）
    (art / "docs" / "adr" / "ADR-0001-present.md").write_text(
        "# ADR-0001: present\n\n> **Status**: Accepted\n", encoding="utf-8"
    )
    # roadmap 引用一个不存在的 ADR ⇒ ghost（只在这棵树里是 ghost）
    (art / "roadmap.md").write_text(
        "## Phase 1\n\n- see ADR-0002 (missing)\n", encoding="utf-8"
    )
    # handoff 落 state 树（canonical），version 3
    handoff = {
        "version": 3,
        "current_phase": "phase-1",
        "adr_count": 1,
        "completed_adr_ids": ["ADR-0001"],
        "adr_dir": "docs/adr",
        "architecture_dir": "docs/architecture",
        "roadmap_path": "roadmap.md",
        "adr_pattern": "ADR-*.md",
        "discovered": {"adr_dir": {"found": True}},
    }
    (st / ".rddf" / "state" / ".arch-handoff.json").write_text(
        json.dumps(handoff), encoding="utf-8"
    )
    return art, st


def test_verify_scans_artifact_tree_and_reads_handoff_from_state_tree(tmp_path):
    art, st = _make_trees(tmp_path)

    report = ArchQualityReport.verify(str(art), state_root=str(st))

    # artifact 扫描用 art ⇒ 本树的 ghost（ADR-0002）必须被检出
    assert report.detail["arch_alignment"]["passed"] is False
    # handoff 从 state 读 + version 3 被接受 ⇒ 不假红
    assert report.detail["arch_handoff_actionable"]["passed"] is True


def test_verify_single_root_would_miss_the_handoff(tmp_path):
    """反向对照：不传 state_root ⇒ handoff 从 artifact 树读不到（假红）。"""
    art, _st = _make_trees(tmp_path)

    report = ArchQualityReport.verify(str(art))

    assert report.detail["arch_handoff_actionable"]["passed"] is False


def test_handoff_actionable_accepts_version_1_and_3(tmp_path):
    art, st = _make_trees(tmp_path)
    hp = st / ".rddf" / "state" / ".arch-handoff.json"
    data = json.loads(hp.read_text(encoding="utf-8"))

    for version in (1, 3):
        data["version"] = version
        hp.write_text(json.dumps(data), encoding="utf-8")
        report = ArchQualityReport.verify(str(art), state_root=str(st))
        assert report.detail["arch_handoff_actionable"]["passed"] is True, version

    data["version"] = 2
    hp.write_text(json.dumps(data), encoding="utf-8")
    report = ArchQualityReport.verify(str(art), state_root=str(st))
    assert report.detail["arch_handoff_actionable"]["passed"] is False


# ── ADR-0066 Decision 3：跨树诊断（notices 通道，非 check）─────────────────


def _stamp(tmp_path_handoff, *, artifact_root=None, fingerprint=None):
    data = json.loads(tmp_path_handoff.read_text(encoding="utf-8"))
    if artifact_root is not None:
        data["artifact_root"] = artifact_root
    if fingerprint is not None:
        data["adr_fingerprint"] = fingerprint
    tmp_path_handoff.write_text(json.dumps(data), encoding="utf-8")


def test_notice_when_handoff_came_from_another_tree_same_adr_set(tmp_path):
    """同 ADR 集、不同树 ⇒ fingerprint 相同不报，但 artifact_root 必须报一条。"""
    from _lib.arch_fingerprint import adr_fingerprint

    art, st = _make_trees(tmp_path)
    hp = st / ".rddf" / "state" / ".arch-handoff.json"
    other = tmp_path / "other-tree"
    _stamp(hp, artifact_root=str(other), fingerprint=adr_fingerprint(["0001"]))

    report = ArchQualityReport.verify(str(art), state_root=str(st))

    art_notices = [n for n in report.notices if "artifact_root" in n]
    assert len(art_notices) == 1, report.notices
    assert [n for n in report.notices if "adr_fingerprint" in n] == []
    assert report.passed is True


def test_fingerprint_notice_when_adr_sets_differ_and_strict_never_upgrades(tmp_path, monkeypatch):
    art, st = _make_trees(tmp_path)
    hp = st / ".rddf" / "state" / ".arch-handoff.json"
    _stamp(hp, artifact_root=str(art), fingerprint="deadbeefdeadbeef")
    monkeypatch.setenv("STRICT_ARCH_GATE", "yes")

    report = ArchQualityReport.verify(str(art), state_root=str(st))

    assert any("adr_fingerprint" in n for n in report.notices), report.notices
    # notices 是独立通道：strict 下不升级、不进 warnings / failed_checks
    assert report.strict_mode is True
    assert report.passed is True
    assert not any("cross-tree" in w for w in report.warnings)
    assert report.failed_checks == []


def test_legacy_handoff_without_stamps_produces_no_notices(tmp_path):
    """段 A 之前的 handoff 无 artifact_root / adr_fingerprint ⇒ 不误报。"""
    art, st = _make_trees(tmp_path)
    report = ArchQualityReport.verify(str(art), state_root=str(st))
    assert report.notices == []


def test_strict_wrap_does_not_red_a_passing_handoff_check(tmp_path, monkeypatch):
    """段 A 遗留 partial（gate 层 strict 未单测）：pass 的 check 在 strict 下仍 pass。"""
    from _lib.arch_quality_gate import _check_handoff_actionable, strict_wrap

    art, st = _make_trees(tmp_path)
    monkeypatch.setenv("STRICT_ARCH_GATE", "yes")
    ctx = {"project_root": str(art), "artifact_root": str(art), "state_root": str(st)}
    assert strict_wrap(_check_handoff_actionable)(ctx) == (True, None)
