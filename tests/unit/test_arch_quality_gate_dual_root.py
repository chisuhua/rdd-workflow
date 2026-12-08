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
