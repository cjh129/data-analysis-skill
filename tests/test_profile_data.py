from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "profile_data.py"
sys.path.insert(0, str(ROOT / "scripts"))

from profile_data import profile_data  # noqa: E402


class ProfileDataTests(unittest.TestCase):
    def test_csv_profile_reports_quality_and_privacy_default(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "orders.csv"
            pd.DataFrame(
                {
                    "order_id": [1, 2, 2, 4],
                    "amount": [10.0, 20.0, 20.0, None],
                    "region": ["north", "south", "south", "east"],
                }
            ).to_csv(path, index=False)

            result = profile_data(path)

        self.assertEqual(result["rows"], 4)
        self.assertEqual(result["duplicate_rows"], 1)
        self.assertEqual(result["missing_cells"], 1)
        self.assertEqual(result["columns"][1]["numeric"]["max"], 20.0)
        self.assertEqual(result["columns"][2]["sample_values"], [])
        self.assertTrue(
            any(warning["code"] == "duplicate_rows" for warning in result["warnings"])
        )

    def test_excel_sheet_and_json_cli(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "workbook.xlsx"
            with pd.ExcelWriter(path) as writer:
                pd.DataFrame({"ignored": [1]}).to_excel(
                    writer,
                    sheet_name="First",
                    index=False,
                )
                pd.DataFrame({"value": [1, 2, 3]}).to_excel(
                    writer,
                    sheet_name="Analysis",
                    index=False,
                )

            completed = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    str(path),
                    "--sheet",
                    "Analysis",
                    "--json",
                ],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            result = json.loads(completed.stdout)

        self.assertEqual(result["rows"], 3)
        self.assertEqual(result["columns_count"], 1)
        self.assertEqual(result["sheet"], "Analysis")


if __name__ == "__main__":
    unittest.main()
