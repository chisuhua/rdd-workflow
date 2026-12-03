# rename-rdd-session-bootstrap-to-boot-brief Implementation Plan

**Goal:** 把 skill `rdd-session-bootstrap` 改名为 `rdd-boot-brief`（ADR-0064 决策：PoC 窗口内最后一次低成本 breaking）——
目录 / 引擎脚本 / `SKILL.md` 的 `name:` 三者改名，仓内 5 处清单与文档引用同步，安装布局（新名 symlink 存在、旧名 broken symlink 被安装器清理），
并给出迁移说明（一行 sed + 「升级后重启进行中的 rdd 会话」）。

**Architecture:** 纯改名 + 引用同步，**零行为变更**（引擎脚本逻辑不动，见 design.md G-2）。
不引入 alias / 兼容层（安装器无 alias 机制 ⇒ breaking 是有意的，见 G-4）。
不新增 capability delta（本 proposal 携带的 delta 载体正文与活规范逐字节相同 ⇒ 应用为 no-op，见 G-5）。

**交付边界:** 本 change **只交付 AC-11**（改名 + 安装布局 + 迁移说明）。
源 improvement 的其余 12 条 AC（AC-1~AC-10 / AC-12 / AC-13）由 change-1
`align-rddf-session-delegate-identity` 交付（归档 `60752bd6`）⇒ 共享口径下的归属见
`openspec/changes/rename-rdd-session-bootstrap-to-boot-brief/design.md` §1。

## File Structure

| File | 类型 | Responsibility |
|---|---|---|
| `skills/rdd-session-bootstrap/` → `skills/rdd-boot-brief/` | 改名（4 文件 + `templates/`） | skill 本体；`git mv` 保历史 |
| `skills/rdd-boot-brief/rdd-session-bootstrap.sh` → `rdd-boot-brief.sh` | 改名 | 引擎脚本，**逻辑零变化**，只改自引用路径 |
| `skills/rdd-boot-brief/SKILL.md` | 改（1 行） | frontmatter `name: rdd-boot-brief`（skill 名 = 目录名） |
| `skills/rdd-boot-brief/README.md` | 改（4 处） | 标题 + 3 处 `~/.agents/skills/…` 路径 |
| `skills/rdd-boot-brief/templates/profile.toml.example` | 改（1 处） | 自引用 `skills/rdd-boot-brief/SKILL.md §Architecture` |
| `package.json` | 改（1 行 + 位置） | `skills[]` 条目改名并**保持字母序**（位置前移到 `rdd-arch` 之后）——**全仓唯一按字母序排的清单** |
| `skills/INSTALL.md` | 改（1 行） | skill 表行改名（表按阶段分组 ⇒ 位置不动） |
| `docs/architecture/overview.md` | 改（1 行） | skill 表行改名（表按阶段分组 ⇒ 位置不动） |
| `docs/architecture/multi-session.md` | 改（1 行） | 术语表 boot brief 行去掉「当前 skill 名 …」括注 |
| `README.md` | 改（1 行） | 目录树条目改名（树是策展列表 ⇒ 位置不动） |
| `docs/migration/`（新增一节） | 新 | 迁移说明（一行 sed + 「升级后重启进行中的 rdd 会话」） |
| `tests/integration/test_rdd_boot_brief_rename.bats` | 新 | 改名面存在性 + 引用面 + 字母序 + 安装布局（4 组断言） |
| `docs/adr/ADR-0064-session-layering-contract.md` | 改（**仅 Status/注记**） | 回填「改名已实施于 change-2」；**决策正文不动**（G-1） |

### Task 1: 先钉住改名面（测试先红）
- [x] 测试：新增 `tests/integration/test_rdd_boot_brief_rename.bats` ——
  ① 目录面：`skills/rdd-boot-brief/` 存在且含 `SKILL.md` / `README.md` / `rdd-boot-brief.sh`（可执行）/
  `templates/profile.toml.example`；`skills/rdd-session-bootstrap/` **不存在**；
  ② 引用面：`package.json` / `skills/INSTALL.md` / `docs/architecture/overview.md` /
  `docs/architecture/multi-session.md` / 根 `README.md` 五处**无**旧名；
  ③ 字母序：`package.json::skills[]` 按字典序断言（改名后位置前移）；
  ④ 引擎脚本内无旧名自引用（`grep -c 'rdd-session-bootstrap' skills/rdd-boot-brief/rdd-boot-brief.sh` = 0）。
- [x] 跑测试确认红（此时新目录不存在 ⇒ 失败）。

### Task 2: 目录与脚本改名（git mv 保历史）
- [x] 实现：`git mv skills/rdd-session-bootstrap skills/rdd-boot-brief`；
  `git mv skills/rdd-boot-brief/rdd-session-bootstrap.sh skills/rdd-boot-brief/rdd-boot-brief.sh`（保留可执行位）；
  `SKILL.md` frontmatter `name:` 改 `rdd-boot-brief`。
- [x] 跑 Task 1 的 ①（目录面）确认绿。

### Task 3: skill 内引用同步（4 处）
- [x] 实现：`README.md` 标题与 3 处 `~/.agents/skills/rdd-session-bootstrap/…` → 新名；
  `templates/profile.toml.example` 的自引用路径 → 新名；
  引擎脚本内的自引用路径 → 新名（**逻辑不变**，只改路径字符串）。
- [x] 跑 Task 1 的 ④ 确认绿。

### Task 4: 仓内清单与文档引用同步（5 处 + 位置）
- [x] 实现：`package.json::skills[]` 条目改名并把行移到字母序位置（**唯一按字母序排的清单**）；
  `skills/INSTALL.md` 表行改名（**位置不动**：该表按阶段分组）；`docs/architecture/overview.md`
  表行改名（**位置不动**：同上）；`docs/architecture/multi-session.md` 术语表行去掉
  「当前 skill 名 …；改名 …」括注；根 `README.md` 目录树条目改名（**位置不动**：树是策展列表）。
- [x] 跑 Task 1 的 ② ③ 确认绿。

### Task 5: 安装布局（新名 symlink + 旧名 broken symlink 清理）
- [x] 测试：在临时 HOME 下跑安装脚本 ⇒ `~/.agents/skills/rdd-boot-brief` symlink 存在且指向仓内新目录；
  预置一个指向旧目录的 `~/.agents/skills/rdd-session-bootstrap` symlink ⇒ 安装后该 broken symlink **不存在**。
- [x] 实现：确认 `install.sh:127` 的 `ln -sf`（按目录迭代 ⇒ 自动覆盖新名）与 `install.sh:131-142` 的
  broken symlink 清理分支（目标不存在 ⇒ 被清理）**已满足**；若实测不满足，才改安装器（最小改动）。
- [x] 跑该测试确认绿。

### Task 6: 迁移说明
- [x] 实现：新增 `docs/migration/` 一节「`rdd-session-bootstrap` → `rdd-boot-brief`（skill 改名）」，
  含一行 sed 替换命令 + 「⚠ 升级后重启进行中的 rdd 会话」提示（文本草案见 design.md §5）。
- [x] 跑该节的 grep 断言（存在 `sed -i` 行 + 存在「重启进行中的 rdd 会话」字样）。

### Task 7: 全量回归 + 遗留清扫
- [x] 跑 `./test.sh --gates`；跑 `bash tests/scripts/report_regression.sh` ⇒ **新增失败 0**；
  跑 `python3 -m pytest tests/unit -q` 与 `tests/integration -q` ⇒ 全绿。
- [x] 遗留清扫：全仓 `grep -rn 'rdd-session-bootstrap'` 的剩余命中**逐条分类**（须只剩历史记录：
  ADR 正文 / improvement / reviews / 迁移说明自身的示例），不得有「活代码/活文档仍指向旧名」。
- [x] 护栏核对：G-1（ADR 决策正文未改）/ G-3（`skills/rddf-session/` 未动）/ G-6（`git diff --name-only` 无治理仓路径）。

### Task 8: ADR-0064 的 Status / V-10 回填
- [x] 实现：`docs/adr/ADR-0064-session-layering-contract.md` 的 `Status` 与 V-10（改名项）注记
  回填「已实施于 change-2 `rename-rdd-session-bootstrap-to-boot-brief`」+ 实施证据指针
  （**只写状态与指针，不改决策内容**，G-1）。

## 偏离声明

- 本计划的 Task 5 采用「**先测后确认实现**」的写法：安装器的 symlink 创建与 broken 清理逻辑**预期已满足**
  （`install.sh` 按目录迭代 + 有 broken 清理分支），只有实测不满足才改安装器 ⇒ 避免为改名去动安装器。
  **实测结论：安装器无需改动**（新名 symlink 建好、旧名 broken symlink 被清理，9/9 断言绿）。
- 「枚举面」以 design.md §2 的实测 grep 为准；**不引入** alias / 兼容层 / 迁移脚本（G-4）。

### 实施期的偏离与更正（逐条留痕）

| # | 偏离/更正 | 处置 |
|---|---|---|
| D-1 | **计划初稿把「位置前移」写到了 4 处清单上**（INSTALL.md / overview.md / README.md / package.json），实测只有 `package.json::skills[]` 是字母序，其余三处是**按阶段分组 / 策展列表** | 改**判据**（design.md M-6~M-10 与本计划 Task 4 的措辞已更正）⇒ 位置只动 package.json |
| D-2 | **ADR-0064 Decision 6 点名 6 处「活性引用」，本稿初稿只枚举了 4 处**（漏了布局清单的 backing pointer 与已完成 feature 的发现表） | 补齐（M-13/M-14）：backing pointer 更新；发现表的**路径指针**更新、**旧名记述保留并加注「当时的发现」**（改写发现 1/2 会让记录失真：旧名当时确实未登记）⇒ 与 ADR-0064「历史记录不追溯改写」同向 |
| D-3 | **本 change 的 bats 首版污染了机器环境**：跑 `install.sh --global` 时 `VIRTUAL_ENV` 生效 ⇒ `create_pth_file` 把 `.pth` 写进了**真实 venv 的 site-packages**（把 `/home/ubuntu/venv/.../rdd-workflow.pth` 改写成 worktree 路径）⇒ 连带打红 `test_global_install_external_project.bats`（「Python resolves _lib to global symlink target」） | 测试改为 `env -u VIRTUAL_ENV HOME=… `（`.pth` 落回 HOME 下的 usersite ⇒ 全沙箱）；**已把 venv 的 `.pth` 恢复为源码树路径**（原值）；该事故同时暴露「install.sh --global 不是天然沙箱的」这一事实（见下方挂点） |
| D-4 | ADR-0065 的 `Status` 与 `关联 change` 仍是「未实施 / backlog:」占位（**上一 change 归档时漏回填**） | 本 change 顺带回填（状态真值更正 + ADR 索引重新生成）⇒ 不留「已实施却写着未实施」的误导状态 |
| D-5 | 语料 golden snapshot 因源 improvement 的 `状态` 行变更而失配 | 同 PR 刷新（`tests/fixtures/refresh_proposals_corpus_snapshot.py`，342 份） |

### 遗留挂点（本 change 不做）

- `install.sh --global` **不是天然沙箱的**：`VIRTUAL_ENV` 生效时 `.pth` 写进真实 venv、`pip3 install --user` 打网络
  ⇒ 任何测试跑它都必须 `env -u VIRTUAL_ENV` + stub `pip3` + 临时 `HOME`（本 change 的测试已这么做）。
  该事实建议登记为独立改进项（给 `install.sh` 加 `--no-pth` / `--dry-run` 之类开关），本稿不扩范围。
