# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Conservative eligibility for Ark's documented original-output portrait route."""
from datetime import datetime, timezone, timedelta
import hashlib
import os
from urllib.parse import urlparse, parse_qs


def account_signature(spec):
    key = os.getenv(spec.key_env, "")
    return hashlib.sha256(key.encode()).hexdigest() if key else ""


def portrait_image_model(spec):
    return (spec.provider == "seedream"
            and spec.model_version.startswith(("doubao-seedream-5-0-flash-", "doubao-seedream-5-0-pro-"))
            and urlparse(spec.base_url).hostname == "ark.cn-beijing.volces.com")


def original_image_provenance(spec, references):
    return {"provider": spec.provider, "version": spec.model_version,
            "account_signature": account_signature(spec),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "text_to_image": not bool(references), "portrait_model": portrait_image_model(spec)}


def trusted_portrait_output(record, video_spec):
    provenance = record.get("provenance") or {}
    if (video_spec.provider != "seedance"
            or urlparse(video_spec.base_url).hostname != "ark.cn-beijing.volces.com"
            or not provenance.get("portrait_model") or not provenance.get("text_to_image")
            or not provenance.get("account_signature")
            or provenance["account_signature"] != account_signature(video_spec)
            or not record.get("url", "").startswith("https://") or record.get("imported")
            or provenance.get("original_url") != record.get("url")
            or not provenance.get("original_sha256")
            or provenance["original_sha256"] != record.get("sha256")):
        return False
    try:
        generated = datetime.fromisoformat(provenance["generated_at"])
        return timedelta(0) <= datetime.now(timezone.utc) - generated < timedelta(days=30)
    except (KeyError, TypeError, ValueError):
        return False


def original_url_available(url):
    """Use a fresh archive signature when the original TOS signature is about to expire."""
    query = {k.lower(): v for k, v in parse_qs(urlparse(url).query).items()}
    if "x-tos-date" not in query or "x-tos-expires" not in query:
        return True
    try:
        signed = datetime.strptime(query["x-tos-date"][0], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        expiry = signed + timedelta(seconds=int(query["x-tos-expires"][0]))
        return expiry > datetime.now(timezone.utc) + timedelta(minutes=5)
    except (ValueError, IndexError, OverflowError):
        return False
