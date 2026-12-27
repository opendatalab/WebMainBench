import unittest

from webmainbench.metrics import MetricCalculator, MetricResult


class MetricSummaryTest(unittest.TestCase):
    def test_composite_is_not_an_extra_metric(self):
        calculator = MetricCalculator()
        rows = [
            {
                "a": MetricResult("a", 1.0),
                "b": MetricResult("b", 1.0),
                "overall": MetricResult("overall", 1.0),
            },
            {
                "a": MetricResult("a", 0.0),
                "b": MetricResult.create_error_result("b", "missing"),
                "overall": MetricResult("overall", 0.0),
            },
        ]
        summary = calculator.get_summary(calculator.aggregate_results(rows))
        self.assertEqual(summary["successful_metrics"], 2)
        self.assertEqual(summary["failed_metrics"], 0)
        self.assertEqual(summary["metric_scores"]["overall"], 0.5)
        self.assertEqual(summary["overall_score"], 0.75)

    def test_composite_failure_is_not_an_extra_failure(self):
        calculator = MetricCalculator()
        summary = calculator.get_summary({
            name: MetricResult.create_error_result(name, "missing")
            for name in ("a", "overall")
        })
        self.assertEqual(summary["failed_metrics"], 1)
        self.assertEqual(summary["successful_metrics"], 0)
        self.assertEqual(summary["overall_score"], 0.0)
