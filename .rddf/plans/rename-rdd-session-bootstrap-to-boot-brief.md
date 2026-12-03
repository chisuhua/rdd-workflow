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
| `package.json` | 改（1 行 + 位置） | `skills[]` 条目改名并**保持字母序**（位置前移） |
| `skills/INSTALL.md` | 改（1 行 + 位置） | skill 表行改名 + 行位置前移 |
| `docs/architecture/overview.md` | 改（1 行 + 位置） | skill 表行改名 + 行位置前移 |
| `docs/architecture/multi-session.md` | 改（1 行） | 术语表 boot brief 行去掉「当前 skill 名 …」括注 |
| `README.md` | 改（1 行 + 位置） | 目录树条目改名 + 位置前移 |
| `docs/migration/`（新增一节） | 新 | 迁移说明（一行 sed + 「升级后重启进行中的 rdd 会话」） |
| `tests/integration/test_rdd_boot_brief_rename.bats` | 新 | 改名面存在性 + 引用面 + 字母序 + 安装布局（4 组断言） |
| `docs/adr/ADR-0064-session-layering-contract.md` | 改（**仅 Status/注记**） | 回填「改名已实施于 change-2」；**决策正文不动**（G-1） |

### Task 1: 先钉住改名面（测试先红）
- [ ] 测试：新增 `tests/integration/test_rdd_boot_brief_rename.bats` ——
  ① 目录面：`skills/rdd-boot-brief/` 存在且含 `SKILL.md` / `README.md` / `rdd-boot-brief.sh`（可执行）/
  `templates/profile.toml.example`；`skills/rdd-session-bootstrap/` **不存在**；
  ② 引用面：`package.json` / `skills/INSTALL.md` / `docs/architecture/overview.md` /
  `docs/architecture/multi-session.md` / 根 `README.md` 五处**无**旧名；
  ③ 字母序：`package.json::skills[]` 按字典序断言（改名后位置前移）；
  ④ 引擎脚本内无旧名自引用（`grep -c 'rdd-session-bootstrap' skills/rdd-boot-brief/rdd-boot-brief.sh` = 0）。
- [ ] 跑测试确认红（此时新目录不存在 ⇒ 失败）。

### Task 2: 目录与脚本改名（git mv 保历史）
- [ ] 实现：`git mv skills/rdd-session-bootstrap skills/rdd-boot-brief`；
  `git mv skills/rdd-boot-brief/rdd-session-bootstrap.sh skills/rdd-boot-brief/rdd-boot-brief.sh`（保留可执行位）；
  `SKILL.md` frontmatter `name:` 改 `rdd-boot-brief`。
- [ ] 跑 Task 1 的 ①（目录面）确认绿。

### Task 3: skill 内引用同步（4 处）
- [ ] 实现：`README.md` 标题与 3 处 `~/.agents/skills/rdd-session-bootstrap/…` → 新名；
  `templates/profile.toml.example` 的自引用路径 → 新名；
  引擎脚本内的自引用路径 → 新名（**逻辑不变**，只改路径字符串）。
- [ ] 跑 Task 1 的 ④ 确认绿。

### Task 4: 仓内清单与文档引用同步（5 处 + 位置）
- [ ] 实现：`package.json::skills[]` 条目改名并把行移到字母序位置；
  `skills/INSTALL.md` 表行改名 + 行位置前移；`docs/architecture/overview.md` 表行改名 + 位置前移；
  `docs/architecture/multi-session.md` 术语表行去掉「当前 skill 名 …；改名 …」括注；
  根 `README.md` 目录树条目改名 + 位置前移。
- [ ] 跑 Task 1 的 ② ③ 确认绿。

### Task 5: 安装布局（新名 symlink + 旧名 broken symlink 清理）
- [ ] 测试：在临时 HOME 下跑安装脚本 ⇒ `~/.agents/skills/rdd-boot-brief` symlink 存在且指向仓内新目录；
  预置一个指向旧目录的 `~/.agents/skills/rdd-session-bootstrap` symlink ⇒ 安装后该 broken symlink **不存在**。
- [ ] 实现：确认 `install.sh:127` 的 `ln -sf`（按目录迭代 ⇒ 自动覆盖新名）与 `install.sh:131-142` 的
  broken symlink 清理分支（目标不存在 ⇒ 被清理）**已满足**；若实测不满足，才改安装器（最小改动）。
- [ ] 跑该测试确认绿。

### Task 6: 迁移说明
- [ ] 实现：新增 `docs/migration/` 一节「`rdd-session-bootstrap` → `rdd-boot-brief`（skill 改名）」，
  含一行 sed 替换命令 + 「⚠ 升级后重启进行中的 rdd 会话」提示（文本草案见 design.md §5）。
- [ ] 跑该节的 grep 断言（存在 `sed -i` 行 + 存在「重启进行中的 rdd 会话」字样）。

### Task 7: 全量回归 + 遗留清扫
- [ ] 跑 `./test.sh --gates`；跑 `bash tests/scripts/report_regression.sh` ⇒ **新增失败 0**；
  跑 `python3 -m pytest tests/unit -q` 与 `tests/integration -q` ⇒ 全绿。
- [ ] 遗留清扫：全仓 `grep -rn 'rdd-session-bootstrap'` 的剩余命中**逐条分类**（须只剩历史记录：
  ADR 正文 / improvement / reviews / 迁移说明自身的示例），不得有「活代码/活文档仍指向旧名」。
- [ ] 护栏核对：G-1（ADR 决策正文未改）/ G-3（`skills/rddf-session/` 未动）/ G-6（`git diff --name-only` 无治理仓路径）。

### Task 8: ADR-0064 的 Status / V-10 回填
- [ ] 实现：`docs/adr/ADR-0064-session-layering-contract.md` 的 `Status` 与 V-10（改名项）注记
  回填「已实施于 change-2 `rename-rdd-session-bootstrap-to-boot-brief`」+ 实施证据指针
  （**只写状态与指针，不改决策内容**，G-1）。

## 偏离声明

- 本计划的 Task 5 采用「**先测后确认实现**」的写法：安装器的 symlink 创建与 broken 清理逻辑**预期已满足**
  （`install.sh` 按目录迭代 + 有 broken 清理分支），只有实测不满足才改安装器 ⇒ 避免为改名去动安装器。
- 「枚举面」以 design.md §2 的实测 grep 为准；**不引入** alias / 兼容层 / 迁移脚本（G-4）。
