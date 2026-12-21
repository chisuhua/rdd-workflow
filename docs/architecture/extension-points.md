# Extension Points

This doc is for contributors. It captures the **how** for the most common extension operations: adding a skill, a detector/action, a CLI subcommand, or an ADR. Each operation has a checklist.

## Adding a New Skill

Skills are first-class extensions — the project ships the sub-skill set listed in
`package.json::skills[]` (kept in sync with the `skills/*/SKILL.md` files on disk).

> **完整 ritual**（含注册清单同步与 first-use 验证）见 `skills/add-skill-onboarding/SKILL.md`。
> 下面这份 checklist 是**摘要**；两者不一致时以该 skill 的 6 阶段流程为准。

**Checklist**:

1. **Pick a name** that is unique, kebab-case, descriptive (`rdd-arch`, `add-improve`, `rdd-env-check`).
2. **Copy the frontmatter** from a similar skill (e.g. `skills/<existing-skill>/SKILL.md`). Fill in `name`, `description`, `license`, `compatibility`, and `metadata.{author, version, evolved-from, user-invocable}`. Set `version: 1.0` for new skills.
3. **Write the body** following the "state machine" pattern: numbered phases, each with a clear gate. Match the style of `skills/rdd-arch/SKILL.md`.
4. **Add `scripts/`** under the skill dir if any block exceeds ~50 lines (ADR-0021). Bash + Python mixed, with `*.sh` orchestrators and `*.py` business logic. Each script is wrapped in a `main()` function.
5. **Write tests** in `tests/integration/test_<skill>.bats` (bats for shell) or `tests/unit/test_<module>.py` (pytest for Python).
6. **No `install.sh` edit needed** — it discovers skills from the on-disk glob (`skills/*/SKILL.md`, excluding `_lib`/`__pycache__`/`cli`). Registration lives in `package.json::skills[]` + `skills/INSTALL.md` (see the ritual above).
7. **Update this doc** — add a row to the module map in [overview.md](overview.md) and link to the new SKILL.md in [skills-and-handoff.md](skills-and-handoff.md).
8. **Add an ADR** if the new skill introduces a structural change (new contract, new handoff file, new gate).

**Don't**:
- Don't edit frontmatter after first commit to "rebrand" — bump `version`.
- Don't add `depends_on` between skills — keep skills independent; coordination is via handoff files.
- Don't reach into another skill's `scripts/` — call the skill instead, or use `_lib/`.

## Adding a New Detector / Action (Loop Engine Plugin)

Detectors and actions are pluggable units in the Loop engine. **Built-ins** live in `_lib/loop/detectors.py` and `_lib/loop/actions.py`. **User-added plugins** are dropped into project-local directories:

- Detector plugins → `.rddf/detectors/`
- Action plugins → `.rddf/actions/`

`.rddf/` 的布局（有哪些条目、谁读谁写、是否入库）见 [rddf-layout.md](rddf-layout.md) —— 真源是 `_lib/core/rddf_layout.py`。

(These paths are defined in `_lib/core/defaults.py` as `DETECTOR_PLUGIN_DIR` and `ACTION_PLUGIN_DIR`. The old `_lib/plugins/` gate-plugin directory was removed with the retired gate registration layer per ADR-0068 D1.)

**Detector** — observes state, returns a signal (e.g. "tasks are stale", "config drifted").

```python
# _lib/loop/detectors/my_detector.py
from .base import Detector

class MyDetector(Detector):
    name = "my-detector"

    def detect(self, state) -> Signal:
        if state.get("foo") > 10:
            return Signal(level="warning", message="foo too high")
        return Signal(level="ok")
```

**Action** — performs a side-effect in response to a signal (e.g. "open issue", "send notification").

```python
# _lib/loop/actions/my_action.py
from .base import Action

class MyAction(Action):
    name = "my-action"

    def run(self, signal, state) -> Result:
        # do work
        return Result(ok=True, message="did the thing")
```

**Checklist**:

1. Subclass the appropriate base (`Detector` / `Action`).
2. Set a unique `name`.
3. Register in the plugin loader (`_lib/loop/plugin_loader.py`).
4. Add a unit test in `tests/unit/test_<name>.py` (TDD).
5. Document the signal contract (what level, what payload).

## Adding a New `rddf` CLI Subcommand

The CLI is a thin wrapper: each subcommand maps to one function in `_lib/cli/`. The available command modules are dispatched through `_lib/cli/__init__.py` and `_lib/cli/__main__.py`.

**Checklist**:

1. Add a new file `_lib/cli/<subcommand>_cmd.py` exposing `def main(argv: list[str]) -> int`, matching the existing `*_cmd.py` modules.
2. Register the subcommand in `_lib/cli/__init__.py` dispatch and expose it from `_lib/cli/__main__.py` when required.
3. Update the installed `rddf` entry point only if the command requires packaging or launcher changes; ordinary subcommands are routed by the existing CLI entry point.
4. Add a smoke test in `tests/integration/test_rddf_<subcommand>.bats`.
5. Update [overview.md](overview.md) module map.

**Don't**:
- Don't put business logic in the CLI layer — call into `_lib/`.

## Adding a New ADR

ADRs are immutable historical records. They are the most-leverage docs in the project because every other doc references them.

**Checklist**:

1. **Find the next number**: `ls docs/adr/ADR-*.md | sort | tail -1` — increment by 1 (e.g. `ADR-0026`).
2. **Copy `docs/adr/ADR-0000-template.md`** to `docs/adr/ADR-NNNN-<kebab-slug>.md`.
3. **Fill in**: Context, Decision, Status (set to `待定`), Consequences.
4. **Add a row** to `docs/adr/README.md` ADR list table (status = 待定).
5. **Reference it** from any other doc that should cite the decision.
6. **Commit** with message `docs(adr): propose ADR-NNNN <slug>`.
7. **After review**, edit status to `已采纳` or `已替代为 ADR-NNN` and update the row in `docs/adr/README.md`.

**Don't**:
- Don't renumber an existing ADR — links break across the whole repo.
- Don't edit an ADR's body to reflect new code — write a new ADR that supersedes it.

## Adding a New Handoff File

Rare; only when a new phase boundary emerges.

**Checklist**:

1. Define a JSON schema in `_lib/schemas/<name>_schema.json`.
2. Add a writer function in the phase that produces the handoff.
3. Add a reader + version-check in the phase that consumes it.
4. Add a migration entry if any existing data needs to be back-filled.
5. Document the schema in [skills-and-handoff.md](skills-and-handoff.md).
6. Add an ADR (per "Adding a New ADR" above).

## Adding a New Issue Report Trigger Point

The issue reporter (ADR-0027) listens for events from multiple trigger points. The five existing categories in `_lib/issue_reporter.py` cover the major cases (see ADR-0027 §1), but new ones can be wired in without modifying the reporter core.

**Checklist** for adding a new trigger category:

1. **Pick a category name** matching `^[a-z][a-z0-9-]*$` (kebab-case, e.g. `phase-crash`, `gate-failure`).
2. **Add a detection site** at the appropriate call point. The pattern is always:
   ```python
   from issue_reporter import detect_issue, write_issue_file, submit_issue_via_gh
   result = detect_issue("<your-category>", {"description": ..., "stack": [...]})
   file_path = write_issue_file(result, project_root=...)
   if not is_ci_environment():
       submit_issue_via_gh(file_path, "<your-category>", gh_repo="chisuhua/rdd-workflow")
   ```
3. **Register the category** in `config_schema.json::reporting.submit_categories` (add to default in `_lib/core/defaults.py`) so users can opt in/out per category.
4. **Never block the host flow** — wrap the submission in `try/except` and return a `SubmitResult` even on failure. The reporter is best-effort.
5. **Write a test** in `tests/unit/test_issue_reporter.py` that mocks `subprocess.run` and asserts the call site invokes the reporter with the correct category.
6. **Update ADR-0027 §1** table to document the new trigger.

**Don't**:

- Don't call `submit_issue_via_gh` from a non-main thread without serialization (race conditions on the local file).
- Don't hardcode `gh_repo="chisuhua/rdd-workflow"` — read from the change's `roadmap-meta.yaml` so fork users report to their own fork.
- Don't skip the `is_ci_environment()` guard — CI auto-submit pollutes the upstream issue tracker.

## Orchestrator 输出策略

`rddf orchestrate subprocess` 通过 `RDDF_ORCHESTRATOR_CAPTURE` env var 控制 stdout/stderr 处理模式。三种模式：

| 模式 | 调用方实时输出 | trace 文件 | 使用场景 |
|------|---------------|-----------|---------|
| `tee` (默认) | ✅ 透传 | ✅ 异步 tee | 正常 phase 运行 |
| `capture` | ❌ 隐藏 | ✅ 同步捕获 | 旧 dogfooding 报告 |
| `passthrough` | ✅ 透传 | ❌ 无 trace | 零开销逃生口 |

**tee 模式实现**：主 subprocess 通过 `Popen(stdout=sys.stdout, stderr=sys.stderr)` 继承父进程输出；同时启动专用 reader subprocess 重跑同一命令并用 `stdout=PIPE` 异步读取到 trace 文件。Reader 进程崩溃时主流程不受影响，trace 标记 `reader_died: true`。

**O_NONBLOCK 保护**：reader subprocess 的 PIPE 文件描述符通过 `fcntl.F_SETFL | O_NONBLOCK` 设置为非阻塞模式，防止子进程输出过快导致 PIPE buffer 溢出（100MB+ 场景）。

**trace 字段**：subprocess 事件新增 `stdout_capture_mode: tee|capture|passthrough` 与 `reader_died: bool` 字段，事后审计可见。

**env var 切换**：

```bash
# 默认 tee
rddf orchestrate subprocess bash -c 'echo hi'

# 强制旧 capture 模式
RDDF_ORCHESTRATOR_CAPTURE=capture rddf orchestrate subprocess bash -c 'echo hi'

# 零开销逃生口
RDDF_ORCHESTRATOR_CAPTURE=passthrough rddf orchestrate subprocess bash -c 'echo hi'
```

**trace 文件 rotate**：超过 `RDDF_ORCHESTRATOR_TRACE_MAX_BYTES`（默认 100MB）时，当前文件重命名为 `<trace>.1`，新 trace 文件从空开始。Windows 不支持 O_NONBLOCK，tee 模式在 Windows 上行为降级（可接受）。

## Cross-references

- Skills protocol: [skills-and-handoff.md](skills-and-handoff.md)
- Loop engine: [loop-engine.md](loop-engine.md) — for detector/action context.
- ADR index: `../adr/README.md`.
