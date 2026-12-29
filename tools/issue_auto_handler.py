#!/usr/bin/env python3
"""Auto-handle auto-reported rdd-workflow issues (L2 triage + proposal).

Discovers ``auto-reported`` open issues on a GitHub repo, applies a 3-gate
filter (label allowlist / repo allowlist / daily cap), then for each new
issue:

  1. Scaffolds a proposal via ``from_issue.write_scaffold``
     (``.rddf/improvements/<slug>-i<N>.md``)
  2. Registers a row in ``improvement-suggestions.md``
  3. Comments back on the issue with the proposal path + next steps
  4. Adds the ``triage-in-progress`` label

Designed to be run standalone (cron/CI) or from the GitHub Action
``.github/workflows/issue-auto-handler.yml``.

Oracle C1 safe: all subprocess arguments are static strings; issue
title/body travel through Python function args, never shell interpolation.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

_REPO_ROOT = Path(__file__).resolve().parent.parent
_SCRIPTS_DIR = _REPO_ROOT / "skills" / "add-improve" / "scripts"
for _p in (str(_REPO_ROOT), str(_SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from from_issue import check_dedup, write_scaffold  # noqa: E402  (sys.path must be set first)
from _lib.core import rddf_paths  # noqa: E402

_STATE_SUBPATH = Path(".rddf") / "state" / ".issue-auto-handler.json"

# 入队标签集合 = **代码侧单一真源**（AC-1：测试从本常量取值做断言，不硬编码字面量）。
# - `needs-proposal` = 唯一对外入队票据（人工 / agent 接入）
# - `auto-reported`  = 来源 / 历史标签 + legacy 兼容入队分支（ADR-0070 D1，永不移除）
# - `triage-in-progress` 是**排除项**（D1：不得用作过滤排除条件）⇒ 刻意不在本集合内。
_ENQUEUE_LABELS: tuple[str, ...] = ("needs-proposal", "auto-reported")

# 取全上限（AC-2）：截断必须发生在 check_dedup **之后**才安全 ⇒ 取全在去重之前完成。
# 取 1000 = GitHub REST 单页上限；当前 issue 量级 17（实测 2026-12-29）⇒ 约 58× 余量。
_ENQUEUE_FETCH_LIMIT = 1000

# 本轮可读诊断（AC-8：label 不存在 / gh 失败 ⇒ 空集 + 诊断，**不**炸整轮）。
_DIAGNOSTICS: List[str] = []

_DEFAULT_DAILY_MAX = 10
_LABEL_TRIAGED = "triage-in-progress"
_GH_TIMEOUT = 60


@dataclass
class GateResult:
    passed: bool
    reason: str = ""


@dataclass
class RunResult:
    processed: List[int] = field(default_factory=list)
    skipped: List[Dict[str, Any]] = field(default_factory=list)
    failed: List[Dict[str, Any]] = field(default_factory=list)
    daily_remaining: int = 0


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _run_gh(args: List[str]) -> str:
    """Run a gh subcommand, returning stdout. Raises on non-zero exit."""
    result = subprocess.run(
        ["gh"] + args,
        capture_output=True,
        text=True,
        timeout=_GH_TIMEOUT,
        check=False,
    )
    if result.returncode != 0:
        err = result.stderr.strip() or f"gh {args[0]} failed (rc={result.returncode})"
        raise RuntimeError(err)
    return result.stdout


def _load_state(project_root: Path) -> Dict[str, Any]:
    """Load run-state; resets daily counters when the date rolls over."""
    state_file = project_root / _STATE_SUBPATH
    if not state_file.is_file():
        return {"date": _today(), "processed": [], "skipped": []}
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        data = {}
    if data.get("date") != _today():
        data = {"date": _today(), "processed": [], "skipped": []}
    data.setdefault("processed", [])
    data.setdefault("skipped", [])
    return data


def _save_state(project_root: Path, data: Dict[str, Any]) -> None:
    state_file = project_root / _STATE_SUBPATH
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _is_issue_already_handled(issue_num: int, project_root: Path) -> bool:
    """Dedup against existing proposal files / roadmap-meta refs."""
    return bool(check_dedup(issue_num, project_root))


def _register_suggestion(project_root: Path, proposal_name: str, issue_num: int, gh_repo: str) -> None:
    """Append a row to improvement-suggestions.md if not already present."""
    suggestions_file = Path(rddf_paths.suggestions_file(str(project_root)))
    if not suggestions_file.is_file():
        return
    link = f"[{proposal_name}]({rddf_paths.link_prefix(str(suggestions_file))}{proposal_name}.md)"
    if link in suggestions_file.read_text(encoding="utf-8"):
        return
    row = (
        f"| {link} | P1 | auto-handler from-issue ({gh_repo}#{issue_num}) "
        f"| {_today()} | proposed (auto-handler) |\n"
    )
    with suggestions_file.open("a", encoding="utf-8") as fh:
        fh.write(row)


def _post_comment(
    issue_num: int,
    gh_repo: str,
    proposal_name: str,
    labels: Optional[List[Dict[str, Any]]] = None,
) -> None:
    """来源注记**中性**：不硬编码 `(auto-reported)`（AC-5 / ADR-0070 D6）。

    实有 `auto-reported` 标签时额外注明来源标签（取自 `issue["labels"]`，非硬编码）
    ⇒ 纯 `needs-proposal` 入队的人工 issue 不会在公开评论里被声明为「自动产生」。
    """
    source_labels = [
        str(lbl.get("name", "")) for lbl in (labels or []) if lbl.get("name")
    ]
    provenance = f"_Source issue: {gh_repo}#{issue_num}"
    if source_labels:
        provenance += f" (source labels: {', '.join(source_labels)})"
    body = (
        "🤖 **Auto-handled by rdd-workflow issue-auto-handler**\n\n"
        f"- Proposal scaffold: `.rddf/improvements/{proposal_name}.md`\n"
        "- Status: `proposed` — requires human review before implementation\n"
        "- Next: run `rdd-planner` to review + approve, then `rdd-builder` to execute\n\n"
        f"{provenance}"
    )
    _run_gh(["issue", "comment", str(issue_num), "--repo", gh_repo, "--body", body])


def _add_triage_label(issue_num: int, gh_repo: str) -> None:
    _run_gh(["issue", "edit", str(issue_num), "--repo", gh_repo, "--add-label", _LABEL_TRIAGED])


def _fetch_branch(repo: str, label: str) -> List[Dict[str, Any]]:
    """查询单个入队标签分支；失败 ⇒ 空集 + 诊断（**不**炸整轮，AC-8）。

    label 不存在（M-0 未做）或 gh 失败时，该分支降级为空集并记一条可读诊断，
    **另一分支照常处理**（AC-8 ① / ②）。
    """
    try:
        raw = _run_gh(
            [
                "issue",
                "list",
                "--repo",
                repo,
                "--label",
                label,
                "--state",
                "open",
                "--json",
                "number,title,body,labels,url,createdAt",
                "--limit",
                str(_ENQUEUE_FETCH_LIMIT),
            ]
        )
    except (RuntimeError, OSError, ValueError) as exc:
        _DIAGNOSTICS.append(f"branch {label!r} unavailable: {exc}")
        return []
    try:
        issues = json.loads(raw)
    except json.JSONDecodeError as exc:
        _DIAGNOSTICS.append(f"branch {label!r} returned invalid JSON: {exc}")
        return []
    return list(issues)


def _fetch_candidates(repo: str, labels: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """候选集 = 各入队标签分支的**并集**，按 number 全局升序（AC-1 / AC-9）。

    ⚠ 禁止把多标签用逗号串传给单个 `--label`（gh 的 --label 是 AND 语义 ⇒
    会让存量与新 issue 全都不建稿且退出码 0）⇒ 必须两次独立查询后去重。

    `labels` 缺省 = `_ENQUEUE_LABELS` 全集 ⇒ 本地手工跑与 CI 过滤集恒等（AC-9）。
    """
    use = list(labels) if labels else list(_ENQUEUE_LABELS)
    merged: Dict[int, Dict[str, Any]] = {}
    for label in use:
        for issue in _fetch_branch(repo, label):
            merged[int(issue["number"])] = issue
    return [merged[n] for n in sorted(merged)]


def handler_diagnostics() -> List[str]:
    """本轮可读诊断（AC-8：label 不存在 ⇒ 空集 + 诊断，不炸整轮）。"""
    return list(_DIAGNOSTICS)


def _gate_allowlist(repo: str, allowlist: str) -> GateResult:
    """G2: repo allowlist — only process explicitly-listed repos."""
    if not allowlist:
        return GateResult(False, "allowlist empty")
    allowed = {item.strip() for item in allowlist.split(",") if item.strip()}
    if repo in allowed:
        return GateResult(True)
    return GateResult(False, f"repo {repo} not in allowlist")


def _gate_daily_cap(processed_today: int, daily_max: int) -> GateResult:
    """G3: daily cap — stop processing once the cap is hit."""
    if processed_today < daily_max:
        return GateResult(True)
    return GateResult(False, f"daily cap {daily_max} reached")


def _handle_issue(issue: Dict[str, Any], gh_repo: str, project_root: Path) -> Path:
    """Create proposal + register + comment + label. Returns proposal file."""
    issue_num = int(issue["number"])
    title = issue.get("title", f"issue-{issue_num}")
    body = issue.get("body") or ""

    proposal_file = write_scaffold(
        project_root=project_root,
        issue_num=issue_num,
        gh_repo=gh_repo,
        title=title,
        body=body,
    )
    proposal_name = proposal_file.stem
    _register_suggestion(project_root, proposal_name, issue_num, gh_repo)
    _post_comment(issue_num, gh_repo, proposal_name, issue.get("labels") or [])
    _add_triage_label(issue_num, gh_repo)
    return proposal_file


def run(
    *,
    repo: str,
    project_root: Path,
    labels: Optional[List[str]] = None,
    allowlist: str = "",
    daily_max: int = _DEFAULT_DAILY_MAX,
    dry_run: bool = False,
) -> RunResult:
    """Execute the auto-handler pipeline, returning results."""
    result = RunResult()
    state = _load_state(project_root)

    gate2 = _gate_allowlist(repo, allowlist)
    if not gate2.passed:
        result.failed.append({"issue": "*", "reason": f"G2-repo-allowlist: {gate2.reason}"})
        return result

    _DIAGNOSTICS.clear()
    issues = _fetch_candidates(repo, labels)
    for issue in issues:
        num = int(issue["number"])

        gate3 = _gate_daily_cap(len(state["processed"]), daily_max)
        if not gate3.passed:
            result.skipped.append({"issue": num, "reason": gate3.reason})
            continue

        if num in state["processed"]:
            result.skipped.append({"issue": num, "reason": "already processed today"})
            continue

        if _is_issue_already_handled(num, project_root):
            result.skipped.append({"issue": num, "reason": "proposal already exists"})
            state["skipped"].append(num)
            continue

        if dry_run:
            result.processed.append(num)
            state["processed"].append(num)
            continue

        try:
            proposal_file = _handle_issue(issue, repo, project_root)
            result.processed.append(num)
            state["processed"].append(num)
            print(f"✅ #{num} → {proposal_file.relative_to(project_root)}")
        except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
            # ⚠ `subprocess.TimeoutExpired` 继承 `SubprocessError`（**不是** `OSError`）
            # ⇒ 必须显式列入，否则单点失败会炸穿整批（ADR-0070 D4 / AC-4 ③）。
            result.failed.append({"issue": num, "reason": str(exc)})
            print(f"❌ #{num} failed: {exc}", file=sys.stderr)
            continue

    result.daily_remaining = max(0, daily_max - len(state["processed"]))
    if not dry_run:
        _save_state(project_root, state)
    return result


@dataclass
class ConsumeResult:
    removed: List[int] = field(default_factory=list)
    skipped: List[Dict[str, Any]] = field(default_factory=list)
    failed: List[Dict[str, Any]] = field(default_factory=list)


def _landed_issue_refs(project_root: Path) -> set[int]:
    """仓库中**已落地**的 issue 号集合（按 frontmatter `issue_ref` 反查）。

    这是消费步骤的**输入面**（AC-3 ④）：不依赖内存 / `.rddf/state/`（CI 跨 run 无状态）
    ⇒ 摘票失败后下一轮仍能补摘（幂等自愈），且覆盖被 `check_dedup` 跳过的 issue。
    """
    refs: set[int] = set()
    improvements_dir = project_root / ".rddf" / "improvements"
    if not improvements_dir.is_dir():
        return refs
    for path in improvements_dir.glob("*.md"):
        try:
            for line in path.read_text(encoding="utf-8", errors="ignore").splitlines()[:12]:
                m = re.match(r"^issue_ref:\s*(\d+)\s*$", line)
                if m:
                    refs.add(int(m.group(1)))
                    break
        except OSError:
            continue
    return refs


def consume_tickets(*, repo: str, project_root: Path) -> ConsumeResult:
    """消费入队票据（摘 `needs-proposal`）—— **仅**在 push 成功后由 workflow 调用。

    - 摘票对象 = 「仍带 needs-proposal 的 open issue」∩「仓库中已有 issue_ref 稿」
      （覆盖上轮摘票失败 / dedup 跳过的 issue ⇒ 不挂队列反复被扫）；
    - **永不**移除 `auto-reported`（来源标签，ADR-0070 D1）；
    - 自身失败（`gh issue edit` 非 0）⇒ 记失败、**不崩 job**、不写 state["processed"]。
    """
    result = ConsumeResult()
    landed = _landed_issue_refs(project_root)
    issues = _fetch_candidates(repo, ["needs-proposal"])
    for issue in issues:
        num = int(issue["number"])
        if num not in landed:
            result.skipped.append({"issue": num, "reason": "no landed scaffold"})
            continue
        try:
            _run_gh([
                "issue", "edit", str(num),
                "--repo", repo,
                "--remove-label", "needs-proposal",
            ])
            result.removed.append(num)
        except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
            result.failed.append({"issue": num, "reason": str(exc)})
    return result


def _emit_json(result: RunResult) -> None:
    print(json.dumps({
        "processed": result.processed,
        "skipped": result.skipped,
        "failed": result.failed,
        "daily_remaining": result.daily_remaining,
    }, ensure_ascii=False, indent=2))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="issue-auto-handler",
        description="Auto-triage + auto-proposal for auto-reported rdd-workflow issues.",
    )
    parser.add_argument("--repo", required=True, help="owner/repo to scan")
    parser.add_argument(
        "--project-root",
        default=str(_REPO_ROOT),
        help="rdd-workflow checkout root (default: repo root)",
    )
    parser.add_argument(
        "--label",
        action="append",
        dest="labels",
        default=None,
        help=(
            "入队标签过滤（可重复；缺省 = 全部入队标签 "
            f"{','.join(_ENQUEUE_LABELS)}）"
        ),
    )
    parser.add_argument(
        "--allowlist",
        default=os.environ.get("ISSUE_HANDLER_ALLOWLIST", ""),
        help="comma-separated repo allowlist (default: env ISSUE_HANDLER_ALLOWLIST)",
    )
    parser.add_argument(
        "--daily-max",
        type=int,
        default=int(os.environ.get("ISSUE_HANDLER_DAILY_MAX", str(_DEFAULT_DAILY_MAX))),
        help="max issues processed per day (default: env / 10)",
    )
    parser.add_argument("--dry-run", action="store_true", help="discover + gate only, no writes")
    parser.add_argument("--json", dest="json_out", action="store_true", help="emit JSON summary")
    parser.add_argument(
        "--consume-tickets",
        action="store_true",
        help="消费入队票据（摘 needs-proposal）—— 由 workflow 在 push 之后调用",
    )
    args = parser.parse_args(argv)

    if args.consume_tickets:
        consume_result = consume_tickets(
            repo=args.repo,
            project_root=Path(args.project_root),
        )
        if args.json_out:
            print(json.dumps({
                "removed": consume_result.removed,
                "skipped": consume_result.skipped,
                "failed": consume_result.failed,
            }, ensure_ascii=False, indent=2))
        else:
            print(
                f"removed={len(consume_result.removed)} "
                f"skipped={len(consume_result.skipped)} "
                f"failed={len(consume_result.failed)}"
            )
        # 消费失败**不**让 job 崩（票保留 ⇒ 下一轮补摘）
        return 0

    result = run(
        repo=args.repo,
        project_root=Path(args.project_root),
        labels=args.labels,
        allowlist=args.allowlist,
        daily_max=args.daily_max,
        dry_run=args.dry_run,
    )

    if args.json_out:
        _emit_json(result)
    else:
        print(
            f"processed={len(result.processed)} skipped={len(result.skipped)} "
            f"failed={len(result.failed)} daily_remaining={result.daily_remaining}"
        )

    return 1 if result.failed else 0


if __name__ == "__main__":
    sys.exit(main())