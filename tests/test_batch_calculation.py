import pytest

from webmainbench.metrics.text_metrics import EditDistanceMetric


@pytest.mark.parametrize(
    "predictions, references",
    [
        (["same"], ["same", "missing"]),
        (["same", "extra"], ["same"]),
        ([], ["missing"]),
    ],
)
def test_batch_rejects_unpaired_inputs(predictions, references):
    metric = EditDistanceMetric("edit")
    with pytest.raises(ValueError, match="same length"):
        metric.batch_calculate(predictions, references)


def test_batch_preserves_pair_order_and_empty_batches():
    metric = EditDistanceMetric("edit")
    results = metric.batch_calculate(["abc", "abc"], ["abc", "ab"])
    assert [item.score for item in results] == [
        metric.calculate("abc", "abc").score,
        metric.calculate("abc", "ab").score,
    ]
    assert metric.batch_calculate([], []) == []
