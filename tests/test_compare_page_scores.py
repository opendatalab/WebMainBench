import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.compare_page_scores import compare_page_scores
from webmainbench import DataSaver
from webmainbench.evaluator import EvaluationResult


def result(name, scores):
    rows = [
        {
            "sample_id": key,
            "extraction_success": score is not None,
            "metrics": {"text_edit": {"success": True, "score": score}} if score is not None else {},
        }
        for key, score in scores
    ]
    return EvaluationResult(
        dataset_name="pages", extractor_name=name, timestamp="test",
        total_samples=len(rows), overall_metrics={}, sample_results=rows,
    ).to_dict()


class PageComparisonTest(unittest.TestCase):
    def test_saved_report_uses_matching_ids_and_separate_coverage(self):
        before = result("one", [("a", 0.0), ("b", 1.0), ("c", 0.5), ("d", 0.9), ("e", None)])
        after = result("two", [("e", 0.2), ("d", 0.3), ("c", 0.5), ("b", 0.75), ("a", 0.5)])
        after["sample_results"][1]["metrics"]["text_edit"]["success"] = False
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            DataSaver.save_evaluation_results([before, after], path)
            command = Path(__file__).resolve().parents[1] / "scripts" / "compare_page_scores.py"
            output = subprocess.check_output([
                sys.executable, str(command), str(path), "one", "two",
                "--metric", "text_edit", "--limit", "1",
            ])
        report = json.loads(output)
        self.assertEqual(report["paired"], 3)
        self.assertEqual(report["baseline_only_scored"], 1)
        self.assertEqual(report["candidate_only_scored"], 1)
        self.assertEqual([report[k] for k in ("higher", "lower", "equal")], [1, 1, 1])
        self.assertEqual(report["baseline_mean"], 0.5)
        self.assertAlmostEqual(report["mean_delta"], 0.25 / 3)
        self.assertEqual(report["largest_changes"], [
            {"sample_id": "a", "baseline": 0.0, "candidate": 0.5, "delta": 0.5}
        ])

    def test_ambiguous_or_unusable_pairs_fail(self):
        base = result("one", [("a", 0.5)])
        other = result("two", [("a", 1.0)])
        mismatch = result("two", [("a", 0.5)])
        mismatch["metadata"]["dataset_name"] = "other pages"
        for invalid in [
            [base, other, other], [base, mismatch],
            [base, result("two", [("a", None), ("a", 1.0)])],
            [base, result("two", [("b", 0.5)])],
            [base, result("two", [("a", float("nan"))])],
        ]:
            with self.subTest(results=invalid), self.assertRaises(ValueError):
                compare_page_scores(invalid, "one", "two", "text_edit")
