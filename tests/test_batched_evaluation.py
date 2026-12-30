import json
from types import SimpleNamespace

import pytest

from webmainbench.evaluator.evaluator import Evaluator
from webmainbench.evaluator.main_html_evaluator import MainHTMLEvaluator


def make_input(path, count):
    with path.open("w", encoding="utf-8") as stream:
        for i in range(count):
            row = dict(id=str(i), html="page", groundtruth_content="text", content_type="article")
            stream.write(json.dumps(row) + "\n")


def evaluate_sample(sample, extractor):
    index = int(sample.id)
    if index == 5:
        raise RuntimeError("network error")
    if index % 100 == 0:
        return dict(sample_id=sample.id, extraction_success=False, extraction_error="timeout", metrics={})
    score = 1.0 if index < 1000 else 0.0
    return dict(sample_id=sample.id, extraction_success=True, metrics={
        "text_edit": {"success": True, "score": score},
        "code_edit": {"success": index % 3 == 0, "score": score},
        "human_rouge_n": {"success": True, "score": score},
        "convert_rouge_n": {"success": index % 3 == 0, "score": score},
    })


def evaluate(path, batch_size, output, cls=Evaluator, sample_fn=evaluate_sample, **kwargs):
    # Exercise both evaluators with deterministic scores and real JSONL I/O.
    evaluator = cls.__new__(cls)
    evaluator.metric_config = {}
    evaluator._evaluate_sample = sample_fn
    extractor = SimpleNamespace(name="fixture", get_config=lambda: {})
    return evaluator.evaluate_batched(path, extractor, batch_size=batch_size, output_file=output, **kwargs)


@pytest.mark.parametrize("cls", [Evaluator, MainHTMLEvaluator])
@pytest.mark.parametrize("batch_size", [17, 1001, 2000])
def test_flush_boundaries_preserve_every_row_and_global_scores(tmp_path, cls, batch_size):
    source = tmp_path / "samples.jsonl"
    make_input(source, 1021)
    output = tmp_path / "results.jsonl"
    result = evaluate(source, batch_size, output, cls)
    reference = evaluate(source, 50, None, cls)
    errors = result.error_analysis
    assert errors["total_samples"] == result.total_samples == 1021
    assert errors["common_errors"] == {"network": 1, "timeout": 11}
    assert errors["failed_count"] == 12
    assert errors["success_rate"] == pytest.approx(1009 / 1021)
    assert len(errors["sample_errors"]) == 10
    assert result.overall_metrics == reference.overall_metrics
    metric = "text_edit" if cls is Evaluator else "human_rouge_n"
    assert result.overall_metrics[metric] == pytest.approx(989 / 1009)
    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert [row["sample_id"] for row in rows] == [str(i) for i in range(1021)]
    assert rows[5]["extraction_error"] == "network error"
    assert rows == reference.sample_results
    assert result.sample_results == []


def test_short_filtered_and_empty_runs_replace_previous_output(tmp_path):
    source, output = tmp_path / "input.jsonl", tmp_path / "out" / "result.jsonl"
    make_input(source, 27)
    result = evaluate(source, 3, output, max_samples=7, categories=["article"])
    assert result.total_samples == len(result.sample_results) == 7
    assert len(output.read_text(encoding="utf-8").splitlines()) == 7
    empty = evaluate(source, 4, output, categories=["missing"])
    assert empty.overall_metrics == {}
    assert empty.error_analysis["total_samples"] == 0
    assert output.read_bytes() == b""


@pytest.mark.parametrize("count", [1000, 1001])
def test_in_memory_limit_does_not_truncate_the_file(tmp_path, count):
    source, output = tmp_path / "samples.jsonl", tmp_path / "results.jsonl"
    make_input(source, count)
    result = evaluate(source, 50, output)
    assert len(result.sample_results) == (count if count == 1000 else 0)
    assert len(output.read_text(encoding="utf-8").splitlines()) == count


def test_output_failure_preserves_previous_run_and_input(tmp_path):
    source, output = tmp_path / "input.jsonl", tmp_path / "report.jsonl"
    make_input(source, 10)
    original = source.read_bytes()
    output.write_text("previous", encoding="utf-8")

    def invalid_result(sample, extractor):
        row = evaluate_sample(sample, extractor)
        if sample.id == "8":
            row["bad"] = object()
        return row

    with pytest.raises(TypeError):
        evaluate(source, 2, output, sample_fn=invalid_result)
    assert output.read_text(encoding="utf-8") == "previous"
    assert set(tmp_path.iterdir()) == {source, output}
    with pytest.raises(ValueError):
        evaluate(source, 2, source)
    assert source.read_bytes() == original
