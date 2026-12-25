import importlib.util
import math
import unittest

from webmainbench.metrics import BLEUMetric


@unittest.skipUnless(importlib.util.find_spec("nltk"), "requires the nlp extra")
class BLEUOrderTest(unittest.TestCase):
    def test_configured_order_controls_the_score(self):
        # Same length, three matching unigrams and two matching bigrams.
        for order, expected in [(1, 3 / 4), (2, math.sqrt(0.5))]:
            with self.subTest(order=order):
                metric = BLEUMetric("bleu", {"max_n": order})
                result = metric.calculate("a b c x", "a b c d")
                self.assertTrue(result.success)
                self.assertEqual(result.details["max_n"], order)
                self.assertAlmostEqual(result.score, expected)

    def test_default_order_matches_bleu_four(self):
        from nltk.translate.bleu_score import SmoothingFunction, sentence_bleu

        expected = sentence_bleu(
            [list("abcd")], list("abcx"), smoothing_function=SmoothingFunction().method1
        )
        self.assertAlmostEqual(BLEUMetric("bleu").calculate("a b c x", "a b c d").score, expected)

    def test_order_must_be_a_positive_integer(self):
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "max_n"):
                BLEUMetric("bleu", {"max_n": value})
