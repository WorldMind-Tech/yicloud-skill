"""Read-only estimates from the official VM, sandbox and model catalogs."""

import argparse
from decimal import Decimal, ROUND_CEILING
import json
from urllib.request import urlopen

from yi import cli_json


def catalog(path):
    with urlopen("https://cloud.theyilabs.com/v1/" + path, timeout=30) as response:
        return json.load(response)


def price_for(row, kind, spot):
    if kind not in row["supported_kinds"]:
        return None
    if spot:
        return row.get("spot_prices", {}).get(kind)
    if not row.get("spot_only"):
        return row.get("price_micro_per_hour")


def hold_micro(price, seconds, count):
    return count * ((price * seconds + 3599) // 3600)


def vm(args):
    cmd = ["vm", "create", "--dry-run", "--hours", str(args.hours)]
    if args.machine_type:
        cmd += ["--region", args.region, "--machine-type", args.machine_type]
    else:
        cmd += ["--class", args.size_class]
    if args.spot:
        cmd.append("--spot")
    q = cli_json(*cmd)
    q["total_initial_hold_usd"] = args.count * q["estimated_initial_micro"] / 1_000_000
    q["total_running_usd_per_hour"] = args.count * q["price_micro_per_hour"] / 1_000_000
    q["total_stopped_usd_per_hour"] = args.count * q["stopped_micro_per_hour"] / 1_000_000
    return q


def sandbox(args):
    if args.machine_type:
        rows = cli_json("machine-type", "list", "--region", args.region)["machine_types"]
        row = next((r for r in rows if r["machine_type"] == args.machine_type), None)
    else:
        rows = cli_json("class", "list")["classes"]
        row = next((r for r in rows if r["id"] == args.size_class), None)
    if not row or "sandbox" not in row["supported_kinds"]:
        raise SystemExit("No matching sandbox in this catalog.")
    if row.get("spot_only") and not args.spot:
        raise SystemExit("Spot only. Quote it with --spot.")
    if row.get("max_timeout_s") and args.seconds > row["max_timeout_s"]:
        raise SystemExit("Timeout exceeds this sandbox's published limit.")
    price = price_for(row, "sandbox", args.spot)
    if price is None:
        raise SystemExit("No sandbox price for this offer.")
    return dict(size=args.machine_type or args.size_class, region=args.region, spot=args.spot,
                timeout_s=args.seconds, minimum_seconds=60, price_micro_per_hour=price,
                estimated_hold_usd=hold_micro(price, args.seconds, args.count) / 1_000_000)


def model(args):
    row = next((r for r in catalog("catalog")["models"] if r["id"] == args.model), None)
    if not row:
        raise SystemExit("Unknown model. Check the current /v1/catalog.")
    if row["kind"] not in ("chat", "embedding", "rerank"):
        raise SystemExit("Use the media-specific rates and limits in the model guide.")
    if row["kind"] == "chat" and not 0 < args.output_tokens <= row["max_output_tokens"]:
        raise SystemExit("Set --output-tokens within the chat model's limit.")
    if row["kind"] != "chat" and args.output_tokens:
        raise SystemExit("Omit --output-tokens for embeddings and rerank.")
    p = row["price"]
    rates = [p] + ([p["long"]] if p.get("long") else [])
    input_price = max(max(r["input"], r.get("cacheWrite") or 0) for r in rates)
    output_price = max(r["output"] for r in rates)
    tokens_cost = args.input_tokens * input_price + args.output_tokens * output_price
    micro = (tokens_cost * Decimal(str(p["markup"])) / 1_000_000).to_integral_value(rounding=ROUND_CEILING)
    return dict(model=args.model, input_tokens_per_request=args.input_tokens,
                max_output_tokens_per_request=args.output_tokens,
                conservative_estimate_usd=float(args.count * micro / 1_000_000),
                assumption="Highest listed text rates, no cache discount. Input tokens are estimates.")


def duration(parser, args):
    if args.count < 1:
        parser.error("count must be positive")
    if args.kind == "vm" and args.hours is not None:
        if not 1 <= args.hours <= 336:
            parser.error("hours must be 1..336")
        return args.hours * 3600
    if args.kind == "sandbox" and args.seconds is not None:
        if not 60 <= args.seconds <= 1209600:
            parser.error("seconds must be 60..1209600")
        return args.seconds


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_subparsers(dest="kind", required=True)
    for kind in ("vm", "sandbox", "model"):
        sub = modes.add_parser(kind, allow_abbrev=False)
        sub.add_argument("--count", type=int, default=1)
        if kind == "model":
            sub.add_argument("--model", required=True)
            sub.add_argument("--input-tokens", type=int, required=True)
            sub.add_argument("--output-tokens", type=int, default=0)
        else:
            size = sub.add_mutually_exclusive_group(required=True)
            size.add_argument("--class", dest="size_class")
            size.add_argument("--machine-type")
            sub.add_argument("--region")
            sub.add_argument("--spot", action="store_true")
            sub.add_argument("--hours" if kind == "vm" else "--seconds", type=int, required=True)
    args = parser.parse_args()
    duration(parser, args)
    if args.kind == "model":
        if args.input_tokens < 1:
            parser.error("input tokens must be positive")
        quote = model(args)
    else:
        if bool(args.machine_type) != bool(args.region) or (args.spot and not args.machine_type):
            parser.error("use --class alone or --region with --machine-type and optional --spot")
        quote = vm(args) if args.kind == "vm" else sandbox(args)
    print(json.dumps(dict(quote, kind=args.kind, count=args.count, dry_run=True), indent=2))


if __name__ == "__main__":
    main()
