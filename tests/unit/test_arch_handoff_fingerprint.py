"""跨树 handoff 诊断的两条判据：fingerprint 写入 + stale 消费（ADR-0066 D3）。

- `adr_fingerprint` = `sha256(json({"ids": sorted(set(ids))}))[:16]`：同 ADR 集
  （任意文件顺序 / 重复 id）同值；空集稳定；集变则变。
- `planner_feedback` 的 `computed_from.adr_fingerprint` 让 stale 判定能识别
  「另一棵 ADR 集不同的树覆盖了 canonical handoff」——revision 单调递增时
  revision 比较永远判新鲜（F2）。
- 旧 handoff 无该字段 ⇒ 一律不参与比较（向后兼容）。
"""

import json
from pathlib import Path

from _lib.planner_feedback import recompute_planner_feedback
from skills.rdd_arch.scripts.write_arch_handoff import adr_fingerprint, write_arch_handoff


def _make_art(root: Path, ids: list[str]) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "docs" / "adr").mkdir(parents=True)
    for i in ids:
        (root / "docs" / "adr" / f"ADR-{i}-demo.md").write_text("# demo\n", encoding="utf-8")
    (root / "roadmap.md").write_text("## Phase 1\n", encoding="utf-8")
    return root


def _write_proposal(root: Path, name: str) -> None:
    d = root / ".rddf" / "improvements"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.md").write_text(
        "---\n优先级: P2\n主题: \n---\n\n# " + name + "\n", encoding="utf-8"
    )


def test_fingerprint_is_deterministic_and_order_insensitive(tmp_path):
    a = _make_art(tmp_path / "a", ["0001", "0002"])
    b = _make_art(tmp_path / "b", ["0002", "0001"])
    fa = write_arch_handoff(str(a))["adr_fingerprint"]
    fb = write_arch_handoff(str(b))["adr_fingerprint"]
    assert fa == fb


def test_fingerprint_dedups_and_is_stable_for_empty_set(tmp_path):
    assert adr_fingerprint(["0001", "0001", "0002"]) == adr_fingerprint(["0002", "0001"])
    assert adr_fingerprint([]) == adr_fingerprint([])
    assert adr_fingerprint([]) != adr_fingerprint(["0001"])


def test_fingerprint_changes_with_the_adr_set(tmp_path):
    a = _make_art(tmp_path / "a", ["0001"])
    fb_before = write_arch_handoff(str(a))["adr_fingerprint"]
    (a / "docs" / "adr" / "ADR-0002-new.md").write_text("# new\n", encoding="utf-8")
    fb_after = write_arch_handoff(str(a))["adr_fingerprint"]
    assert fb_before != fb_after


def _handoff_path(st: Path) -> Path:
    return st / ".rddf" / "state" / ".arch-handoff.json"


def _seed_handoff(st: Path, fingerprint: str, revision: int = 1) -> None:
    p = _handoff_path(st)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps(
            {
                "version": 3,
                "current_phase": "phase-1",
                "discovered": {"adr_dir": {"found": True}},
                "arch_complete_revision": revision,
                "adr_fingerprint": fingerprint,
            }
        ),
        encoding="utf-8",
    )


def test_stale_when_only_fingerprint_changes(tmp_path):
    art = _make_art(tmp_path / "art", ["0001"])
    _write_proposal(art, "p1")
    st = tmp_path / "state"
    _seed_handoff(st, "aaaaaaaaaaaaaaaa", revision=1)

    first = recompute_planner_feedback(str(art), state_root=str(st))
    assert any(f["computed_from"].get("adr_fingerprint") == "aaaaaaaaaaaaaaaa" for f in first["feedbacks"])

    # 只有 fingerprint 变，revision 不变（模拟另一棵树同 revision 覆盖）
    _seed_handoff(st, "bbbbbbbbbbbbbbbb", revision=1)
    second = recompute_planner_feedback(str(art), state_root=str(st))
    assert any(f["stale"] for f in second["feedbacks"])


def test_missing_fingerprint_falls_back_to_revision(tmp_path):
    art = _make_art(tmp_path / "art", ["0001"])
    _write_proposal(art, "p1")
    st = tmp_path / "state"
    _seed_handoff(st, "aaaaaaaaaaaaaaaa", revision=1)

    recompute_planner_feedback(str(art), state_root=str(st))
    # 旧格式 handoff：删掉 fingerprint，revision 不变
    h = json.loads(_handoff_path(st).read_text(encoding="utf-8"))
    h.pop("adr_fingerprint", None)
    _handoff_path(st).write_text(json.dumps(h), encoding="utf-8")

    second = recompute_planner_feedback(str(art), state_root=str(st))
    assert all(not f["stale"] for f in second["feedbacks"])
