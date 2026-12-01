"""Recover lost rejection diagnostics from local logs without making model calls.

Usage: python -m scripts.repair_video_rejections PROJECT_ID [--apply]
"""
import argparse
import json
from pathlib import Path

from app.config.settings import Settings
from app.model.providers.video_error import rejected_references, video_rejection_kind
from app.server.service.production_service import ProductionService
from app.storage.local_store import Storage
from app.utils.public_errors import public_error
from app.utils.diagnostics import DiagnosticError


def recover(service, project, log_path):
    events = []
    for line in Path(log_path).open():
        if "操作失败 {" not in line:
            continue
        try:
            event = json.loads(line.split("操作失败 ", 1)[1])
        except (ValueError, IndexError):
            continue
        if (event.get("project_id") == project.id and event.get("http_status") == 400
                and video_rejection_kind(event) == "input_image_rejected"):
            events.append(event)
    repaired = []
    for event in events:
        number, sid = event.get("episode_number"), event.get("shot_id")
        if not number or not sid:
            continue
        _, shot = service.recovery_shot(project, number, sid)
        remote = shot.remote
        if (shot.clip or remote.get("status") != "failed" or remote.get("submission_state") != "rejected"
                or remote.get("task_id") or remote.get("error", {}).get("kind") == "input_image_rejected"):
            continue
        content = shot.request.get("content", [])
        records = service.video_reference_records(project, shot)
        if len(content) != len(records) + 1 or any(c.get("type") != "image_url" for c in content[1:]):
            continue
        inputs = [{**service.reference_snapshot(aid, record, project, shot), "content_index": index}
                  for index, (aid, record) in enumerate(records, 1)]
        refs = rejected_references(event, inputs)
        if not refs:
            continue
        remote["reference_inputs"] = inputs
        remote["error"] = {"kind": "input_image_rejected", "code": event["error_code"], "http_status": 400,
                           "message": public_error(DiagnosticError("视频请求被拒绝", **event)),
                           "references": refs, "reference": refs[0]}
        spec = service.settings.models[remote.get("model_id") or shot.request["_model_id"]].model_copy(
            update={"model": shot.request["model"]})
        service.remember_video_reference_rejection(project, shot, spec)
        repaired.append({"job_id": event["error_id"], "episode": number, "shot": sid,
                         "references": refs})
    return repaired


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_id")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    service = ProductionService(Storage(args.data_dir / "studio.sqlite3"),
                                Settings(mode="mock", data_dir=args.data_dir))
    project = service.project(args.project_id)
    original = project.model_dump()
    repaired = recover(service, project, args.data_dir / "logs/app.log")
    print(json.dumps({"apply": args.apply, "repaired": repaired}, ensure_ascii=False))
    if args.apply and repaired:
        service.editable(project)
        backup = args.data_dir / "tmp" / f"video-rejection-{project.id}-before.json"
        backup.parent.mkdir(parents=True, exist_ok=True)
        if not backup.exists():
            backup.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")
        jobs = []
        for repair in repaired:
            job = service.storage.get("jobs", repair["job_id"])
            if job["status"] != "failed":
                raise ValueError("历史任务状态已改变，本次未保存")
            expected = job["revision"]
            job["revision"] += 1
            job["error"] = public_error("InputImageSensitiveContentDetected.PrivacyInformation")
            jobs.append(("jobs", job, expected))
        service.save(project, extra_writes=jobs)
        saved = service.project(project.id)
        assert saved.assets == project.assets and saved.ledger == project.ledger
        print("Saved diagnostics only; no generation, billing or task status changes.")


if __name__ == "__main__":
    main()
