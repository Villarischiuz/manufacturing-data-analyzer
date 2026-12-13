import csv
import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import analyzer

ROOT = Path(__file__).parent
HEADER = "timestamp;machine;pieces;defects;cycle_time;status\n"


class AnalyzerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.source = Path(directory.name) / "in.csv"
        self.report = Path(directory.name) / "out.csv"

    def analyze(self, data):
        self.source.write_text(HEADER + data, encoding="utf-8")
        return analyzer.machines_analyzer(analyzer.load_valid_rows(self.source))

    def test_zero_pieces_is_not_zero_percent(self):
        analysis = self.analyze(
            "2026-09-10 08:00;M05;0;0;0;STOPPED\n"
            "2026-09-10 08:00;M06;100;0;35;RUNNING\n"
        )
        self.assertIsNone(analysis["M05"]["defect_rate"])
        self.assertEqual(analysis["M06"]["defect_rate"], 0)
        output = io.StringIO()
        with redirect_stdout(output):
            analyzer.result(analysis)
        analyzer.save_report(analysis, self.report)
        text = self.report.read_text(encoding="utf-8")
        self.assertIn("M05;0;0;N/A;N/A;1", text)
        self.assertIn("M06;100;0;0.00%;35.00s;0", text)
        self.assertIn("N/A", output.getvalue())
        self.assertIn("0.00%", output.getvalue())

    def test_rate_uses_totals_not_average_of_percentages(self):
        analysis = self.analyze(
            "2026-09-10 08:00;A;10;1;10;RUNNING\n"
            "2026-09-10 09:00;A;90;0;20;RUNNING\n"
        )
        self.assertEqual(analysis["A"]["defect_rate"], 1)

    def test_stop_runs_are_chronological_and_independent(self):
        analysis = self.analyze(
            "2026-09-10 08:00;A;0;0;0;STOPPED\n"
            "2026-09-10 10:00;A;20;1;30;RUNNING\n"
            "2026-09-10 08:00;B;100;0;40;RUNNING\n"
            "2026-09-10 09:00;A;0;0;0;STOPPED\n"
            "2026-09-10 11:00;A;0;0;0;STOPPED\n"
        )
        self.assertEqual(analysis["A"]["stop"], 2)
        self.assertEqual(analysis["B"]["stop"], 0)
        self.assertEqual(analysis["A"]["cycles"], 1)

    def test_invalid_values_and_duplicate_are_reported(self):
        data = ["A;1;0;NaN;RUNNING", "A;2;1;inf;RUNNING", " ;0;0;0;STOPPED",
                "A;2;3;5;RUNNING", "A;1;0;5;RUNNING", "A;1;0;5;RUNNING"]
        self.source.write_text(HEADER + "".join("2026-09-10 08:00;" + row + "\n" for row in data))
        rejected = []
        rows = analyzer.load_valid_rows(self.source, on_reject=lambda n, why: rejected.append((n, why)))
        self.assertEqual(len(rows), 1)
        self.assertEqual([n for n, why in rejected], [2, 3, 4, 5, 7])
        self.assertTrue(all(why for n, why in rejected))

    def test_quoted_identifier_and_bom(self):
        self.source.write_text(HEADER + '2026-09-10 08:00;"A;B";2;1;5;RUNNING\n', encoding="utf-8-sig")
        analyzer.save_report(analyzer.machines_analyzer(analyzer.load_valid_rows(self.source)), self.report)
        with self.report.open(encoding="utf-8", newline="") as stream:
            row = next(csv.DictReader(stream, delimiter=";"))
        self.assertEqual(row["machine"], "A;B")
        self.assertEqual(row["defect_rate"], "50.00%")

    def test_example_reproduces_saved_csv(self):
        rejected = []
        rows = analyzer.load_valid_rows(ROOT / "production.csv", on_reject=lambda n, why: rejected.append(n))
        self.assertEqual(rejected, [*range(26, 34), 39])
        self.assertEqual(len(rows), 29)
        analysis = analyzer.machines_analyzer(rows)
        self.assertEqual(len(analysis), 6)
        self.assertEqual(sum(m["pieces"] for m in analysis.values()), 2839)
        self.assertEqual(sum(m["defects"] for m in analysis.values()), 100)
        analyzer.save_report(analysis, self.report)
        self.assertEqual(self.report.read_text(), (ROOT / "result.csv").read_text())

    def cli(self, *args):
        return subprocess.run([sys.executable, ROOT / "main.py", *args], cwd=self.source.parent,
                              text=True, capture_output=True)

    def test_cli_with_paths(self):
        run = self.cli(ROOT / "production.csv", "-o", self.report)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("29", run.stdout)
        self.assertIn("39", run.stderr)
        self.assertEqual(self.report.read_text(), (ROOT / "result.csv").read_text())

    def test_bad_input_preserves_previous_report(self):
        self.report.write_text("previous")
        for data in ["", "invalid header\n", HEADER, HEADER + "invalid\n", HEADER + '"unclosed']:
            with self.subTest(data=data):
                self.source.write_text(data)
                run = self.cli(self.source, "-o", self.report)
                self.assertNotEqual(run.returncode, 0)
                self.assertNotIn("Traceback", run.stderr)
                self.assertEqual(self.report.read_text(), "previous")

    def test_cli_cannot_replace_input(self):
        data = HEADER + "2026-09-10 08:00;A;2;0;5;RUNNING\n"
        self.source.write_text(data)
        run = self.cli(self.source, "-o", self.source)
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(self.source.read_text(), data)


if __name__ == "__main__":
    unittest.main()
