"""Inspect Yi Cloud API access or submit one approved request to an official model route."""

import argparse
import json
import os
from pathlib import Path

BASE = "https://cloud.theyilabs.com"
ROUTES = {
    "status": "auth/status", "models": "models",
    "chat": "chat/completions", "responses": "responses", "messages": "messages",
    "embeddings": "embeddings", "rerank": "rerank", "images": "images/generations",
    "videos": "videos/generations", "speech": "audio/speech", "transcribe": "audio/transcriptions",
}


def credential(profile):
    if profile:
        if os.name != "nt":
            raise SystemExit("For direct HTTP outside Windows use a configured YI_CLOUD_API_KEY and --env.")
        from keyring.backends.Windows import WinVaultKeyring
        key = WinVaultKeyring().get_password(f"Yi Cloud CLI ({BASE})", profile)
    else:
        key = os.environ.get("YI_CLOUD_API_KEY")
    if not key or not key.startswith("pwc_live_") or not key.isprintable():
        raise SystemExit("No usable Yi Cloud key for this source. Verify the profile with yicloud doctor.")
    return key


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("route", choices=ROUTES)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--profile", help="Named Windows yicloud credential")
    source.add_argument("--env", action="store_true", help="Use the existing YI_CLOUD_API_KEY")
    parser.add_argument("--body", type=Path, help="JSON request file, without credentials")
    parser.add_argument("--wav", type=Path)
    parser.add_argument("--out", type=Path, help="New result file for a model response")
    parser.add_argument("--approved", action="store_true", help="Only after the user approves the quote")
    args = parser.parse_args()
    read = args.route in ("status", "models")
    data = {}
    if read:
        if args.body or args.wav or args.out:
            parser.error("status and models are read-only and take no files")
    else:
        if not args.approved:
            parser.error("Get a quote and user approval before making a paid request.")
        if not args.body or not args.out or args.out.exists() or not args.out.parent.is_dir():
            parser.error("provide --body and a new --out path in an existing directory")
        if (args.route == "transcribe") != bool(args.wav):
            parser.error("--wav is required only for transcribe")
        payload = json.loads(args.body.read_text(encoding="utf-8-sig"))
        if not isinstance(payload, dict) or not payload.get("model") or payload.get("stream"):
            parser.error("provide a JSON object with model, without streaming")
        if args.route in ("chat", "messages", "responses"):
            caps = [payload[k] for k in ("max_tokens", "max_completion_tokens", "max_output_tokens")
                    if k in payload]
            if len(caps) != 1 or type(caps[0]) is not int or caps[0] <= 0:
                parser.error("provide one positive integer output token limit")
            if type(payload.get("n", 1)) is not int or payload.get("n", 1) != 1:
                parser.error("quote one completion at a time")
        if args.wav:
            data = {"data": payload, "files": {"file": ("audio.wav", args.wav.read_bytes(), "audio/wav")}}
        else:
            data = {"json": payload}

    import requests
    response = requests.request(
        "GET" if read else "POST", BASE + "/v1/" + ROUTES[args.route],
        headers={"Authorization": "Bearer " + credential(args.profile)},
        allow_redirects=False, timeout=(15, 300), **data,
    )
    if not 200 <= response.status_code < 300:
        raise SystemExit(f"HTTP {response.status_code}, request_id={response.headers.get('x-request-id')}")
    if read:
        print(json.dumps(response.json()))
    else:
        with args.out.open("xb") as out:
            out.write(response.content)
        print(json.dumps({"saved": str(args.out), "request_id": response.headers.get("x-request-id")}))


if __name__ == "__main__":
    main()
