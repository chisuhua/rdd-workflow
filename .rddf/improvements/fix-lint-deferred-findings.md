---
优先级: P2
来源: 实施「本地门镜像 CI」时实测（2026-11-19 ruff 0.17.5 vs 0.15.22）
阶段: v4
分类: core-impl
类型: debt
主题: 静态检查口径
状态: 已推迟（2026-12-14 复核：发现数随 ruff 版本漂移（当前 ruff 0.15.22 = 39，非 37）⇒ AC-1 的可复现清单须按版本重述；owner 见 pyproject.toml 的 DEFERRED 注释）
---

## 架构依据

- 本仓的 lint 门口径写在 `pyproject.toml` 的 `[tool.ruff.lint]`（2026-11-19 起显式 `select = ["E4","E7","E9","F"]`）。
- ruff 0.16+ 把 I/S/UP 加进了**默认**规则集 ⇒ `requirements.txt` 里的 `ruff>=0.1` 让 CI 每次装到新默认，
  于 2026-08-17 起 `ruff check skills/_lib/` 报 36 个 error（CI 的 Ruff step 一直红）。
  口径显式化（`select`）之后这批发现在**当前口径下不参与判定**，但它们是真实存在的代码问题，
  记在本仓的机读债务位（`.rddf/improvements/`）而不是烂在某个 PR 评论里。
- 分层事实（实测）：`skills/_lib/**` 绝大多数是 **identity-merge shim**（`sys.path.insert(...)` →
  `import _lib.x as _real` → `sys.modules[__name__] = _real`）；`skills/_lib/core/*.py` 三个文件全是
  0-def shim（真实实现是 `_lib/core/*.py`）⇒ **I001 在 shim 上自动重排 import 有破坏 shim 语义的风险**
  （`sys.path` / `sys.modules` 必须先于 import 生效）。

### 2026-12-14 复核：发现数随 ruff 版本漂移（原 AC-1 的「可复现」前提已失效）

原稿记录的清单（37 个）是在 **ruff 0.17.5** 下测的；本仓当前实际安装的是 **ruff 0.15.22**
（`python3 -m ruff --version`）⇒ 同一条命令的输出已不同：

| 命令 | 原稿（ruff 0.17.5） | 2026-12-14 实测（ruff 0.15.22） |
|---|---|---|
| `ruff check skills/_lib/ --select I,S,UP` | 37（I001 25 / S102 8 / S603 1 / UP035 1 / UP006 1 / UP007 1） | **39**（I001 **26** / S102 **9** / S603 1 / UP035 1 / UP006 1 / UP007 1；27 个可 `--fix`） |
| `ruff check _lib/`（当前口径 `select=["E4","E7","E9","F"]`） | 84（61 可 `--fix`，另 7 个 `--unsafe-fixes`） | **82**（59 可 `--fix`，另 7 个 `--unsafe-fixes`；F401 46 / E402 15 / F541 10 / F841 7 / F811 2 / E722 1 / E401 1） |

⇒ **「发现数」不是版本无关的不变量**。AC-1 若仍写死「37 个」将永远无法复现 ⇒ 必须
**钉住 ruff 版本**（`requirements.txt` 的 `ruff>=0.1` 改为版本下界 + 上界，或在 AC 里写明
「以 `python3 -m ruff --version` 的实测版本为准，记录该版本下的计数」），否则本稿重开时第一件事就是重新测数。

推迟本身**不变**：口径未变（`select` 未动）、CI 门仍绿、这些发现不参与判定。


## 范围

### In Scope

1. **I001（26 处）** —— import 排序。**不自动修**：identity-merge 的语句顺序是契约的一部分
   （`sys.path.insert` / `sys.modules[...]` 必须先于 import）。若要修，必须逐文件人工确认顺序，
   改完跑全量门（`tests/unit/test_p1_1_identity_merge.py` 是它的护栏）。
2. **S102（9 处）** —— `exec(compile(...))`。**这是 shim 机制本身**（把真身模块加载成 `__main__` 之外的
   名字）。两个选项：(a) 每处 `# noqa: S102` + 一行理由注释；(b) 抽一个共用 helper
   （如 `_exec_real_module()`）消掉 8 处重复。
3. **S603（1 处）** —— `subprocess` 调用未显式声明 `shell=False`（默认即是 False，属提示性规则）。
4. **UP035 / UP006（2 处，`skills/_lib/gh_repo_detect.py`）** —— `typing.Tuple` → `tuple`。
5. **UP007（1 处，`skills/_lib/iteration/__init__.py`）** —— `Union[str, Path]` → `str | Path`。
   ⚠ 该文件没有 `from __future__ import annotations`，模块级赋值 `PathLike = ...` 在 import 时求值
   ⇒ 需要 Python ≥ 3.10（本仓 target py311 ✓，但若要支持更老的运行时要改成字符串注解）。

### Out of Scope

- **不改 `[tool.ruff.lint] select`** —— 口径是「显式化的窄集」，收窄/放宽是另一件事、另一个提案。
- **不扩大 lint 覆盖面** —— `ruff check skills/_lib/` 只查 shim 层，真实实现层 `_lib/` 目前**不在任何 lint 门内**
  （`pyrightconfig.json` 的 `include` 含 `_lib`，但 pyright 不在 CI 里跑 ⇒ 另一处死配置）。
  同理 `mypy --strict skills/_lib/core/` 只看到 0-def shim ⇒ **mypy 门目前近乎空转**。
  这两条覆盖漏洞单独立项，不在本提案偷偷扩大 CI 范围。
- **覆盖漏洞的实测规模（2026-11-19 测量 / 2026-12-14 复测，供立项估时）**：
  - `python3 -m ruff check _lib/`（当前口径 `select = ["E4","E7","E9","F"]`）⇒ **84 errors**
    （其中 61 可 `--fix`，另 7 个要 `--unsafe-fixes`）—— 真实实现层从未被 lint 过，不是「几乎干净」。
    **2026-12-14 复测（ruff 0.15.22）= 82 errors**（59 可 `--fix`，另 7 个 `--unsafe-fixes`；
    F401 46 / E402 15 / F541 10 / F841 7 / F811 2 / E722 1 / E401 1）⇒ 结论（规模与「几乎干净」的定性）不变，
    但数字随 ruff 版本漂移 ⇒ 估时须以**复测值**为准。
  - `python3 -m mypy --strict _lib/core/` ⇒ **4 errors / 2 files**（`_lib/core/state_vector.py:21`
    引用 `skills._lib.core.lock` 的 `FileLock` / `LockTimeout`，而那一层是 0-def shim ⇒
    真实实现 `_lib/core/lock.py` 有这些符号，`skills/_lib/core/lock.py` 的合并 shim 没有）。
    ⇒ 这 4 个错误本身就是**shim 分层造成的假阳性**，扩覆盖前必须先决定「mypy 查哪一层」。
  - `pyrightconfig.json` 的 `include` 含 `_lib`，但 pyright 不在 CI 里跑 ⇒ 另一处死配置。
- **不改 `pyproject.toml` 里 `[[tool.mypy.overrides]] module = "_lib.core.*"`** —— 该 override 指向的是
  真实实现 `_lib/core/*`，而 CI 的 mypy 命令查的是 `skills/_lib/core/` ⇒ override 与被查路径对不上；
  是死配置还是有意为之需要单独判断（连带 `pyrightconfig.json` 里 `skills/guide-arch` / `skills/guide-plan`
  两个已随 v4 改名、不存在的目录）。

## 关键场景

- **GIVEN** `ruff check skills/_lib/ --select I,S,UP` 报 39 个发现（ruff 0.15.22 实测值；发现数随 ruff 版本漂移），
  **WHEN** 有人用 `ruff --fix` 批量修，
  **THEN** identity-merge shim 的 import 顺序可能被改坏 ⇒ `skills._lib.X` 与 `_lib.X` 不再是同一个对象
  ⇒ `tests/unit/test_p1_1_identity_merge.py` 必须变红（这是本提案要求**逐文件人工确认**的原因）。

## 技术约束

- MUST NOT 用 `ruff --fix` 批量处理 shim 层的 I001；MUST 逐文件确认 import 顺序。
- MUST 修完之后跑全量门（`./test.sh --full --regression`），不能只看 ruff 变绿。
- MAY 为 S102 采用 per-file-ignores 或共用 helper，二选一，但必须**写明理由**（不得静默关闭规则）。
- MUST NOT 通过放宽 `select` 来「清掉」这批发现（那是把债藏起来，不是还债）。

## 验收标准

1. **可复现的清单（版本锚定）**：**先钉版本**（在 AC-1 的记录里写明 `python3 -m ruff --version` 的实测值；
   `requirements.txt` 的 `ruff>=0.1` 是否收紧由本稿决定，至少要求「记录版本 + 该版本下的计数」），
   再记录该版本下的逐规则计数与文件清单。当前基线（**ruff 0.15.22**，2026-12-14 实测）：
   **39** 个（I001 **26** / S102 **9** / S603 1 / UP035 1 / UP006 1 / UP007 1；27 个可 `--fix`），
   复现命令 `ruff check skills/_lib/ --select I,S,UP --output-format concise`。
   ⚠ 计数**不是**版本无关的不变量（ruff 0.17.5 下为 37）⇒ 判据是「该版本下计数一致」，不是「计数 == 某个写死的数」。
2. **处置完备**：该版本下**全部**发现每个都有明确处置（修 / 逐条 `# noqa` + 理由 / 记为正当豁免），
   不允许「沉默消失」。
3. **回归**：处置完成后 `ruff check skills/_lib/`（当前口径）仍绿，且
   `./test.sh --full --regression` ⇒ 未评估 0 / 新增失败 0 / ALL PASSED。
4. **口径不变**：`pyproject.toml` 的 `select` 不因本提案而变宽或变窄。
