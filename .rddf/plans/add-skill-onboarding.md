# add-skill-onboarding Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use skill_use("execute") to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 新增 `add-skill-onboarding` skill —— 把「新增一个 skill」从散落三处的散文 checklist 收敛成一句话入口（`skill_use("add-skill-onboarding")`）+ 可执行的 6 阶段 ritual，其中机械登记（`package.json::skills[]` + `skills/INSTALL.md` 表行 + 4 处计数锚点）由幂等脚本完成、first-use 可验证（objective `objective-onboard-new-skill` done-when #1/#3 的载体）。

**Architecture:** 两段式 —— ① `sync_skill_manifest.py` 负责**写**（正向白名单：`package.json` 数组块 + `skills/INSTALL.md` 表行与 4 个计数锚点；默认写 / `--check` 只读 / `--dry-run` 预览；原子写 + 写后回读）；② `verify_onboarding.sh` 负责**验**（frontmatter 合规 + 注册完整性 + first-use 冒烟 + 对 5 个散文计数点输出**动作清单**）。`SKILL.md` 只做 6 阶段编排，正文引用既有件而不复制（SSOT）。

**Tech Stack:** Python 3.11+ 标准库（`argparse` / `json` / `re` / `difflib` / `pathlib`）+ bash 5；复用 `_lib/core/atomic_write.py::atomic_write_text`、`_lib/schemas/skill_role_schema.json`、`_lib/skill_root.sh::resolve_rdd_skill_dir` 的三级 fallback 语义（脚本内自实现，避免 source 副作用）。**零新依赖。**

**Boundary contract (per ADR-0028 + ADR-0051):**
- `add-skill-onboarding` owns `skills/add-skill-onboarding/**`
- **写集只含** `package.json` + `skills/INSTALL.md`（用户 2026-12-07 B2 裁决边界）；其余散文计数**只报告不改**
- 不创建 `openspec/changes/**`（rdd-builder P0 的产物，per ADR-0025）；不自动 commit

**关键顺序约束（必须先读）:**

1. **Task 7（落 `SKILL.md`）之后、Task 8（登记点同步）之前，整套 skill 计数契约测试必然红** —— 磁盘 26→27 而 `package.json` / `INSTALL.md` / `README` / `AGENTS` / `USAGE` / `overview` 仍是 26。**这是预期状态**，不要在中途跑全量门；Task 8 一次性收敛。
2. Task 8 必须**先**改 `tests/unit/test_doc_contracts.py::_COUNT_CLAIM_EXEMPT`（动态化），**再**跑 sync —— 否则 `test_docs_do_not_hardcode_directory_composition_counts` 在 27 时必红（豁免只认 `"26 个子技能"` / `"26 SKILL.md"`）。
3. 本 change 自身即一次真实新增 skill（dogfood）：Task 7 → 8 就是 ritual 的首次真实运行。

**Plan verification:**
- 每个 Task 走完整 TDD 5 步（写测试 → 跑红 → 实现 → 跑绿 → 延后提交）
- 全部 Task 完成后：`./test.sh --gates` 绿 + `./test.sh --full --regression` 无新增失败
- 全局安装证据（AC-13）：`bash install.sh --global` 后 symlink 数 == 27 且 `~/.agents/skills/add-skill-onboarding/SKILL.md` 可读

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/add-skill-onboarding/SKILL.md` | 6 阶段 ritual 编排（P0 命名唯一性 → P1 add-improve 提案 → P2 planner attach → P3 写 SKILL.md 本体 → P4 sync 注册清单 → P5 verify）。frontmatter 按 ADR-0051；`role:` 段按 ADR-0028 + `_lib/schemas/skill_role_schema.json`。正文引用既有件不复制。**不得出现 `../docs/` 引用**（`test_skill_layer1_self_contained.bats`） |
| `skills/add-skill-onboarding/scripts/sync_skill_manifest.py` | 注册清单同步器。canonical 发现（`skills/*/SKILL.md`，排除 `_lib`/`__pycache__`/`cli` + 排除 `metadata.deprecated`）；`--check` / `--dry-run` / 默认写；正向白名单锚点；原子写 + 写后回读；陈旧项只报不删 |
| `skills/add-skill-onboarding/scripts/verify_onboarding.sh` | 验证器。frontmatter 合规 + 注册完整性 + first-use 冒烟（三级 fallback + 命中目录含 `SKILL.md` + 输出命中级别，仅第 3 级标 WARN）+ 5 个散文计数点的**动作清单**（file + 锚点 + 当前值 + 期望值 + severity）；`--no-tests` 跳过契约测试子集 |

### Modified（Task 8 一次性收敛）

| File | Responsibility |
|---|---|
| `package.json` | `skills[]` 插入 `add-skill-onboarding`（字典序第 2 位：`add-improve` < `add-skill-onboarding` < `contract-check`） |
| `skills/INSTALL.md` | 子技能表追加行 + 4 处计数锚点 26→27 |
| `tests/unit/test_doc_contracts.py` | `_COUNT_CLAIM_EXEMPT` 由硬编码 `"26 个子技能"` / `"26 SKILL.md"` 改为动态 `f"{_count_skill_files()} 个子技能"` / `f"{_count_skill_files()} SKILL.md"` |
| `docs/architecture/extension-points.md` | `:7` 的「the project ships 26」改为指向 `package.json::skills[]` 的表述（消除漂移源）；`:9-18` 的 8 步清单改为指向新 ritual |
| `docs/change-quality-guide.md` | `:72-82` 的 5 项 checklist 改为指向新 ritual |
| `README.md` | 计数句 26→27 + 目录树新增 `skills/add-skill-onboarding/` 行 |
| `AGENTS.md` | `:116` / `:163` 两处计数 26→27 |
| `USAGE.md` | `:131` 的「26 个 per-skill 子目录」→27 |
| `docs/architecture/overview.md` | `:8` 的「**26 skills**」→27 + `:81-103` Sub-skills 表新增行 |
| `docs/architecture/skills-and-handoff.md` | `:3` 的「ships 26 skills (19 of them `user-invocable: true`)」→「ships 27 skills (20 of them …)」 |

### Tests

| File | Responsibility |
|---|---|
| `tests/integration/test_add_skill_onboarding.bats` | ≥ 8 cases：`--check` 漏登记 / 陈旧项 / `package.json` 保格式 / `INSTALL.md` 表行 + 4 锚点 / `--dry-run` 只读 / 幂等 / 无副作用 / verify 未登记红 + 已登记绿 + 动作清单 + frontmatter 非法红 |

---

## Tasks

### Task 1: `sync_skill_manifest.py` 骨架 —— canonical 发现 + `--count` + `--check` 漏登记

**Files:**
- Create: `skills/add-skill-onboarding/scripts/sync_skill_manifest.py`
- Test: `tests/integration/test_add_skill_onboarding.bats`

- [x] **Step 1: Write the failing test**

新建 `tests/integration/test_add_skill_onboarding.bats`：

```bash
#!/usr/bin/env bats
# tests/integration/test_add_skill_onboarding.bats
# add-skill-onboarding: 注册清单同步器 + first-use 验证器
load '../test_helper'

setup() {
    PROJECT_ROOT="$(git rev-parse --show-toplevel)"
    SYNC="$PROJECT_ROOT/skills/add-skill-onboarding/scripts/sync_skill_manifest.py"
    VERIFY="$PROJECT_ROOT/skills/add-skill-onboarding/scripts/verify_onboarding.sh"

    FIX="$(mktemp -d "$BATS_TEST_TMPDIR/manifest.XXXXXX")"
    mkdir -p "$FIX/skills/alpha" "$FIX/skills/beta"
    printf -- '---\nname: alpha\ndescription: first skill\n---\n\n# alpha\n' > "$FIX/skills/alpha/SKILL.md"
    printf -- '---\nname: beta\ndescription: second skill\n---\n\n# beta\n' > "$FIX/skills/beta/SKILL.md"

    cat > "$FIX/package.json" <<'JSON'
{
  "name": "fixture",
  "skills": [
    "alpha"
  ]
}
JSON

    cat > "$FIX/skills/INSTALL.md" <<'MD'
First-entry. Copies 全部 1 个子技能 to project.

> v-fixture: 子技能集合见下方表格（当前 1 个）

本技能将 RDD Workflow 的 1 个子技能安装到当前项目目录。

| 技能名称 | 用途 |
|---------|------|
| `alpha` | 第一个 |

- 1 个子技能 symlink 到 `~/.agents/skills/`
MD
}

teardown() {
    rm -rf "$FIX"
}

@test "onboarding sync: --count prints the canonical skill count" {
    run python3 "$SYNC" --project-root "$FIX" --count
    [ "$status" -eq 0 ]
    [ "$output" = "2" ]
}

@test "onboarding sync: --check reports a skill on disk but missing from the manifest" {
    run python3 "$SYNC" --project-root "$FIX" --check
    [ "$status" -eq 1 ]
    [[ "$output" == *"beta"* ]]
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_add_skill_onboarding.bats`
Expected: 2 例 FAIL —— `python3: can't open file .../sync_skill_manifest.py: [Errno 2]`

- [x] **Step 3: Write minimal implementation**

创建 `skills/add-skill-onboarding/scripts/sync_skill_manifest.py`：

```python
#!/usr/bin/env python3
"""sync_skill_manifest.py — 新增 skill 的注册清单同步器。

写集（唯一，用户 2026-12-07 B2 裁决）：package.json::skills[] + skills/INSTALL.md
（子技能表行 + 4 处计数锚点）。USAGE / README / AGENTS / overview /
skills-and-handoff 的散文计数由 verify_onboarding.sh 输出动作清单，本脚本不改。

模式：
  默认       按白名单原子写 + 写后回读校验；陈旧项只报不删
  --check    只比对；有差异 exit 1（不写盘）
  --dry-run  打印 unified diff；不写盘；恒 exit 0
  --count    打印 canonical skill 数（供 verify_onboarding.sh 复用，避免逻辑第二份）
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

EXCLUDE_DIRS = {"_lib", "__pycache__", "cli"}
DEPRECATED_RE = re.compile(r"metadata:.*deprecated:", re.DOTALL)

# INSTALL.md 计数锚点白名单：2 条正则覆盖 4 个锚点（:4/:22/:72 的「N 个子技能」
# 共 3 处 + :18 的「当前 N 个」1 处）。命中数与预期不符 ⇒ 拒绝静默跳过。
INSTALL_COUNT_ANCHORS = (
    (re.compile(r"(\d+)(?=\s*个\s*子技能)"), 3, "N 个子技能（:4 / :22 / :72）"),
    (re.compile(r"当前\s*(\d+)(?=\s*个)"), 1, "当前 N 个（:18）"),
)

TABLE_ROW_RE = re.compile(r"^\|\s*`([A-Za-z0-9._-]+)`\s*\|")
SKILLS_BLOCK_RE = re.compile(r'"skills"\s*:\s*\[(?:[^\[\]]*)\]', re.DOTALL)


class SyncError(RuntimeError):
    """配置/格式异常 —— 一律 fail-loud，不静默降级。"""


def discover_canonical(root: Path) -> list[str]:
    """磁盘上的 canonical skill 名（排除 _lib/__pycache__/cli 与 deprecated shim）。"""
    names: list[str] = []
    for skill_md in sorted((root / "skills").glob("*/SKILL.md")):
        name = skill_md.parent.name
        if name in EXCLUDE_DIRS:
            continue
        if DEPRECATED_RE.search(skill_md.read_text(encoding="utf-8")):
            continue
        names.append(name)
    return names


def read_package_skills(text: str) -> list[str]:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SyncError(f"package.json 解析失败: {exc}") from exc
    skills = payload.get("skills", [])
    if not isinstance(skills, list):
        raise SyncError("package.json 的 skills 不是数组")
    return [str(s) for s in skills]


def read_install_table(text: str) -> list[str]:
    names = []
    for line in text.splitlines():
        match = TABLE_ROW_RE.match(line)
        if match:
            names.append(match.group(1))
    return names


def diff_report(root: Path) -> dict[str, list[str]]:
    """集合比对：missing = 磁盘有清单无；stale = 清单有磁盘无。"""
    canonical = discover_canonical(root)
    existing = read_package_skills((root / "package.json").read_text(encoding="utf-8"))
    table = read_install_table((root / "skills" / "INSTALL.md").read_text(encoding="utf-8"))
    return {
        "missing_package": [n for n in canonical if n not in existing],
        "stale_package": [n for n in existing if n not in canonical],
        "missing_table": [n for n in canonical if n not in table],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="sync skill registration manifests")
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--check", action="store_true", help="只比对，不写盘")
    parser.add_argument("--dry-run", action="store_true", help="打印 diff，不写盘")
    parser.add_argument("--count", action="store_true", help="打印 canonical skill 数")
    parser.add_argument("--description", default=None,
                        help="追加 INSTALL.md 表行时用的人工中文一句话用途")
    args = parser.parse_args(argv)

    root = Path(args.project_root).resolve()
    if args.count:
        print(len(discover_canonical(root)))
        return 0

    report = diff_report(root)
    problems = report["missing_package"] + report["missing_table"]
    if report["stale_package"]:
        print("⚠️  清单中存在磁盘上没有的条目（不删除，需人工确认）: "
              + ", ".join(report["stale_package"]), file=sys.stderr)
    if args.check:
        for key, label in (("missing_package", "package.json::skills[] 缺"),
                           ("missing_table", "skills/INSTALL.md 表缺")):
            if report[key]:
                print(f"❌ {label}: {', '.join(report[key])}")
        if report["stale_package"]:
            print(f"❌ package.json::skills[] 陈旧项: {', '.join(report['stale_package'])}")
        return 1 if problems or report["stale_package"] else 0

    for name in report["missing_package"]:
        print(f"ℹ️  package.json::skills[] 待补: {name}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SyncError as exc:
        print(f"❌ {exc}", file=sys.stderr)
        sys.exit(2)
```

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_add_skill_onboarding.bats`
Expected: 2 例 PASS

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；全部变更在 P3 统一提交。

---

### Task 2: `--check` 陈旧项 + 写模式**绝不删**条目

**Files:**
- Modify: `skills/add-skill-onboarding/scripts/sync_skill_manifest.py`
- Test: `tests/integration/test_add_skill_onboarding.bats`

- [x] **Step 1: Write the failing test**

追加到 bats 文件：

```bash
@test "onboarding sync: --check reports a stale entry and the write mode never deletes it" {
    python3 - "$FIX/package.json" <<'PY'
import json, sys
path = sys.argv[1]
data = json.load(open(path))
data["skills"] = ["alpha", "ghost"]
open(path, "w").write(json.dumps(data, indent=2) + "\n")
PY
    run python3 "$SYNC" --project-root "$FIX" --check
    [ "$status" -eq 1 ]
    [[ "$output" == *"ghost"* ]]

    run python3 "$SYNC" --project-root "$FIX" --description "第二个"
    [ "$status" -eq 0 ]
    grep -q '"ghost"' "$FIX/package.json"
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_add_skill_onboarding.bats -f "stale entry"`
Expected: FAIL —— 写模式下 `ghost` 被删（因为渲染用了 canonical-only）

- [x] **Step 3: Write minimal implementation**

在 `sync_skill_manifest.py` 里把「写」的集合定义为 `canonical ∪ 现有未知条目`，并加渲染函数：

```python
def merged_names(canonical: list[str], existing: list[str]) -> list[str]:
    """canonical ∪ 现有未知条目 —— 陈旧项保留（可能有人正在另处创建），只报不删。"""
    unknown = [n for n in existing if n not in canonical]
    return sorted(set(canonical) | set(unknown))


def render_skills_block(names: list[str]) -> str:
    body = ",\n".join(f'    "{n}"' for n in names)
    return f'"skills": [\n{body}\n  ]'


def write_package_json(text: str, names: list[str]) -> str:
    new_text, hits = SKILLS_BLOCK_RE.subn(lambda _m: render_skills_block(names), text, count=1)
    if hits != 1:
        raise SyncError(f'package.json 的 "skills" 数组块命中 {hits} 次（期望 1）')
    payload = json.loads(new_text)          # 写后回读校验
    if payload.get("skills") != names:
        raise SyncError("package.json 写后回读校验失败：skills[] 与期望不一致")
    return new_text
```

并在 `main()` 的写分支接上（替换当前的 `print` 循环）：

```python
    canonical = discover_canonical(root)
    pkg_path = root / "package.json"
    pkg_text = pkg_path.read_text(encoding="utf-8")
    existing = read_package_skills(pkg_text)
    names = merged_names(canonical, existing)
    new_pkg = write_package_json(pkg_text, names)
    if new_pkg != pkg_text:
        atomic_write_text(pkg_path, new_pkg)
        print(f"✅ package.json::skills[] 已同步（{len(names)} 项）")
```

顶部补 import：`sys.path` 注入 repo 根后 `from _lib.core.atomic_write import atomic_write_text`（实现时按 add-env-bootstrap 的既有做法：先尝试 `skills._lib`，失败再回落 `_lib`）。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_add_skill_onboarding.bats`
Expected: 3 例 PASS（`ghost` 保留，`--check` exit 1）

- [x] **Step 5: Defer commit**

---

### Task 3: 写模式 —— `package.json` 数组块替换（保格式 / 字典序 / 回读校验）

**Files:**
- Modify: `skills/add-skill-onboarding/scripts/sync_skill_manifest.py`
- Test: `tests/integration/test_add_skill_onboarding.bats`

- [x] **Step 1: Write the failing test**

```bash
@test "onboarding sync: write mode keeps key order and only touches the skills array" {
    before_other=$(python3 - "$FIX/package.json" <<'PY'
import json, sys
print(json.load(open(sys.argv[1]))["name"])
PY
)
    run python3 "$SYNC" --project-root "$FIX" --description "第二个"
    [ "$status" -eq 0 ]

    python3 - "$FIX/package.json" <<'PY'
import json, sys
path = sys.argv[1]
raw = open(path).read()
data = json.loads(raw)
assert data["skills"] == ["alpha", "beta"], data["skills"]
assert data["name"] == "fixture", "其它键必须原样保留"
assert '    "alpha",' in raw and '    "beta"' in raw, raw
assert raw.count('"skills"') == 1, "只应出现一次 skills 块"
PY
    [ "$before_other" = "fixture" ]
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_add_skill_onboarding.bats -f "key order"`
Expected: FAIL —— `data["skills"]` 仍是 `["alpha", "ghost"]`（Task 2 的写分支尚未把 canonical 并进去）或断言 `"beta"` 缺失

- [x] **Step 3: Write minimal implementation**

Task 2 的 `merged_names` + `write_package_json` 已实现主体；本步补**格式保真**的两条约束：

```python
SKILLS_BLOCK_RE = re.compile(r'"skills"\s*:\s*\[[^\[\]]*\]', re.DOTALL)
```

并在 `write_package_json` 之后加「除 `skills` 块外零变化」的断言：

```python
def assert_only_skills_block_changed(old: str, new: str) -> None:
    old_stripped = SKILLS_BLOCK_RE.sub('"skills": []', old)
    new_stripped = SKILLS_BLOCK_RE.sub('"skills": []', new)
    if old_stripped != new_stripped:
        raise SyncError("package.json 除 skills 块外发生了其它改动（拒绝写盘）")
```

在写盘前调用 `assert_only_skills_block_changed(pkg_text, new_pkg)`。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_add_skill_onboarding.bats`
Expected: 4 例 PASS

- [x] **Step 5: Defer commit**

---

### Task 4: 写模式 —— `INSTALL.md` 表行追加 + 4 锚点计数

**Files:**
- Modify: `skills/add-skill-onboarding/scripts/sync_skill_manifest.py`
- Test: `tests/integration/test_add_skill_onboarding.bats`

- [x] **Step 1: Write the failing test**

```bash
@test "onboarding sync: write mode appends the table row and rewrites all 4 count anchors" {
    run python3 "$SYNC" --project-root "$FIX" --description "第二个"
    [ "$status" -eq 0 ]

    grep -q '| `beta` | 第二个 |' "$FIX/skills/INSTALL.md"
    [ "$(grep -cE '[0-9]+ 个子技能' "$FIX/skills/INSTALL.md")" -eq 3 ]
    ! grep -qE '(^|[^0-9])1 个子技能' "$FIX/skills/INSTALL.md"
    grep -qE '2 个子技能' "$FIX/skills/INSTALL.md"
    grep -qE '当前 2 个' "$FIX/skills/INSTALL.md"
}

@test "onboarding sync: appending a table row without --description fails loudly" {
    run python3 "$SYNC" --project-root "$FIX"
    [ "$status" -eq 2 ]
    [[ "$output" == *"--description"* ]]
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_add_skill_onboarding.bats -f "count anchors"`
Expected: FAIL —— `INSTALL.md` 未被改写（计数仍是 1，表里没有 `beta`）

- [x] **Step 3: Write minimal implementation**

```python
def write_install_md(text: str, names: list[str], description: str | None) -> str:
    table_names = read_install_table(text)
    missing = [n for n in names if n not in table_names]
    if missing and not description:
        raise SyncError(
            "INSTALL.md 需追加表行，但未提供 --description（人工中文一句话用途）: "
            + ", ".join(missing)
        )

    for pattern, expected, label in INSTALL_COUNT_ANCHORS:
        found = len(pattern.findall(text))
        if found != expected:
            raise SyncError(
                f"INSTALL.md 计数锚点命中 {found} 次、期望 {expected} 次（{label}）"
                "；句式疑似变更 ⇒ 拒绝静默跳过，请先更新白名单"
            )

    new_text = text
    for pattern, _expected, _label in INSTALL_COUNT_ANCHORS:
        new_text = pattern.sub(str(len(names)), new_text)

    if missing:
        lines = new_text.splitlines()
        rows = [i for i, line in enumerate(lines) if TABLE_ROW_RE.match(line)]
        if not rows:
            raise SyncError("INSTALL.md 未找到子技能表（无 `| \\`name\\` |` 行）")
        insert_at = rows[-1] + 1
        lines[insert_at:insert_at] = [f"| `{n}` | {description} |" for n in missing]
        new_text = "\n".join(lines) + ("\n" if new_text.endswith("\n") else "")
    return new_text
```

并在 `main()` 写分支接上：

```python
    inst_path = root / "skills" / "INSTALL.md"
    inst_text = inst_path.read_text(encoding="utf-8")
    canonical = discover_canonical(root)
    names = merged_names(canonical, read_package_skills(pkg_text))
    new_inst = write_install_md(inst_text, names, args.description)
    if new_inst != inst_text:
        atomic_write_text(inst_path, new_inst)
        print(f"✅ skills/INSTALL.md 已同步（表行 + 4 处计数 = {len(names)}）")
```

`--dry-run` 分支用 `difflib.unified_diff` 打印两文件 diff 后 `return 0`。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_add_skill_onboarding.bats`
Expected: 6 例 PASS

- [x] **Step 5: Defer commit**

---

### Task 5: `--dry-run` 只读 + 幂等 + 无副作用

**Files:**
- Test: `tests/integration/test_add_skill_onboarding.bats`

- [x] **Step 1: Write the failing test**

```bash
@test "onboarding sync: --dry-run prints a diff and writes nothing" {
    before=$(sha256sum "$FIX/package.json" "$FIX/skills/INSTALL.md" | sha256sum)
    run python3 "$SYNC" --project-root "$FIX" --dry-run --description "第二个"
    [ "$status" -eq 0 ]
    [[ "$output" == *"beta"* ]]
    after=$(sha256sum "$FIX/package.json" "$FIX/skills/INSTALL.md" | sha256sum)
    [ "$before" = "$after" ]
}

@test "onboarding sync: two runs are idempotent and unrelated files are untouched" {
    mkdir -p "$FIX/docs/adr" "$FIX/openspec/changes/x"
    printf 'adr\n' > "$FIX/docs/adr/x.md"
    printf 'changelog\n' > "$FIX/CHANGELOG.md"
    printf 'proposal\n' > "$FIX/openspec/changes/x/proposal.md"
    decoys=$(sha256sum "$FIX/docs/adr/x.md" "$FIX/CHANGELOG.md" \
        "$FIX/openspec/changes/x/proposal.md" | sha256sum)

    python3 "$SYNC" --project-root "$FIX" --description "第二个"
    first=$(sha256sum "$FIX/package.json" "$FIX/skills/INSTALL.md" | sha256sum)
    python3 "$SYNC" --project-root "$FIX" --description "第二个"
    second=$(sha256sum "$FIX/package.json" "$FIX/skills/INSTALL.md" | sha256sum)
    [ "$first" = "$second" ]

    after=$(sha256sum "$FIX/docs/adr/x.md" "$FIX/CHANGELOG.md" \
        "$FIX/openspec/changes/x/proposal.md" | sha256sum)
    [ "$decoys" = "$after" ]
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_add_skill_onboarding.bats -f "--dry-run"`
Expected: FAIL —— `--dry-run` 目前走了写分支（文件被改，哈希不等）

- [x] **Step 3: Write minimal implementation**

在 `main()` 的最前面（`--count` 之后）加只读分支：

```python
    pkg_path = root / "package.json"
    inst_path = root / "skills" / "INSTALL.md"
    pkg_text = pkg_path.read_text(encoding="utf-8")
    inst_text = inst_path.read_text(encoding="utf-8")
    canonical = discover_canonical(root)

    if args.dry_run:
        names = merged_names(canonical, read_package_skills(pkg_text))
        planned = {
            str(pkg_path): write_package_json(pkg_text, names),
            str(inst_path): write_install_md(inst_text, names, args.description),
        }
        for path, new_text in planned.items():
            old_text = pkg_text if path.endswith("package.json") else inst_text
            sys.stdout.writelines(difflib.unified_diff(
                old_text.splitlines(keepends=True), new_text.splitlines(keepends=True),
                fromfile=f"a/{path}", tofile=f"b/{path}"))
        return 0
```

幂等性由「渲染结果 == 原文即不写」保证（`if new_text != old_text` 才 `atomic_write_text`）。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_add_skill_onboarding.bats`
Expected: 8 例 PASS

- [x] **Step 5: Defer commit**

---

### Task 6: `verify_onboarding.sh` —— 注册完整性 + frontmatter + first-use 冒烟 + 动作清单

**Files:**
- Create: `skills/add-skill-onboarding/scripts/verify_onboarding.sh`
- Test: `tests/integration/test_add_skill_onboarding.bats`

- [x] **Step 1: Write the failing test**

```bash
@test "onboarding verify: unregistered skill is red and names the missing places" {
    mkdir -p "$FIX/skills/gamma"
    printf -- '---\nname: gamma\ndescription: third\nuser-invocable: true\n---\n\n# gamma\n' \
        > "$FIX/skills/gamma/SKILL.md"
    run bash "$VERIFY" gamma --project-root "$FIX" --no-tests
    [ "$status" -eq 1 ]
    [[ "$output" == *"package.json"* ]]
    [[ "$output" == *"INSTALL.md"* ]]
}

@test "onboarding verify: a SKILL.md without frontmatter is red with the reason" {
    mkdir -p "$FIX/skills/gamma"
    printf 'no frontmatter here\n' > "$FIX/skills/gamma/SKILL.md"
    run bash "$VERIFY" gamma --project-root "$FIX" --no-tests
    [ "$status" -eq 1 ]
    [[ "$output" == *"frontmatter"* ]]
}

@test "onboarding verify: a registered skill is green and reports the manual action list" {
    printf '%s\n' '`skills/` 目录当前包含 **1 个 per-skill 子目录**' > "$FIX/USAGE.md"
    python3 "$SYNC" --project-root "$FIX" --description "第二个"
    run bash "$VERIFY" beta --project-root "$FIX" --no-tests
    [ "$status" -eq 0 ]
    [[ "$output" == *"USAGE.md"* ]]
    [[ "$output" == *"per-skill 子目录"* ]]
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_add_skill_onboarding.bats -f "onboarding verify"`
Expected: 3 例 FAIL —— `verify_onboarding.sh: No such file or directory`

- [x] **Step 3: Write minimal implementation**

创建 `skills/add-skill-onboarding/scripts/verify_onboarding.sh`（**注意**：本仓 lint 禁止 `python3 -c '…'` 载荷内出现引号 ⇒ 一律用 `python3 - <<'PY'` heredoc）：

```bash
#!/usr/bin/env bash
# verify_onboarding.sh <skill-name> [--project-root <root>] [--no-tests]
# 注册完整性 + frontmatter 合规 + first-use 冒烟 + 散文计数动作清单。
set -uo pipefail

NAME=""
PROJECT_ROOT=""
WITH_TESTS=1
while [ $# -gt 0 ]; do
    case "$1" in
        --project-root=*) PROJECT_ROOT="${1#--project-root=}" ;;
        --project-root)   PROJECT_ROOT="${2:-}"; shift ;;
        --no-tests)       WITH_TESTS=0 ;;
        -*)               echo "未知参数: $1" >&2; exit 2 ;;
        *)                [ -z "$NAME" ] && NAME="$1" ;;
    esac
    shift
done
[ -z "$NAME" ] && { echo "usage: verify_onboarding.sh <skill-name> [--project-root <root>] [--no-tests]" >&2; exit 2; }
[ -z "$PROJECT_ROOT" ] && PROJECT_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
SYNC="$SCRIPT_DIR/sync_skill_manifest.py"

FAIL=0
ok()   { echo "  ✅ $*"; }
bad()  { echo "  ❌ $*"; FAIL=1; }
warn() { echo "  ⚠️  $*"; }

SKILL_DIR="$PROJECT_ROOT/skills/$NAME"
SKILL_MD="$SKILL_DIR/SKILL.md"
echo "=== verify onboarding: $NAME ==="

# 1. SKILL.md 存在
[ -f "$SKILL_MD" ] && ok "SKILL.md 存在" || { bad "SKILL.md 不存在: $SKILL_MD"; echo "FAIL"; exit 1; }

# 2. frontmatter 合规（首行 --- / YAML 可解析 / 必填字段 / role 段过 schema）
PROJECT_ROOT="$PROJECT_ROOT" SKILL_MD="$SKILL_MD" python3 - <<'PY' || FAIL=1
import json, os, sys
from pathlib import Path

skill_md = Path(os.environ["SKILL_MD"])
root = Path(os.environ["PROJECT_ROOT"])
text = skill_md.read_text(encoding="utf-8")
lines = text.splitlines()

problems = []
if not lines or lines[0].strip() != "---":
    problems.append("frontmatter 缺失（首行必须是 ---）")
    print("  ❌ " + problems[0]); sys.exit(1)
try:
    end = lines.index("---", 1)
except ValueError:
    problems.append("frontmatter 未闭合（前 40 行内无第二个 ---）")
    print("  ❌ " + problems[-1]); sys.exit(1)

import re
block = "\n".join(lines[1:end])
def field(name: str) -> str | None:
    m = re.search(rf"^{re.escape(name)}\s*:\s*(.+)$", block, re.MULTILINE)
    return m.group(1).strip() if m else None

for required in ("name", "description", "license", "compatibility"):
    if not field(required):
        problems.append(f"缺 frontmatter 字段: {required}")
if field("user-invocable") not in ("true", "True"):
    problems.append("user-invocable 必须是 true")
if field("name") and field("name").strip('"\'') != skill_md.parent.name:
    problems.append(f"frontmatter name 与目录名不一致: {field('name')} vs {skill_md.parent.name}")

if "role:" not in block:
    problems.append("缺 role: 段（ADR-0028 要求每个 skill 声明 role.boundaries）")
else:
    try:
        sys.path.insert(0, str(root))
        import yaml  # requirements.txt 已声明
        from jsonschema import validate
        schema = json.loads((root / "_lib" / "schemas" / "skill_role_schema.json").read_text(encoding="utf-8"))
        validate(instance=yaml.safe_load(block)["role"], schema=schema)
    except Exception as exc:  # noqa: BLE001 - 任何校验异常都算不合规
        problems.append(f"role 段未过 skill_role_schema.json: {exc}")

if problems:
    for p in problems:
        print("  ❌ " + p)
    sys.exit(1)
print("  ✅ frontmatter 合规（含 role 段 schema 校验）")
PY

# 3. 注册完整性（复用 sync --check，单一实现）
if python3 "$SYNC" --project-root "$PROJECT_ROOT" --check >/tmp/verify_sync.$$ 2>&1; then
    ok "注册清单完整（package.json::skills[] + INSTALL.md 表 + 4 处计数）"
else
    grep -q "package.json" /tmp/verify_sync.$$ && bad "package.json::skills[] 缺 $NAME"
    grep -q "INSTALL.md" /tmp/verify_sync.$$ && bad "skills/INSTALL.md 表缺 $NAME 或缺计数行"
    grep -q "陈旧项" /tmp/verify_sync.$$ && bad "package.json::skills[] 存在陈旧项（$(grep '陈旧项' /tmp/verify_sync.$$)）"
fi
rm -f /tmp/verify_sync.$$

# 4. first-use 冒烟：三级 fallback，命中目录必须确有 SKILL.md
RESOLVED=""
LEVEL=""
if [ -d "$PROJECT_ROOT/.opencode/skills/$NAME" ]; then
    RESOLVED="$PROJECT_ROOT/.opencode/skills/$NAME"; LEVEL=1
elif [ -d "${HOME:-/nonexistent}/.agents/skills/$NAME" ]; then
    RESOLVED="${HOME}/.agents/skills/$NAME"; LEVEL=2
else
    [ -z "${RDD_WORKFLOW_SRC:-}" ] && export RDD_WORKFLOW_SRC="$PROJECT_ROOT"
    if [ -d "$RDD_WORKFLOW_SRC/skills/$NAME" ]; then
        RESOLVED="$RDD_WORKFLOW_SRC/skills/$NAME"; LEVEL=3
    fi
fi
if [ -z "$RESOLVED" ]; then
    bad "first-use 冒烟：三级 fallback 均未命中 $NAME（本地/全局/源码）"
elif [ ! -f "$RESOLVED/SKILL.md" ]; then
    bad "first-use 冒烟：命中目录但无 SKILL.md（$RESOLVED）—— 目录存在 ≠ skill 可用"
elif [ "$LEVEL" = "3" ]; then
    warn "first-use 冒烟：仅命中第 3 级（源码 checkout）⇒ 尚未重装全局，应跑 bash install.sh --global"
else
    ok "first-use 冒烟：命中第 $LEVEL 级（$RESOLVED）"
fi

# 5. 动作清单（只报告，不自动改 —— B2 写集边界）
CANON=$(python3 "$SYNC" --project-root "$PROJECT_ROOT" --count)
echo "  ---- 动作清单（需人工同步，期望值 = canonical $CANON）----"
check_count() {
    local rel="$1" pattern="$2" label="$3"
    [ -f "$PROJECT_ROOT/$rel" ] || { echo "  ·  $rel 不存在，跳过"; return 0; }
    local line
    line=$(grep -nE "$pattern" "$PROJECT_ROOT/$rel" | head -1)
    if [ -z "$line" ]; then
        echo "  ·  $rel: 未发现锚点（$label）—— 若已新增该行，请人工确认"
    elif printf '%s' "$line" | grep -qE "(^|[^0-9])$CANON([^0-9]|$)"; then
        echo "  ✅ $rel: $label = $CANON（$(printf '%s' "$line" | cut -d: -f1) 行）"
    else
        echo "  ❌ 守卫会红 $rel: $label 非 $CANON ⇒ $(printf '%s' "$line" | cut -d: -f1) 行需改"
    fi
}
check_count "USAGE.md"   "个 per-skill 子目录" "per-skill 子目录计数"
check_count "README.md"  "个子技能"            "子技能计数"
check_count "AGENTS.md"  "个子技能"            "子技能计数"
check_count "AGENTS.md"  "SKILL\\.md"          "SKILL.md 计数"
check_count "docs/architecture/overview.md" "\\*\\*[0-9]+ skills\\*\\*" "skills 计数"
check_count "docs/architecture/skills-and-handoff.md" "ships [0-9]+ skills" "ships N skills"

# 6. 契约测试子集（--no-tests 跳过：bats 自身调用时防递归）
if [ "$WITH_TESTS" = "1" ] && [ -z "${BATS_TEST_FILENAME:-}" ]; then
    echo "  ---- 契约测试子集 ----"
    ( cd "$PROJECT_ROOT" && bats tests/integration/test_skill_metadata_consistency.bats \
        tests/integration/test_doc_contracts.bats ) || FAIL=1
    ( cd "$PROJECT_ROOT" && python3 -m pytest tests/unit/test_doc_contracts.py \
        tests/unit/test_docs_consistency.py -q ) || FAIL=1
fi

if [ "$FAIL" = "0" ]; then echo "PASS"; exit 0; else echo "FAIL"; exit 1; fi
```

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_add_skill_onboarding.bats`
Expected: 11 例 PASS

- [x] **Step 5: Defer commit**

---

### Task 7: 新 skill 本体 `skills/add-skill-onboarding/SKILL.md`

**Files:**
- Create: `skills/add-skill-onboarding/SKILL.md`
- Test: `tests/smoke.bats` + `tests/unit/test_skill_role_schema.py` + `tests/integration/test_skill_layer1_self_contained.bats`

- [x] **Step 1: Write the failing test**

（本 Task 的"测试"是既有守卫 —— 先确认它们当前对缺失文件的行为）

Run: `bats tests/smoke.bats -f "valid frontmatter"` 与 `python3 -m pytest tests/unit/test_skill_role_schema.py -q`
Expected: 前者 PASS（glob 只扫已存在的 `skills/*/SKILL.md`）—— 所以本 Task 的红点用**新 skill 的 verify** 来锁：

```bash
@test "onboarding verify: the shipped add-skill-onboarding skill passes its own verifier" {
    run bash "$VERIFY" add-skill-onboarding --project-root "$PROJECT_ROOT" --no-tests
    [ "$status" -eq 0 ]
    [[ "$output" == *"frontmatter 合规"* ]]
}
```

（⚠ 此用例在 Task 7 完成前、Task 8 完成前都会红 —— Task 8 才把它转绿。Step 2 只确认「红」是**因为 SKILL.md 不存在**。）

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_add_skill_onboarding.bats -f "its own verifier"`
Expected: FAIL —— `SKILL.md 不存在: <repo>/skills/add-skill-onboarding/SKILL.md`

- [x] **Step 3: Write minimal implementation**

创建 `skills/add-skill-onboarding/SKILL.md`，frontmatter 按 ADR-0051 + `skill_role_schema.json`（`owns`/`not_owns` 条目**不得含括号**、各 ≥1 条），正文 6 阶段；**不得出现 `../docs/` 引用**：

```markdown
---
name: add-skill-onboarding
description: |
  新增 skill 的标准化 onboarding 入口 —— 6 阶段 ritual。

  Invoke when BOTH:
    1. 需要新增一个 `skills/<name>/SKILL.md`（含 v0.x 实验 skill）
    2. 需要同步注册清单（package.json::skills[] + skills/INSTALL.md）并验证 first-use

  不适用：纯 bugfix / refactor（走 rdd-quick 旁路即可）。

  Boundary ownership: see role.boundaries.owns / not_owns.
license: MIT
compatibility: requires rdd-workflow 项目结构（skills/ + package.json + .rddf/）
metadata:
  author: rdd-workflow
  version: "1.0"
  evolved-from: "docs/architecture/extension-points.md Adding a New Skill + add-improve"
  user-invocable: true
role:
  title: "Add-skill onboarding (新增 skill 编排者)"
  perspective: "Think in terms of extension-point registration completeness: what must change on disk, in the manifest, in the install table, and how to prove the new skill is reachable."
  boundaries:
    owns:
      - "skills/add-skill-onboarding/**"
    not_owns:
      - "openspec/changes/<name>/proposal.md"
      - "docs/adr/ADR-*.md"
      - "install.sh"
    human_involvement: "medium"
---

# Add Skill Onboarding

> 📖 **术语澄清**: 本 skill 编排的是 **skill 新增流程**；improvement / openspec proposal 分别由
> `add-improve` 与 `rdd-builder` P0 产出，本 skill 不越界创建。

## 为什么有 6 个阶段（而不是一份 checklist）

新增一个 skill 需要同时改动 **7 处主清单 + 5 处派生计数**，其中 2 处**无自动守卫**（静默漂移）。
散文 checklist 不产生机械动作 ⇒ 本 skill 把「能机械化的部分」交给脚本，把「需要人判断的部分」
收敛成一份**动作清单**（验证器输出，带 severity）。

## Phase 0 — 命名与唯一性（read-only）

1. 名称必须 kebab-case、描述性强（`rdd-arch` / `add-improve` / `add-skill-onboarding`）。
2. 双重去重：`ls skills/` 与 `python3 -c` 读 `package.json::skills[]`（两者都无同名才继续）。
3. **同名目录已存在 ⇒ 报红并中止**（本 skill 不覆盖任何既有 skill）。

## Phase 1 — 提案（HARD-GATE）

```
skill_use("add-improve")
```

产出 `.rddf/improvements/<name>.md`（7 段），并由
`skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh` 校验通过。
**不得跳过 HARD-GATE**；**不得**在本阶段创建 `openspec/changes/**`。

## Phase 2 — attach 到 roadmap 主题

```
rddf planner attach <name> --project-id "<主题>" --phase <phase>
```

`--project-id` 的可接受值 = `.rddf/roadmap.md` 的 Phase Skeleton Theme 列 ∪
`.rddf/roadmap/{phases,features}/*.md` 的 `主题:` 行（`_lib/planner_attach.py`）。

## Phase 3 — 写 SKILL.md 本体

frontmatter 必填：`name`（= 目录名）/ `description` / `license` / `compatibility` /
`metadata.{author,version,evolved-from,user-invocable}` / `role:`（`title` + `perspective` +
`boundaries.{owns,not_owns,human_involvement}`，路径条目不得含括号）。

- `user-invocable: true`（面向用户的入口 skill）；
- `rdd-*` 前缀才需 Stage 1 Hook 声明（其余前缀不适用）；
- 正文**不得**引用 `../docs/`（Layer 1 自包含，`test_skill_layer1_self_contained.bats`）。

## Phase 4 — 同步注册清单（写）

```
python3 skills/add-skill-onboarding/scripts/sync_skill_manifest.py --description "<中文一句话用途>"
```

写集只有两处：`package.json::skills[]`（字典序）与 `skills/INSTALL.md`（表行 + 4 个计数锚点）。
`--check` 只读（diff 时 exit 1，可进 CI）；`--dry-run` 打印 diff。

## Phase 5 — 验证 + 动作清单

```
bash skills/add-skill-onboarding/scripts/verify_onboarding.sh <name>
```

输出：frontmatter 合规 / 注册完整性 / first-use 冒烟（仅命中第 3 级 fallback 时标 WARN ——
意味「尚未重装全局」）/ **动作清单**（`USAGE.md` / `README.md` / `AGENTS.md` /
`overview.md` / `skills-and-handoff.md` 的散文计数，带「守卫会红 / 无守卫静默」分级）。

按动作清单补齐后，重跑全局安装：

```
bash install.sh --global
```

⇒ `~/.agents/skills/<name>/SKILL.md` 必须可读，且 symlink 数 == canonical 计数。

## Phase 6 — 收口

`./test.sh --gates` + `./test.sh --full --regression` 必须绿。**不自动 commit**（planner 单门控）。

## 与既有件的分工

| 关注点 | 归谁 |
|---|---|
| improvement 5/7 段 + HARD-GATE | `add-improve` + `rdd-workflow-brainstorm` |
| openspec proposal / change | `rdd-builder` P0（per ADR-0025） |
| 注册清单机械同步 | 本 skill 的 `sync_skill_manifest.py` |
| 散文计数（USAGE/README/AGENTS/overview/skills-and-handoff） | **人工**（本 skill 只输出动作清单） |
| 环境层 bootstrap（openspec/git/AI 配置） | `rdd-env-bootstrap`（ADR-0053） |
```

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_add_skill_onboarding.bats -f "its own verifier"`
Expected: 仍可能 FAIL（若 Task 8 尚未同步注册清单）—— **Step 4 的绿点由 Task 8 提供**；本步只确认 frontmatter 一段转绿：
Run: `bash skills/add-skill-onboarding/scripts/verify_onboarding.sh add-skill-onboarding --no-tests`
Expected: 输出含 `✅ frontmatter 合规`；注册段落红（预期，Task 8 收敛）

- [x] **Step 5: Defer commit**

---

### Task 8: 真实仓注册同步 + 既有文件必要改动（dogfood 首次真实运行）

**Files:**
- Modify: `tests/unit/test_doc_contracts.py`（`_COUNT_CLAIM_EXEMPT` 动态化 —— **必须先做**）
- Modify: `package.json` / `skills/INSTALL.md`（由 sync 脚本写）
- Modify: `docs/architecture/extension-points.md` / `docs/change-quality-guide.md`（SSOT 收敛）
- Modify: `README.md` / `AGENTS.md` / `USAGE.md` / `docs/architecture/overview.md` / `docs/architecture/skills-and-handoff.md`（动作清单项）

- [x] **Step 1: Write the failing test**

先让守卫报红（这是**预期**的红，证明 27 个 skill 会打破现状）：

Run: `python3 -m pytest tests/unit/test_doc_contracts.py -q -k hardcode`
Expected: FAIL —— `README.md:33 hardcodes a drift-prone count ('26 个子技能')` 之类

- [x] **Step 2: Run test to verify it fails**

（同上；记录红点原文到实现记录）

- [x] **Step 3: Write minimal implementation**

1. `_COUNT_CLAIM_EXEMPT` 动态化（`tests/unit/test_doc_contracts.py:480-483`）：

```python
_COUNT_CLAIM_EXEMPT = (
    f"{_count_skill_files()} 个子技能",   # skill 计数 —— 由既有动态守卫锁定
    f"{_count_skill_files()} SKILL.md",   # 同上
)
```

2. 跑 sync 写注册清单：

```bash
python3 skills/add-skill-onboarding/scripts/sync_skill_manifest.py --description "新增 skill 标准化 onboarding（命名→提案→attach→SKILL.md→注册同步→验证）"
```

3. `docs/architecture/extension-points.md:7-18`：`:7` 的「the project ships 26 and grows over time」
改为「the project ships the sub-skill set listed in `package.json::skills[]`（与磁盘 `skills/*/SKILL.md` 同步）」；
`:9-18` 的 8 步清单保留但加一行指引：「完整 ritual（含注册同步与 first-use 验证）见 `skills/add-skill-onboarding/SKILL.md`」。

4. `docs/change-quality-guide.md:72-82`：5 项 checklist 顶端加一行
「> 本节是清单式摘要；完整 ritual 见 `skills/add-skill-onboarding/SKILL.md`（Phase 4 自动同步 `package.json` + `INSTALL.md`）」。

5. 按 verify 的**动作清单**逐项改：`USAGE.md:131`（26→27）、`README.md:33`（26→27）+ 目录树新增
`skills/add-skill-onboarding/` 行、`AGENTS.md:116/163`（26→27）、`docs/architecture/overview.md:8`（26→27）
+ Sub-skills 表新增行、`docs/architecture/skills-and-handoff.md:3`（`26 skills (19 of them` → `27 skills (20 of them`）。

- [x] **Step 4: Run test to verify it passes**

Run: `bash skills/add-skill-onboarding/scripts/verify_onboarding.sh add-skill-onboarding`（不带 `--no-tests`）
Expected: `PASS`；动作清单全部 `✅`；契约测试子集全绿

Run: `bats tests/integration/test_add_skill_onboarding.bats`
Expected: 12 例 PASS

- [x] **Step 5: Defer commit**

---

### Task 9: 门 + 全局安装证据（AC-13）+ 实测记录（AC-18）

**Files:**
- Modify: `openspec/changes/add-skill-onboarding/tasks.md`（实测记录段）

- [x] **Step 1: 跑静态门**

Run: `./test.sh --gates`
Expected: `ALL PASSED`

- [x] **Step 2: 跑全量回归**

Run: `./test.sh --full --regression`
Expected: 无新增失败（`report_regression.sh` 报 `新增失败: 0`）

- [x] **Step 3: 全局安装证据（AC-13）**

```bash
bash install.sh --global
ls ~/.agents/skills/add-skill-onboarding/SKILL.md
ls -l ~/.agents/skills | grep -c '^l'   # 与 canonical 计数比对
python3 skills/add-skill-onboarding/scripts/sync_skill_manifest.py --count
```

Expected: `SKILL.md` 可读；symlink 数与 `--count` 输出相等（27）

- [x] **Step 4: 实测记录（AC-18，≥2 次取均值）**

在 `openspec/changes/add-skill-onboarding/tasks.md` 末尾加：

```markdown
## 实测记录（objective Go#2：≤30 分钟均值）

| 轮次 | 起 | 止 | 用时 | 备注 |
|---|---|---|---|---|
| 1（本次 dogfood） | <UTC> | <UTC> | <N> 分钟 | 含 Task 1-9 全流程 |
| 2（复跑登记+验证） | <UTC> | <UTC> | <N> 分钟 | 仅 Phase 4-5 + 全局安装 |

均值：<N> 分钟（目标 ≤30）
```

- [ ] **Step 5: Defer commit**

按仓库约定，P2 全部 task 通过后在 worktree/分支内做一次聚合 commit，归档前由 P3 强制校验。

---

## 实施期发现（P2 记录，均已在本次 change 内处置）

| # | 发现 | 根因 | 处置 | 性质 |
|---|---|---|---|---|
| 1 | `sync_install_md` 把 `当前 1 个` 改成了 `2 个`（丢「当前」前缀） | `re.sub(str(n), text)` 替换的是**整个 match**，而 `当前\s*(\d+)` 的 match 含前缀 | 改为按 group span 精确替换（`_replace_group` + `functools.partial`）；白名单元组增加「数字所在 group 序号」 | **测试抓到**（Task 4 第 5 例） |
| 2 | 动作清单两处误报：`AGENTS.md:138`（正文表行）与 `README.md:454`（列表项 `1. 每个子技能`） | 锚点 regex 太松（`SKILL.md` / `个子技能` 命中散文） | 收紧为「数字 + 量词」（`[0-9]+\s*个子技能` / `[0-9]+\s*SKILL\.md`），并改为**逐处检查**而非只看首行 | 实现自检 |
| 3 | `docs-consistency` 报 1 CRITICAL：`skills/add-skill-onboarding/SKILL.md` 含 `../docs/` 字面量 | `skill-ext-docs-ref` 是**纯 grep**，分不清「禁止措辞」与「真引用」——我在「不得引用 `../docs/`」这句话里写出了该字面量 | 改写措辞为「不得出现指向上级 `docs/` 目录的相对引用」并点名该检查 | **全量回归抓到**（bats regression 新增失败） |
| 4 | `test_skill_description_convention.bats::every SKILL.md description is under 200 tokens` 新增失败 | **潜伏 off-by-one**：`skill_count` 把 `skills/INSTALL.md` 也算进去，再与硬编码 `27` 比较 ⇒ 旧态 26 SKILL + 1 INSTALL = 27 **恰好通过**；新增第 27 个 skill 后变 28 ⇒ 暴露 | `INSTALL.md` 不计数（对齐 `_count_skill_files()` 语义）；断言改为「与 `skills/*/SKILL.md` glob 数相等」+ 反空跑守卫（glob 为 0 必须红） | **全量回归抓到** |
| 5 | `global_install: Python resolves _lib to global symlink target, not source` 新增失败 | 为取证 AC-13 我**从 worktree** 跑了 `install.sh --global` ⇒ `.pth`/`~/.agents/_lib` 指向 worktree，测试断言「不得解析到非源仓路径」 | 从**主仓**重跑 `install.sh --global` 复位（`.pth` → `/workspace/main/rdd-workflow`）；P3 合并后再跑一次让 `add-skill-onboarding` 指针落到主仓 | **全量回归抓到** |

⇒ 结论：`--full --regression` 的 2 个新增失败**都是真问题**（1 个是我的文档写法触发钝检查、1 个是我取证方式破坏全局状态），加上 1 个潜伏 off-by-one；无一是"改测试迁就实现"。
