"""AC4：两份 orchestrator_entry.sh 必须逐字节相同。

`_lib/orchestrator_entry.sh` 是源码布局的实现，`skills/_lib/orchestrator_entry.sh` 是同一份的副本
（`install.sh` 只把后者装到 `~/.agents/skills/_lib/` ⇒ 全局安装面用的是副本）。
两份各自维护 ⇒ 漂移只靠人的记忆 ⇒ 三个月后必然再漂（design D-2）。
"""
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CANONICAL = REPO / "_lib" / "orchestrator_entry.sh"
INSTALLED = REPO / "skills" / "_lib" / "orchestrator_entry.sh"


def test_orchestrator_entry_copies_are_byte_identical():
    assert CANONICAL.read_bytes() == INSTALLED.read_bytes(), (
        "两份 orchestrator_entry.sh 已漂移：改 _lib/ 那份后必须 cp 到 skills/_lib/（design D-2）"
    )
