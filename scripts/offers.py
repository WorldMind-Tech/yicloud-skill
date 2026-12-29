"""Find compute candidates in live yicloud catalogs. Never reserve or start resources."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
import os
from subprocess import CalledProcessError

from quote import duration, hold_micro, price_for
from yi import cli_json


def options():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("kind", choices=("vm", "sandbox"))
    p.add_argument("--region", action="append", help="Restrict to a current region ID. Repeatable.")
    p.add_argument("--arch", help="Exact architecture, regional offers only")
    p.add_argument("--gpu", help="Match part of a live GPU type, case insensitive")
    for flag in ("vcpu", "memory-gb", "disk-gb", "gpus", "vram-gb"):
        p.add_argument("--" + flag, type=int, default=0, help="Minimum per machine (VRAM per GPU)")
    p.add_argument("--exact-gpus", type=int, help="Exact GPUs per machine, exclusive with --gpus")
    p.add_argument("--count", type=int, default=1)
    p.add_argument("--hours", type=int, help="VM reservation per machine")
    p.add_argument("--seconds", type=int, help="Sandbox timeout per machine")
    p.add_argument("--budget-usd", type=Decimal, help="Total for this batch, requires duration")
    p.add_argument("--spot", action="store_true", help="Only interruptible offers")
    p.add_argument("--profile", help="Verified profile to check Spot signals on shortlisted offers")
    p.add_argument("--limit", type=int, default=3)
    try:
        a = p.parse_args()
    except InvalidOperation:
        p.error("--budget-usd must be a number in USD")
    if min(a.vcpu, a.memory_gb, a.disk_gb, a.gpus, a.vram_gb) < 0 or a.limit < 1:
        p.error("minimums must be nonnegative and limit must be positive")
    if (a.kind == "vm" and a.seconds is not None) or (a.kind == "sandbox" and a.hours is not None):
        p.error("use --hours for vm or --seconds for sandbox")
    if a.exact_gpus is not None and (a.gpus or a.exact_gpus < 1):
        p.error("use either --exact-gpus N (positive) or --gpus N")
    if a.profile and (not a.profile.strip() or os.getenv("YI_CLOUD_API_KEY")):
        p.error("verify the named profile without an environment key override")
    a.runtime = duration(p, a)
    if a.budget_usd is not None and (
            not a.runtime or not a.budget_usd.is_finite() or a.budget_usd < 0):
        p.error("a total budget requires a duration and a nonnegative USD amount")
    if a.profile and not a.spot:
        p.error("--profile is used only for --spot signals")
    return a


def catalog(a, failed):
    regions = [r["id"] for r in cli_json("region", "list")["regions"]]
    if a.region:
        missing = set(a.region).difference(regions)
        if missing:
            raise SystemExit("Not in the current region list: " + ", ".join(sorted(missing)))
        regions = list(dict.fromkeys(a.region))

    def fetch(region):
        try:
            if region is None:
                return cli_json("class", "list")["classes"]
            return cli_json("machine-type", "list", "--region", region)["machine_types"]
        except CalledProcessError:
            return None

    # The platform assigns a pool for an unpinned standard class.
    sources = regions if a.region or a.arch or a.spot else [None, *regions]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for source, rows in zip(sources, pool.map(fetch, sources)):
            if rows is None:
                failed.append(source or "class list")
            else:
                yield from rows


def candidates(a, rows, skipped):
    for row in rows:
        gpu = row.get("gpu") or {}
        price = price_for(row, a.kind, a.spot)
        if price is None or (a.arch and row.get("arch") != a.arch):
            continue
        if row["vcpu"] < a.vcpu or row["memory_gb"] < a.memory_gb or row["disk_gb"] < a.disk_gb:
            continue
        if a.exact_gpus is not None and gpu.get("count", 0) != a.exact_gpus:
            skipped["gpu_count"] += 1
            continue
        if gpu.get("count", 0) < a.gpus or gpu.get("memory_gb", 0) < a.vram_gb:
            continue
        if a.gpu and a.gpu.casefold() not in gpu.get("type", "").casefold():
            continue
        if a.runtime and row.get("max_timeout_s") and a.runtime > row["max_timeout_s"]:
            skipped["timeout"] += 1
            continue
        if type(price) is not int or price < 0:
            skipped["unknown_price"] += 1
            continue
        if row.get("recently_unavailable"):
            skipped["recently_unavailable"] += 1
            continue
        hold = hold_micro(price, a.runtime, a.count) if a.runtime else None
        if a.budget_usd is not None and hold > a.budget_usd * 1_000_000:
            skipped["over_budget"] += 1
            continue
        keys = ("region", "machine_type", "arch", "vcpu", "memory_gb", "disk_gb", "gpu",
                "invitation_required", "recently_unavailable", "network", "max_timeout_s",
                "max_command_s", "workspace_mib")
        offer = {k: row[k] for k in keys if k in row}
        if not row.get("machine_type"):
            offer["class"] = row["id"]
            offer["architectures"] = sorted({p["arch"] for p in row["profiles"]})
        offer.update(unit_usd_per_hour=price / 1_000_000,
                     estimated_batch_hold_usd=hold / 1_000_000 if hold is not None else None)
        if a.kind == "vm":
            offer["billing_mode"] = row.get("vm_billing_mode")
            stopped = row.get("stopped_micro_per_hour")
            offer["unit_stopped_usd_per_hour"] = stopped / 1_000_000 if stopped is not None else None
        yield offer


def spot_signal(a, item):
    try:
        data = cli_json("spot", "availability", "--profile", a.profile, "--kind", a.kind,
                        "--region", item["region"], "--machine-type", item["machine_type"])
    except CalledProcessError:
        return {"status": "unknown"}
    return {key: data.get(key) for key in ("level", "observed_at", "recently_unavailable",
            "attempts_24h", "success_rate", "interruptions_24h", "price_micro_per_hour")}


def main():
    a = options()
    failed, skipped = [], Counter()
    rows = list(catalog(a, failed))
    matches = sorted(candidates(a, rows, skipped), key=lambda x: (
        x.get("invitation_required") is not False, x.get("network") == "none", x["unit_usd_per_hour"]))
    top = []
    for item in matches:
        if len(top) >= a.limit:
            break
        if a.spot and a.profile:
            signal = spot_signal(a, item)
            if signal.get("recently_unavailable"):
                skipped["spot_recently_unavailable"] += 1
                continue
            if signal.get("status") == "unknown" or not signal.get("level"):
                skipped["spot_unverified"] += 1
                continue
            new_price = signal.get("price_micro_per_hour")
            if new_price is not None and new_price / 1_000_000 != item["unit_usd_per_hour"]:
                skipped["price_changed"] += 1
                continue
            item["spot_signal"] = signal
        top.append(item)
    print(json.dumps(dict(checked_utc=datetime.now(timezone.utc).isoformat(), kind=a.kind,
                          spot=a.spot, count=a.count, duration_s=a.runtime, catalog_rows=len(rows),
                          failed_sources=failed, skipped=skipped, capacity_confirmed=False,
                          candidates=top), indent=2))
    if failed and not rows:
        raise SystemExit("Could not obtain a live catalog.")


if __name__ == "__main__":
    main()
