#!/usr/bin/env bats
# tests/integration/test_rdd_boot_brief_rename.bats
# ADR-0064 决策「`rdd-session-bootstrap` → `rdd-boot-brief`（PoC 窗口内改名）」的改名面守卫。
#
# 判据形态（与 change `rename-rdd-session-bootstrap-to-boot-brief` 的 design.md §2 一一对应）：
#   ① 目录面：新目录与新脚本存在、旧目录不存在
#   ② 引用面：仓内 5 处清单/文档不再指向旧名
#   ③ 字母序：package.json::skills[] 保持字典序（改名后位置前移）
#   ④ 脚本自引用：引擎脚本内无旧名
#   ⑤ 安装布局：新名 symlink 存在 + 旧名 broken symlink 被安装器清理
#
# ⚠ ⑤ 用「临时 HOME + stub pip3」跑真实的 install.sh --global：
#   安装器的全部写入都在 $HOME 下（AGENTS_DIR / .local/bin / usersite）⇒ 沙箱安全；
#   pip3 被 stub 掉（不打网络、不碰真实 site-packages）。

load ../test_helper

setup() {
    TMP="$(mktemp -d)"
    export TMP
    mkdir -p "$TMP/home/.agents/skills" "$TMP/home/bin"
    # stub pip3：全局安装会调 pip3 install --user（打网络）⇒ 替换成 no-op
    printf '#!/usr/bin/env bash\nexit 0\n' > "$TMP/home/bin/pip3"
    chmod +x "$TMP/home/bin/pip3"
}

teardown() {
    rm -rf "$TMP"
}

# ── ① 目录面 ────────────────────────────────────────────────────────
@test "rename: 新 skill 目录与新引擎脚本存在，旧目录不存在" {
    [ -d "$REPO_ROOT/skills/rdd-boot-brief" ]
    [ -f "$REPO_ROOT/skills/rdd-boot-brief/SKILL.md" ]
    [ -f "$REPO_ROOT/skills/rdd-boot-brief/README.md" ]
    [ -f "$REPO_ROOT/skills/rdd-boot-brief/templates/profile.toml.example" ]
    [ -f "$REPO_ROOT/skills/rdd-boot-brief/rdd-boot-brief.sh" ]
    [ -x "$REPO_ROOT/skills/rdd-boot-brief/rdd-boot-brief.sh" ]
    [ ! -d "$REPO_ROOT/skills/rdd-session-bootstrap" ]
}

@test "rename: SKILL.md 的 name 与目录名一致" {
    run grep -c '^name: rdd-boot-brief$' "$REPO_ROOT/skills/rdd-boot-brief/SKILL.md"
    [ "$status" -eq 0 ]
    [ "$output" -ge 1 ]
}

# ── ② 引用面 ────────────────────────────────────────────────────────
@test "rename: 仓内清单与文档不再指向旧名" {
    for f in package.json skills/INSTALL.md docs/architecture/overview.md \
             docs/architecture/multi-session.md README.md; do
        run grep -c 'rdd-session-bootstrap' "$REPO_ROOT/$f"
        [ "$output" = "0" ] || {
            echo "旧名仍存在于 $f"
            false
        }
    done
}

@test "rename: skill 自身文件不再指向旧名" {
    for f in SKILL.md README.md templates/profile.toml.example rdd-boot-brief.sh; do
        run grep -c 'rdd-session-bootstrap' "$REPO_ROOT/skills/rdd-boot-brief/$f"
        [ "$output" = "0" ] || {
            echo "旧名仍存在于 skills/rdd-boot-brief/$f"
            false
        }
    done
}

# ── ③ 字母序 ────────────────────────────────────────────────────────
@test "rename: package.json 的 skills[] 保持字典序" {
    run python3 -c '
import json, sys
skills = json.load(open(sys.argv[1], encoding="utf-8"))["skills"]
print("sorted" if skills == sorted(skills) else "unsorted")
' "$REPO_ROOT/package.json"
    [ "$output" = "sorted" ]
}

@test "rename: package.json 的 skills[] 含新名且不含旧名" {
    run python3 -c '
import json, sys
skills = json.load(open(sys.argv[1], encoding="utf-8"))["skills"]
print("ok" if "rdd-boot-brief" in skills and "rdd-session-bootstrap" not in skills else "bad")
' "$REPO_ROOT/package.json"
    [ "$output" = "ok" ]
}

# ── ④ 脚本自引用（逻辑零变化 ⇒ 脚本里不得残留旧名路径）──────────────
@test "rename: 引擎脚本内无旧名自引用" {
    run grep -c 'rdd-session-bootstrap' "$REPO_ROOT/skills/rdd-boot-brief/rdd-boot-brief.sh"
    [ "$output" = "0" ]
}

# ── ④b 迁移说明（AC-11 明列项）────────────────────────────────────────
@test "rename: docs/migration/ 有改名迁移说明（含一行 sed + 重启提示）" {
    run grep -c 'rdd-session-bootstrap' "$REPO_ROOT/docs/migration/v3-to-v4.md"
    [ "$output" -ge 1 ]        # 旧名必须出现在迁移说明里（否则用户无从替换）
    run grep -cE "sed -i 's/rdd-session-bootstrap/rdd-boot-brief/g'" \
        "$REPO_ROOT/docs/migration/v3-to-v4.md"
    [ "$output" -ge 1 ]        # 一行 sed 替换
    run grep -c '重启进行中的 rdd 会话' "$REPO_ROOT/docs/migration/v3-to-v4.md"
    [ "$output" -ge 1 ]        # 升级后重启提示
}

# ── ⑤ 安装布局 ──────────────────────────────────────────────────────
@test "rename: 全局安装后新名 symlink 存在、旧名 broken symlink 被清理" {
    # 预置一个指向旧目录的 symlink（升级前留下的）⇒ 其目标在改名后不存在 ⇒ broken
    ln -sf "$REPO_ROOT/skills/rdd-session-bootstrap" "$TMP/home/.agents/skills/rdd-session-bootstrap"
    [ -L "$TMP/home/.agents/skills/rdd-session-bootstrap" ]
    [ ! -e "$TMP/home/.agents/skills/rdd-session-bootstrap" ]   # 已是 broken

    # ⚠ 必须 unset VIRTUAL_ENV：install.sh 的 create_pth_file 在 VIRTUAL_ENV 生效时
    # 写 **venv 的** site-packages（不是 HOME 下的 usersite）⇒ 会污染真实环境
    # （本测试首版就踩了这个：venv 的 rdd-workflow.pth 被改写成 worktree 路径）。
    run env -u VIRTUAL_ENV HOME="$TMP/home" PATH="$TMP/home/bin:$PATH" \
        bash "$REPO_ROOT/install.sh" --global
    [ "$status" -eq 0 ]

    # 新名 symlink 存在且指向仓内新目录
    [ -L "$TMP/home/.agents/skills/rdd-boot-brief" ]
    run readlink -f "$TMP/home/.agents/skills/rdd-boot-brief"
    [[ "$output" == *"/skills/rdd-boot-brief" ]]

    # 旧名 broken symlink 被安装器清理
    [ ! -e "$TMP/home/.agents/skills/rdd-session-bootstrap" ]
    [ ! -L "$TMP/home/.agents/skills/rdd-session-bootstrap" ]
}
