# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""买家源码交付及离线来源比对；只修改交付副本，不改变运行逻辑。

Buyer source delivery and offline provenance comparison; modify delivery copies only without
changing runtime logic.
"""
import argparse
import hashlib
import hmac
import io
import json
import os
from pathlib import Path
import re
import secrets
import tarfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = ("LICENSE", "LICENSE.commercial.md", "THIRD_PARTY_NOTICES.md", "README.md", "README.zh.md",
              "LICENSE.commercial.en.md", "THIRD_PARTY_NOTICES.en.md",
              "CONTRIBUTING.md", "CONTRIBUTING.en.md", "CLA.md", "CLA.zh.md",
              "AUTHORS.md", "AUTHORS.en.md", "pyproject.toml",
              "uv.lock", "requirements.lock", "requirements-extras.lock", ".env.example",
              "Dockerfile", "compose.yaml", "nginx.conf", "run.py", ".gitignore", ".gitleaks.toml", ".dockerignore",
              "poetry.toml")
FOLDERS = ("app", "bin", "config", "docs", "examples", "frontend", "scripts", "sql", ".githooks", ".github")
EXCLUDED = {"node_modules", "__pycache__", ".git", ".venv", "data", "dist", "build"}
MARKERS = {"app/server/bootstrap.py": "#", "app/domain/__init__.py": "#",
           "frontend/src/api/client.js": "//"}
TAG = re.compile(rb"TR-SOURCE-[0-9a-f]{32}-[0-9a-f]{24}")
PROJECT_LICENSE = b"AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial"
MAX_FILE = 32 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def digest(body):
    return hashlib.sha256(body).hexdigest()


def signature(secret, value):
    return hmac.new(secret, encode(value), hashlib.sha256).hexdigest()


def private_write(path, body):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as output:
        output.write(body)


def key(registry, create=False):
    path = registry / "secret.key"
    if create and not path.exists():
        if any(registry.glob("*.json")):
            raise ValueError("交付台账已有记录但缺少密钥，请恢复备份，不能生成替代密钥")
        try:
            private_write(path, secrets.token_bytes(32))
        except FileExistsError:
            pass
    secret = path.read_bytes()
    if len(secret) != 32:
        raise ValueError("交付密钥长度无效")
    return secret


def source_files(root, excluded_paths=()):
    for name in ROOT_FILES:
        path = root / name
        if path.is_file():
            if not any(path.resolve().is_relative_to(excluded) for excluded in excluded_paths):
                yield name, path
    for folder in FOLDERS:
        for path in sorted((root / folder).rglob("*")):
            relative = path.relative_to(root)
            if EXCLUDED.intersection(relative.parts) or path.name.startswith(".env") or path.suffix in {".pyc", ".log"}:
                continue
            if path.is_symlink():
                raise ValueError(f"交付不支持符号链接：{relative}")
            if path.is_file():
                if not any(path.resolve().is_relative_to(excluded) for excluded in excluded_paths):
                    yield relative.as_posix(), path


def pack(root, output, registry, buyer_id, licensee, licensor, order_id):
    secret = key(registry, create=True)
    delivery_id = secrets.token_hex(16)
    created_at = datetime.now(timezone.utc).isoformat()
    tags = {name: f"TR-SOURCE-{delivery_id}-" + hmac.new(
        secret, (delivery_id + ":" + name).encode(), hashlib.sha256).hexdigest()[:24]
            for name in MARKERS}
    bodies = {}
    total = 0
    for name, path in source_files(root, (output.resolve(), registry.resolve())):
        if path.is_symlink() or path.stat().st_size > MAX_FILE:
            raise ValueError(f"交付文件过大或为符号链接：{name}")
        body = path.read_bytes()
        if name in tags:
            declarations = re.findall(
                rb"(?m)^(?:# |// | \* )SPDX-License-Identifier:\s*([^\r\n]+)", body)
            if b"Licensed under" in body or any(value.strip() != PROJECT_LICENSE for value in declarations):
                raise ValueError(f"不能在上游声明文件中添加标识：{name}")
            body += f"\n{MARKERS[name]} Delivery provenance: {tags[name]}\n".encode()
        bodies[name] = body
        total += len(body)
        if total > MAX_TOTAL:
            raise ValueError("源码交付超过大小上限")
    if not all(name in bodies for name in (*MARKERS, "LICENSE", "LICENSE.commercial.md", "THIRD_PARTY_NOTICES.md")):
        raise ValueError("源码或许可文件缺失")
    certificate = {"schema": 1, "delivery_id": delivery_id, "created_at": created_at,
                   "licensor": licensor, "licensee": licensee, "order_id": order_id,
                   "license": "LICENSE.commercial.md", "public_license": "LICENSE",
                   "acceptance": "需另行保存双方签署或明确接受记录；不限制独立取得的 AGPL 权利"}
    bodies["LICENSE_CERTIFICATE.json"] = encode(certificate) + b"\n"
    hashes = {name: digest(body) for name, body in sorted(bodies.items())}
    bodies["DELIVERY_MANIFEST.json"] = encode({"schema": 1, "delivery_id": delivery_id,
                                               "sha256": hashes}) + b"\n"
    output.mkdir(parents=True, exist_ok=True)
    archive = output / f"thinkreel-source-{delivery_id}.tar.gz"
    record_path = registry / f"{delivery_id}.json"
    created = False
    try:
        with archive.open("xb") as file:
            created = True
            os.chmod(archive, 0o600)
            with tarfile.open(fileobj=file, mode="w:gz") as bundle:
                for name, body in sorted(bodies.items()):
                    member = tarfile.TarInfo("ThinkReel/" + name)
                    member.size, member.mode, member.mtime = len(body), 0o644, 0
                    bundle.addfile(member, io.BytesIO(body))
        record = {"schema": 1, "buyer_id": buyer_id, **certificate,
                  "tags": tags, "sha256": hashes,
                  "archive_sha256": digest(archive.read_bytes()),
                  "manifest_sha256": digest(bodies["DELIVERY_MANIFEST.json"])}
        private_write(record_path, encode({**record, "hmac_sha256": signature(secret, record)}) + b"\n")
    except BaseException:
        if created:
            archive.unlink(missing_ok=True)
        raise
    return {"archive": str(archive), "delivery_id": delivery_id, "record": str(record_path),
            "archive_sha256": record["archive_sha256"]}


def evidence_files(path):
    """不执行疑似源码、不解压到磁盘、不跟随符号链接。

    Do not execute suspect source, extract archives to disk or follow symbolic links.
    """
    if path.is_dir():
        for candidate in sorted(path.rglob("*")):
            if candidate.is_symlink() or EXCLUDED.intersection(candidate.relative_to(path).parts):
                continue
            if candidate.is_file():
                if candidate.stat().st_size > MAX_FILE:
                    raise ValueError("待比对文件超过大小上限")
                yield candidate.relative_to(path).as_posix(), candidate.read_bytes()
    else:
        with tarfile.open(path, "r:*") as archive:
            for member in archive:
                if member.isdir():
                    continue
                if not member.isfile() or member.size > MAX_FILE:
                    raise ValueError("待比对归档含链接、特殊文件或超大文件")
                with archive.extractfile(member) as file:
                    yield member.name, file.read()


def trace(path, registry):
    secret = key(registry)
    records = []
    for record_path in sorted(registry.glob("*.json")):
        record = json.loads(record_path.read_bytes())
        if not isinstance(record, dict):
            raise ValueError(f"交付台账格式无效：{record_path.name}")
        mac = record.pop("hmac_sha256", "")
        if not hmac.compare_digest(mac, signature(secret, record)):
            raise ValueError(f"交付台账校验失败：{record_path.name}")
        records.append(record)
    found, hashes, total = set(), set(), 0
    for _, body in evidence_files(path):
        total += len(body)
        if total > MAX_TOTAL:
            raise ValueError("待比对内容超过总大小上限")
        found.update(match.decode() for match in TAG.findall(body))
        hashes.add(digest(body))
    matches = []
    for record in records:
        matched_tags = {name: tag for name, tag in record["tags"].items() if tag in found}
        if matched_tags:
            matches.append({"delivery_id": record["delivery_id"], "buyer_id": record["buyer_id"],
                            "order_id": record["order_id"], "markers": list(matched_tags),
                            "unchanged_files": sum(value in hashes for value in record["sha256"].values())})
    return {"matches": matches, "notice": "标识匹配仅辅助判断交付来源，不能单独证明买家转售；未匹配也不能排除标识被删除。"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=ROOT / "data/licensing")
    sub = parser.add_subparsers(dest="command", required=True)
    delivery = sub.add_parser("pack", help="生成源码交付包及本地台账")
    for name in ("buyer-id", "licensee", "licensor", "order-id"):
        delivery.add_argument("--" + name, required=True)
    delivery.add_argument("--output", type=Path, default=ROOT / "dist/source")
    inspect = sub.add_parser("trace", help="离线比对目录或 tar 归档，不执行源码")
    inspect.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "pack":
            values = [args.buyer_id, args.licensee, args.licensor, args.order_id]
            if any(not v.strip() or len(v) > 240 or any(ord(c) < 32 for c in v) for v in values):
                raise ValueError("身份与订单字段须为 1–240 个字符，不能含控制字符")
            result = pack(ROOT, args.output.resolve(), args.registry.resolve(), *[v.strip() for v in values])
        else:
            result = trace(args.path.resolve(), args.registry.resolve())
    except (OSError, ValueError, tarfile.TarError) as error:
        parser.exit(1, f"交付工具失败：{error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
