# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""安装固定版本 Gitleaks，并检查提交内容、工作树或提交历史。

Install a pinned Gitleaks version and check staged content, the working tree or commit history.
"""
import argparse
import hashlib
import io
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
VERSION = "8.30.1"
CHECKSUMS = {
    ("Darwin", "arm64"): "b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5",
    ("Darwin", "x64"): "dfe101a4db2255fc85120ac7f3d25e4342c3c20cf749f2c20a18081af1952709",
    ("Linux", "arm64"): "e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080",
    ("Linux", "x64"): "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb",
}
TOOL = ROOT / "data" / "tools" / "gitleaks" / VERSION / "gitleaks"
CONFIG = ROOT / ".gitleaks.toml"


def git(*args, data=None, allowed=(0,)):
    result = subprocess.run(["git", *args], cwd=ROOT, input=data, capture_output=True)
    if result.returncode not in allowed:
        # Git 错误可能包含任意路径或配置值。
        # Git errors can contain arbitrary path or configuration values.
        raise RuntimeError("Git 检查失败，请确认当前目录是有效仓库")
    return result.stdout


def install():
    arch = {"aarch64": "arm64", "x86_64": "x64", "AMD64": "x64"}.get(
        platform.machine(), platform.machine())
    system = platform.system()
    expected = CHECKSUMS.get((system, arch))
    if expected is None:
        raise RuntimeError("自动安装支持 macOS/Linux 的 ARM64 和 x64")
    if TOOL.exists():
        check_version()
        return
    asset = f"gitleaks_{VERSION}_{system.lower()}_{arch}.tar.gz"
    url = f"https://github.com/gitleaks/gitleaks/releases/download/v{VERSION}/{asset}"
    print(f"安装 Gitleaks {VERSION}（校验 SHA256）", flush=True)
    with urllib.request.urlopen(url, timeout=60) as response:
        archive = response.read()
    if hashlib.sha256(archive).hexdigest() != expected:
        raise RuntimeError("Gitleaks 下载校验失败")
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as bundle:
        member = bundle.getmember("gitleaks")
        if not member.isfile():
            raise RuntimeError("Gitleaks 归档缺少可执行文件")
        with bundle.extractfile(member) as source:
            executable = source.read()
    TOOL.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=TOOL.parent, delete=False) as output:
        temporary = Path(output.name)
        output.write(executable)
    try:
        temporary.chmod(0o755)
        temporary.replace(TOOL)
    finally:
        temporary.unlink(missing_ok=True)
    check_version()


def check_version():
    if not TOOL.is_file():
        raise RuntimeError("缺少 Gitleaks，请运行 bash bin/security.sh install")
    result = subprocess.run([str(TOOL), "version"], capture_output=True, text=True)
    if result.returncode or result.stdout.strip().removeprefix("v") != VERSION:
        raise RuntimeError("Gitleaks 版本不符，请删除 data/tools/gitleaks 下对应版本后重新安装")


def scan(*args):
    check_version()
    return subprocess.run(
        [str(TOOL), *args, "--config", str(CONFIG), "--redact=100",
         "--no-banner", "--verbose", "--ignore-gitleaks-allow"], cwd=ROOT).returncode


def check_paths(names):
    if not names:
        return 0
    ignored = git("check-ignore", "--no-index", "--stdin", "-z", data=names, allowed=(0, 1))
    if ignored:
        # 不要回显可能敏感的文件名。
        # Do not echo potentially sensitive filenames.
        print("提交保护检查失败：包含被 .gitignore 排除的环境、临时或测试文件。"
              "请从暂存区或版本控制中移除这些文件，保留本地副本。")
        return 1
    return 0


def staged():
    names = git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
    if not names:
        print("没有暂存的新增或修改文件")
        return 0
    if check_paths(names):
        return 1
    return scan("git", "--pre-commit", "--staged", str(ROOT))


def files():
    names = set(git("ls-files", "--cached", "--others", "--exclude-standard", "-z").split(b"\0"))
    temporary_root = ROOT / "data" / "tmp" / "security"
    temporary_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=temporary_root) as directory:
        snapshot = Path(directory)
        for name in sorted(names - {b""}):
            relative = Path(os.fsdecode(name))
            source = ROOT / relative
            if source.is_symlink():
                raise RuntimeError("工作树检查不支持符号链接，请单独审查其目标")
            if not source.is_file():
                continue
            target = snapshot / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        return scan("dir", str(snapshot))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("install", "install-hooks", "policy", "staged", "files", "history"))
    args = parser.parse_args()
    if args.command == "install":
        install()
        return 0
    if args.command == "install-hooks":
        configured = git("config", "--get", "core.hooksPath", allowed=(0, 1)).decode().strip()
        if configured and configured != ".githooks":
            raise RuntimeError("已有其他 core.hooksPath，请先将安全检查整合到现有钩子")
        install()
        (ROOT / ".githooks" / "pre-commit").chmod(0o755)
        git("config", "--local", "core.hooksPath", ".githooks")
        print("已启用提交保护：排除文件检查 + Gitleaks 暂存内容扫描")
        return 0
    if args.command == "staged":
        return staged()
    if args.command == "policy":
        return check_paths(git("ls-files", "-z"))
    if args.command == "files":
        return files()
    return scan("git", "--log-opts=--all", str(ROOT))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as error:
        print(str(error))
        raise SystemExit(2) from None
    except (OSError, ValueError, tarfile.TarError):
        # 不要打印可能包含凭证的任意异常消息。
        # Do not print arbitrary exception messages that may include credentials.
        print("安全检查未完成，请检查工具安装、版本、Git 配置或网络。"
              "安装命令：bash bin/security.sh install；重新启用钩子：bash bin/security.sh install-hooks。")
        raise SystemExit(2) from None
