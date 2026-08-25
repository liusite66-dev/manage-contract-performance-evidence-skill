import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "scripts" / "run_pipeline.py"
FIX = ROOT / "tests" / "fixtures"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class PipelineTests(unittest.TestCase):
    def run_cmd(self, *args, ok=True):
        result = subprocess.run([sys.executable, str(RUN), *map(str, args)], text=True, capture_output=True)
        if ok and result.returncode:
            self.fail(result.stderr)
        return result

    def test_initialize_update_and_versioned_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            contract = FIX / "服务合同.txt"
            original_hash = sha(contract)
            bundle1 = Path(self.run_cmd("initialize", "--contract", contract, "--perspective", "party_a", "--workspace", tmp / "w1", "--processing-environment", "cloud", "--privacy-confirmed").stdout.strip())
            result1 = json.loads(self.run_cmd("report", "--case-bundle", bundle1, "--analysis-json", FIX / "analysis-v1.json", "--output-dir", tmp / "out", "--cleanup").stdout)
            ledger1 = Path(result1["xlsx"])
            self.assertTrue(ledger1.exists())
            self.assertEqual(result1["version"], 1)
            self.assertEqual(sha(contract), original_hash)
            bundle2 = Path(self.run_cmd("update", "--ledger", ledger1, "--evidence", FIX / "首期发票.txt", "--workspace", tmp / "w2", "--processing-environment", "local").stdout.strip())
            result2 = json.loads(self.run_cmd("report", "--case-bundle", bundle2, "--analysis-json", FIX / "analysis-v2.json", "--output-dir", tmp / "out", "--cleanup").stdout)
            self.assertEqual(result2["version"], 2)
            self.assertTrue(ledger1.exists())
            book = load_workbook(result2["xlsx"], data_only=True)
            self.assertIn("付款与发票核对", book.sheetnames)
            self.assertEqual(book["义务台账"]["N4"].value, "已履行待核验")
            self.assertEqual(str(book["付款与发票核对"]["I2"].value), "100000.00")
            self.assertEqual(book["_机器状态"].sheet_state, "veryHidden")
            book.close()

    def test_cloud_requires_confirmation_before_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cmd("initialize", "--contract", FIX / "服务合同.txt", "--perspective", "neutral", "--workspace", Path(tmp) / "w", "--processing-environment", "cloud", ok=False)
            self.assertEqual(result.returncode, 2)
            self.assertIn("明确知情确认", result.stderr)
            self.assertFalse((Path(tmp) / "w").exists())

    def test_completed_requires_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            bundle = Path(self.run_cmd("initialize", "--contract", FIX / "服务合同.txt", "--perspective", "neutral", "--workspace", tmp / "w", "--processing-environment", "local").stdout.strip())
            analysis = json.loads((FIX / "analysis-v1.json").read_text())
            analysis["obligations"][0]["status"] = "已完成"
            bad = tmp / "bad.json"
            bad.write_text(json.dumps(analysis, ensure_ascii=False))
            result = self.run_cmd("report", "--case-bundle", bundle, "--analysis-json", bad, "--output-dir", tmp / "out", ok=False)
            self.assertEqual(result.returncode, 2)
            self.assertIn("不能标记已完成", result.stderr)


if __name__ == "__main__":
    unittest.main()
