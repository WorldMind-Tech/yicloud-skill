"""Run yicloud in the current project. Use --approved only after user confirmation."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


# Everything else needs the agent to supply explicit approval, including new commands.
READ = {
    "config": {"show"},
    "profile": {"list"},
    "class": {"list"},
    "region": {"list"},
    "machine-type": {"list"},
    "model": {"list", "info"},
    "gpu": {"find"},
    "job": {"get", "list"},
    "workspace": {"list"},
    "budget": {"get"},
    "billing": {"usage"},
    "operation": {"list"},
    "vm": {"list", "get", "wait", "receipt", "network", "serial", "diagnose"},
    "sandbox": {"list", "get", "wait", "receipt"},
    "spot": {"list", "get", "history", "availability"},
}


def executable():
    if os.getenv("YI_CLOUD_URL", "").rstrip("/") not in ("", "https://cloud.theyilabs.com"):
        raise SystemExit("Unexpected YI_CLOUD_URL. Verify the endpoint first.")
    local = Path.home() / "AppData/Local/YiCloud/bin/yicloud.exe"
    cli = str(local) if os.name == "nt" and local.is_file() else shutil.which("yicloud")
    if not cli:
        raise SystemExit("Install the official yicloud CLI first.")
    return cli


def cli_json(*args):
    try:
        raw = subprocess.check_output([executable(), *args, "--output", "json"],
                                      timeout=45, stderr=subprocess.DEVNULL)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        raise subprocess.CalledProcessError(1, "yicloud query failed or timed out") from None
    try:
        return json.loads(raw)
    except UnicodeDecodeError:
        # Some Windows builds write localized region names in the ANSI code page.
        return json.loads(raw.decode("mbcs" if os.name == "nt" else "utf-8"))


def project_profile(root=None):
    if root is None:
        cwd = Path.cwd()
        root = next((p for p in (cwd, *cwd.parents) if (p / ".git").exists()), cwd)
    profiles = cli_json("profile", "list")["profiles"]
    matches = [p["name"] for p in profiles
               if p["configured"] and p["name"].casefold() == root.name.casefold()]
    return {"project": root.name, "profile": matches[0] if len(matches) == 1 else None,
            "env_key_override": bool(os.environ.get("YI_CLOUD_API_KEY"))}


def main(args):
    approved = args[:1] == ["--approved"]
    if approved:
        args = args[1:]
    args = list(args)
    if not args:
        args = ["--help"]
    if args[0] == "resolve-profile":
        parser = argparse.ArgumentParser(prog="yi.py resolve-profile")
        parser.add_argument("--project-dir", type=Path, help="Project root, including a monorepo subproject")
        directory = parser.parse_args(args[1:]).project_dir
        if directory is not None and not directory.is_dir():
            parser.error("project directory does not exist")
        print(json.dumps(project_profile(directory.resolve() if directory else None)))
        return
    group, action = (args + [""])[:2]
    help_only = args[-1] in ("--help", "-h") and all(
        part.replace("-", "").isalpha() and not part.startswith("-") for part in args[:-1]
    )
    public = group in {"region", "class", "machine-type", "profile"}
    public_preview = (group, action) == ("vm", "create") and not approved
    if not help_only and args != ["--version"]:
        if "--" in args and not approved:
            raise SystemExit("No command payload in preview mode.")
        opts = args[:args.index("--")] if "--" in args else args
        if any(a.split("=")[0] in {"--api-key", "--endpoint", "--token", "--url"} for a in opts):
            raise SystemExit("Use a verified local profile, not inline credentials or endpoints.")
        if public_preview:
            if any(x.startswith("--dry-run") or x == "--no-dry-run" for x in args):
                if args.count("--dry-run") != 1 or any(
                    x.startswith("--dry-run=") or x == "--no-dry-run" for x in args
                ):
                    raise SystemExit("Invalid preview option.")
            else:
                args.insert(2, "--dry-run")
        elif group == "plan" and not approved:
            if args != ["plan", "--offline"]:
                raise SystemExit("Use plan --offline first.")
            public = True
        elif not approved and group != "doctor" and action not in READ.get(group, ()):
            raise SystemExit("Blocked. Present the plan and price first. Wait for user approval.")
        if not public and not public_preview:
            profiles = [i for i, part in enumerate(opts) if part == "--profile"]
            if (len(profiles) != 1 or any(p.startswith("--profile=") for p in opts)
                    or profiles[0]+1 >= len(opts)
                    or not opts[profiles[0]+1].strip() or opts[profiles[0]+1].startswith("-")):
                raise SystemExit("Use exactly one explicit --profile NAME.")
            if os.environ.get("YI_CLOUD_API_KEY"):
                raise SystemExit("Environment key overrides the project. Use a clean child process.")
    raise SystemExit(subprocess.call([executable(), *args]))


if __name__ == "__main__":
    main(sys.argv[1:])
