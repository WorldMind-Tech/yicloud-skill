import json, unittest
from pathlib import Path
from scripts.preview import recommend

class Preview(unittest.TestCase):
    def setUp(self):
        self.p = json.loads((Path(__file__).resolve().parent/"references/plan.json").read_text())
    def opts(self, **kw):
        return recommend({**self.p, **kw})["options"]
    def test_count(self):
        r = recommend(self.p)
        self.assertEqual((r["gpu_count_per_machine"],r["total_gpus"]),(4,8))
        self.assertTrue(r["preview_only"])
    def test_total(self):
        self.assertEqual(self.opts(), [(960000,"regular")])
    def test_time(self):
        self.assertEqual(self.opts(allow_interrupt=True),self.opts())
    def test_wait_not_consent(self):
        self.assertEqual(self.opts(deadline_min=90),self.opts())
    def test_no_resume(self):
        self.assertEqual(self.opts(allow_interrupt=True,resumable=False,deadline_min=90),self.opts())
    def test_economy(self):
        self.assertEqual(self.opts(allow_interrupt=True,deadline_min=90)[0],(520000,"interruptible"))
    def test_budget(self):
        self.assertEqual(self.opts(budget_micro_usd=950000),[])
    def test_unknown(self):
        del self.p["offers"][0]["runtime_min"]
        self.assertEqual(self.opts(),[])
    def test_bad_input(self):
        for val in (0,-1,True,"1"):
            with self.assertRaises(ValueError):
                self.opts(machines=val)
    def test_demo_only(self):
        with self.assertRaises(ValueError):
            self.opts(simulation=False)
