# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Snapshot prices before submission; reconcile immutable reservations after response."""
import math
from datetime import datetime, timezone
from urllib.parse import urlparse

from app.utils.time import now


def budget_totals(project):
    """Ledger survives retries that archive or clear individual operation states."""
    settled = {}
    for entry in project.ledger:
        if entry["purpose"].startswith("settlement:"):
            _, index, basis = entry["purpose"].split(":")
            settled[int(index)] = (entry, basis)
    known, estimated, excess = 0.0, 0.0, 0.0
    for index, entry in enumerate(project.ledger):
        if entry["purpose"].startswith("settlement:"):
            continue
        if index not in settled:
            estimated += entry["reserved_cny"]
            continue
        adjustment, basis = settled[index]
        actual = adjustment["units"]  # Settlement units are CNY, not provider units.
        if basis == "usage":
            known += actual
        else:
            estimated += actual
        excess += max(0, actual - entry["reserved_cny"] - adjustment["reserved_cny"])
    return {"known_cny": round(known, 6), "estimated_cny": round(estimated, 6),
            "excess_cny": round(excess, 6)}


def price_snapshot(spec, resolution, native_audio=True):
    rate = getattr(spec, "billing", None)
    result = {"kind": spec.kind, "provider": getattr(spec, "provider", ""), "unit_price": spec.unit_price,
              "basis": "estimate", "rates": {}}
    if spec.kind == "video":
        result["unit_price"] = spec.price_for_resolution(resolution, native_audio)
    if rate and rate.host == urlparse(spec.base_url).hostname and rate.model_version == spec.model_version:
        result.update(basis="usage", rates=rate.model_dump())
        if spec.kind == "video":
            result["token_price"] = rate.output_by_resolution.get(resolution)
        # Official weekday UTC peak windows. Public holidays are conservatively treated
        # as weekdays; callers can configure a fixed rate if their contract differs.
        utc = datetime.now(timezone.utc)
        peak = utc.weekday() < 5 and (1 <= utc.hour < 4 or 6 <= utc.hour < 10)
        result["multiplier"] = 1 if peak else rate.off_peak_multiplier
    return result


def count(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if math.isfinite(value) and value >= 0 else None


def usage_cost(snapshot, usage):
    if not isinstance(usage, dict):
        return None
    rates, kind = snapshot["rates"], snapshot["kind"]
    if kind == "text":
        prompt, output = count(usage.get("prompt_tokens")), count(usage.get("completion_tokens"))
        if prompt is None or output is None:
            return None
        if rates.get("input_per_million") is None:
            return (prompt + output) * snapshot["unit_price"] / 1_000_000
        details = usage.get("prompt_tokens_details") or {}
        cached = count(usage.get("prompt_cache_hit_tokens",
                                 details.get("cached_tokens") if isinstance(details, dict) else None)) or 0
        if cached > prompt:
            return None
        hit_rate = rates.get("cached_input_per_million")
        hit_rate = rates["input_per_million"] if hit_rate is None else hit_rate
        # completion_tokens already includes reasoning tokens.
        return ((prompt - cached) * rates["input_per_million"] + cached * hit_rate
                + output * rates["output_per_million"]) * snapshot["multiplier"] / 1_000_000
    if kind == "video":
        tokens = count(usage.get("completion_tokens"))
        if tokens is not None and snapshot.get("token_price") is not None:
            return tokens * snapshot["token_price"] / 1_000_000
        if snapshot["provider"] == "wan":
            duration = count(usage.get("duration"))
            if duration is not None:
                return duration * snapshot["unit_price"]
    if kind == "speech":
        key = "usage_characters" if snapshot["provider"] == "minimax" else "characters"
        characters = count(usage.get(key))
        price = rates.get("speech_per_thousand")
        if characters is not None and price is not None:
            return characters * price / 1000
    return None


def settle(project, billing, usage=None, *, actual=None):
    if not billing:
        return  # Legacy calls have no reliable price snapshot.
    index = billing["entry_index"]
    prefix = f"settlement:{index}:"
    if any(e["purpose"].startswith(prefix) for e in project.ledger):
        return
    entry = project.ledger[index]
    if entry["mock"]:
        billing.update(actual_cny=0, settled_at=now())
        return
    if actual is None:
        actual = usage_cost(billing, usage)
    if actual is None:
        return  # Missing usage or uncertain submissions retain their reservation.
    actual = round(actual, 6)
    delta = round(actual - entry["reserved_cny"], 6)
    # Record the full actual charge; production no longer has a spending ceiling.
    project.ledger.append({"at": now(), "model": entry["model"],
                           "purpose": prefix + billing["basis"], "units": actual,
                           "reserved_cny": delta, "mock": entry["mock"]})
    project.reserved_cny = round(project.reserved_cny + delta, 6)
    billing.update(actual_cny=actual, settled_at=now())
