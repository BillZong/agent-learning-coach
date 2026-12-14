"""**迁移版本号的两边写法要对得上** ✓✓--**对不上就永远说「对不上」** ✗✗ ✗✗ ✓✓。

**它错过一次** ✗✗--**版本表里是整数（0、1、12）** ✗✗--**文件名里是四位补零
（0000、0001、0012）** ✗✗--**部署验收脚本把两边当字符串比** ✗✗--**于是永远说
「版本表与迁移文件对不上」** ✗✗--**而实际上两边一模一样** ✗✗ ✗✗ ✓✓。

**所以这段归一化要能单独验** ✓✓--**写在部署脚本里就没人能验它** ✗✗ ✓✓。
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
HELPER = REPO_ROOT / "scripts" / "migration_versions.sh"
MIGRATIONS = REPO_ROOT / "migrations"


def _run(snippet: str) -> str:
    """**跑一段 shell** ✓✓--**引到归一化那两函数** ✓✓。

    Args:
        snippet: 要跑的 shell 片段 ✓✓。

    Returns:
        标准输出 ✓✓。
    """
    bash = shutil.which("bash")
    if bash is None:  # pragma: no cover -- 极少见的机器
        pytest.skip("没有 bash")
    result = subprocess.run(
        [bash, "-c", f". {HELPER}\n{snippet}"],
        capture_output=True,
        text=True,
        check=True,
        cwd=REPO_ROOT,
    )
    return result.stdout


def test_the_helper_file_exists() -> None:
    """**归一化写在脚本里** ✓✓--**不是内联在部署脚本的命令行里** ✗✗ ✓✓。"""
    assert HELPER.is_file(), "归一化逻辑要有自己的文件，才能单独验"


def test_both_sides_come_out_the_same_way(tmp_path: Path) -> None:
    """**版本表与迁移文件用同一种写法** ✓✓--**整数与补零要归一到一处** ✗✗ ✓✓。

    **版本表里是整数** ✗✗--**文件名里是四位补零** ✗✗--**归一化之后两边一样**
    ✓✓--**否则部署验收永远红** ✗✗ ✗✗ ✓✓。
    """
    applied = _run("printf '0\\n1\\n2\\n10\\n11\\n12\\n' | pad_versions")

    assert applied == "0000\n0001\n0002\n0010\n0011\n0012\n"

    # **同样的版本，摊成迁移文件的样子** ✓✓--**两边要一样** ✗✗ ✓✓。
    probe = tmp_path / "migrations"
    probe.mkdir()
    for version in (0, 1, 2, 10, 11, 12):
        (probe / f"{version:04d}_probe.sql").write_text("SELECT 1;\n")

    files = _run(f"file_versions {probe}")

    assert applied == files


def test_the_migration_files_are_all_four_digits() -> None:
    """**迁移文件名是四位补零** ✓✓--**文件名是版本号的唯一来源** ✗✗ ✓✓。

    **版本号写错形状** ✗✗--**执行器会报错** ✗✗--**这里先看一眼** ✓✓ ✓✓。
    """
    versions = sorted(path.name[:4] for path in MIGRATIONS.glob("*.sql"))

    assert versions == sorted(f"{int(name[:4]):04d}" for name in versions)
    assert versions[0] == "0000"
