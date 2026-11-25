# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""检查直接导入与稳定的 PyPI 版本，不修改环境。

Inspect direct imports and stable PyPI releases without changing the environment.
"""
import ast
import importlib.metadata
import json
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

from packaging.version import Version

ROOT = Path(__file__).resolve().parents[1]


def imports():
    modules = {}
    for folder in ("app", "scripts"):
        for path in (ROOT / folder).rglob("*.py"):
            if "__pycache__" in path.parts or path == Path(__file__).resolve():
                continue
            for node in ast.walk(ast.parse(path.read_text())):
                names = ([item.name for item in node.names] if isinstance(node, ast.Import)
                         else [node.module] if isinstance(node, ast.ImportFrom) and not node.level else [])
                for name in names:
                    if name:
                        root = name.split(".")[0]
                        if root not in sys.stdlib_module_names and root not in {"app", "scripts"}:
                            modules.setdefault(root, set()).add(str(path.relative_to(ROOT)))
    distributions = importlib.metadata.packages_distributions()
    return {module: {"distributions": distributions.get(module, []), "files": sorted(paths)}
            for module, paths in sorted(modules.items())}


def release(name):
    with urlopen(f"https://pypi.org/pypi/{name}/json", timeout=30) as response:
        data = json.load(response)
    stable = sorted((Version(version), version) for version, files in data["releases"].items()
                    if not Version(version).is_prerelease and not Version(version).is_devrelease
                    and files and any(not item.get("yanked") for item in files))
    version = stable[-1][1]
    with urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=30) as response:
        selected = json.load(response)
    return {"name": name, "latest_stable": version,
            "python": selected["info"]["requires_python"],
            "requirements": selected["info"]["requires_dist"],
            "uploaded": selected["urls"][0]["upload_time_iso_8601"] if selected["urls"] else None}


def main():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    if "--releases" in sys.argv:
        from packaging.requirements import Requirement
        specs = [*project["dependencies"],
                 *(spec for group in project["optional-dependencies"].values() for spec in group),
                 "langchain-core", "langgraph-checkpoint", "langgraph-prebuilt", "aiosqlite", "openai",
                 "requests", "tenacity", "setuptools"]
        names = sorted({Requirement(spec).name for spec in specs})
        with ThreadPoolExecutor(max_workers=8) as pool:
            print(json.dumps(list(pool.map(release, names)), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(imports(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
