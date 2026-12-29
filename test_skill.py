"""Offline regression tests. Do not access a real profile, CLI or model."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
import yi
import offers
import quote
import model


class Commands(unittest.TestCase):
    def call(self, *args, env=None, blocked=False):
        with patch.dict(os.environ, env or {}, clear=True), patch.object(
                yi, "executable", return_value="mock"), patch.object(
                yi.subprocess, "call", return_value=0) as run:
            with self.assertRaises(SystemExit) as result:
                yi.main(list(args))
            if blocked:
                run.assert_not_called()
                self.assertNotEqual(result.exception.code, 0)
                return
            self.assertEqual(result.exception.code, 0)
            return run.call_args.args[0]

    def test_preview(self):
        self.assertIn("--dry-run", self.call("vm", "create", "--class", "small"))

    def test_payload_is_not_a_preview(self):
        self.call("vm", "create", "--", "--dry-run", blocked=True)
        self.call("vm", "create", "--dry-run=false", blocked=True)

    def test_mutations(self):
        for cmd in ("job submit", "vm delete", "operation recover", "agent run",
                    "sandbox run", "model chat", "spot request", "other new"):
            self.call(*cmd.split(), "--profile", "demo", blocked=True)

    def test_project(self):
        self.call("vm", "list", blocked=True)
        self.call("vm", "list", "--profile", "a", "--profile", "b", blocked=True)
        self.call("vm", "list", "--profile", "a", env={"YI_CLOUD_API_KEY": "dummy"}, blocked=True)
        self.call("vm", "list", "--profile", "a", "--endpoint", "example", blocked=True)

    def test_reads(self):
        for cmd in ("gpu find", "job get", "budget get", "workspace list", "billing usage"):
            self.call(*cmd.split(), "--profile", "demo")
        self.call("plan", "--offline")
        self.call("plan", blocked=True)

    def test_approved(self):
        self.assertEqual(self.call("--approved", "vm", "create", "--profile", "demo"),
                         ["mock", "vm", "create", "--profile", "demo"])

    def test_nonstandard_endpoint(self):
        with patch.dict(os.environ, {"YI_CLOUD_URL": "https://example.invalid"}):
            with self.assertRaisesRegex(SystemExit, "endpoint"):
                yi.executable()

    def test_model_rejected_before_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "input.json"
            for cap in (-1, True, 0, "10"):
                file.write_text(json.dumps({"model":"demo", "max_tokens": cap}))
                with patch.object(sys, "argv", ["model", "chat", "--env", "--approved",
                         "--body", str(file), "--out", str(file.with_suffix(".out"))]), \
                         redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    model.main()


class Search(unittest.TestCase):
    def fixture(self, name, cards=4, vram=24):
        return dict(machine_type=name, region="demo", vcpu=8, memory_gb=64, disk_gb=100,
                    gpu={"type":"demo","count":cards,"memory_gb":vram}, supported_kinds=["vm"],
                    spot_prices={"vm":500000}, price_micro_per_hour=1000000)

    def query(self, rows, *flags, signals=()):
        output = StringIO()
        with patch.object(sys, "argv", ["offers", "vm", *flags]), patch.dict(
                os.environ, {}, clear=True), patch.object(offers, "catalog", return_value=rows), \
                patch.object(offers, "spot_signal", side_effect=signals), redirect_stdout(output):
            offers.main()
        return json.loads(output.getvalue())

    def test_exact_card_and_batch(self):
        r = self.query([self.fixture("x",8), self.fixture("y")], "--exact-gpus", "4",
                       "--hours","2","--count","2","--budget-usd","4")
        self.assertEqual([x["machine_type"] for x in r["candidates"]], ["y"])
        self.assertEqual(r["candidates"][0]["estimated_batch_hold_usd"],4)
        self.assertFalse(r["capacity_confirmed"])

    def test_budget(self):
        r = self.query([self.fixture("x")],"--count","2","--hours","2","--budget-usd","3.99")
        self.assertEqual(r["skipped"], {"over_budget":1})

    def test_per_card_memory(self):
        self.assertFalse(self.query([self.fixture("x",8,16)],"--vram-gb","24")["candidates"])

    def test_replacement(self):
        r = self.query([self.fixture(x) for x in "abcd"], "--spot","--profile","demo","--limit","1",
                       signals=[{"recently_unavailable":True},{"status":"unknown"},
                                {"level":"high","price_micro_per_hour":900000},{"level":"high"}])
        self.assertEqual(r["candidates"][0]["machine_type"], "d")
        self.assertEqual(sum(r["skipped"].values()), 3)

    def test_round_up_per_machine(self):
        self.assertEqual(quote.hold_micro(1,60,3), 3)

    def test_unavailable(self):
        r = self.query([dict(self.fixture("x"), recently_unavailable=True)])
        self.assertFalse(r["candidates"])
        self.assertEqual(r["skipped"]["recently_unavailable"],1)
