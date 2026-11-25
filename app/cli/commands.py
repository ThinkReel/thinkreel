# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

import argparse
import json
from pathlib import Path
from uuid import uuid4
from app.server.request.production_request import Brief

import httpx


def main():
    parser = argparse.ArgumentParser(description="ThinkReel 视频制作 CLI")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--token", default="")
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create")
    create.add_argument("--brief", type=Path, required=True)
    submit = sub.add_parser("submit")
    submit.add_argument("project")
    submit.add_argument("--stage", required=True)
    submit.add_argument("--episodes", type=int, nargs="*", default=[])
    submit.add_argument("--key", default=None)
    status = sub.add_parser("status")
    status.add_argument("project")
    args = parser.parse_args()
    headers = {"Authorization": "Bearer " + args.token} if args.token else {}
    with httpx.Client(base_url=args.url, headers=headers, timeout=30) as client:
        if args.command == "create":
            result = client.post("/api/projects", json=Brief.model_validate_json(args.brief.read_text()).model_dump(by_alias=True))
        elif args.command == "submit":
            result = client.post(f"/api/projects/{args.project}/jobs",
                headers={"Idempotency-Key": args.key or uuid4().hex},
                json={"Stage": args.stage, "EpisodeNumbers": args.episodes})
        else:
            result = client.post(f"/api/projects/{args.project}")
        if result.is_error:
            parser.exit(1, result.text + "\n")
        print(json.dumps(result.json(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
