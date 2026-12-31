"""Compare two extractors on pages where both have a valid score."""

import argparse
import json
import math
from pathlib import Path
from statistics import mean


def _scores(result, metric):
    seen = set()
    scores = {}
    for row in result["sample_results"]:
        sample_id = row["sample_id"]
        if not isinstance(sample_id, (str, int)) or isinstance(sample_id, bool) or sample_id == "":
            raise ValueError("Each page needs a non-empty sample_id")
        if sample_id in seen:
            raise ValueError(f"Duplicate sample_id: {sample_id!r}")
        seen.add(sample_id)
        entry = row.get("metrics", {}).get(metric)
        if not row.get("extraction_success", True) or not entry or not entry.get("success"):
            continue
        score = entry.get("score")
        if type(score) not in (float, int) or not math.isfinite(score):
            raise ValueError(f"Invalid {metric} score for sample {sample_id!r}")
        scores[sample_id] = score
    return scores


def compare_page_scores(results, baseline, candidate, metric, limit=10):
    """Pair successful page scores by ID and show the largest absolute deltas."""
    if baseline == candidate or limit < 0:
        raise ValueError("Choose two different extractors and a non-negative limit")

    def find(name):
        matches = [r for r in results if r["metadata"]["extractor_name"] == name]
        if len(matches) != 1:
            raise ValueError(f"Expected one result for {name!r}, found {len(matches)}")
        return matches[0]

    first, second = find(baseline), find(candidate)
    dataset = first["metadata"]["dataset_name"]
    if dataset != second["metadata"]["dataset_name"]:
        raise ValueError("Cannot pair results from different datasets")
    before, after = _scores(first, metric), _scores(second, metric)
    pairs = [
        {"sample_id": key, "baseline": value, "candidate": after[key], "delta": after[key] - value}
        for key, value in before.items() if key in after
    ]
    if not pairs:
        raise ValueError(f"No shared samples with successful {metric!r} scores")
    deltas = [pair["delta"] for pair in pairs]
    return {
        "dataset": dataset,
        "metric": metric,
        "baseline": baseline,
        "candidate": candidate,
        "paired": len(pairs),
        "baseline_only_scored": len(before) - len(pairs),
        "candidate_only_scored": len(after) - len(pairs),
        "baseline_mean": mean(pair["baseline"] for pair in pairs),
        "candidate_mean": mean(pair["candidate"] for pair in pairs),
        "mean_delta": mean(deltas),
        "higher": sum(delta > 0 for delta in deltas),
        "lower": sum(delta < 0 for delta in deltas),
        "equal": deltas.count(0),
        "largest_changes": sorted(
            (pair for pair in pairs if pair["delta"]),
            key=lambda pair: (-abs(pair["delta"]), str(pair["sample_id"])),
        )[:limit],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, help="JSON from examples/multi_extractor_compare.py")
    parser.add_argument("baseline", help="Baseline extractor name")
    parser.add_argument("candidate", help="Candidate extractor name")
    parser.add_argument("--metric", required=True, help="Page metric, e.g. text_edit")
    parser.add_argument("--limit", type=int, default=10, help="Maximum changed pages to show")
    args = parser.parse_args()
    try:
        results = json.loads(args.results.read_text(encoding="utf-8-sig"))
        report = compare_page_scores(results, args.baseline, args.candidate, args.metric, args.limit)
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(f"Cannot compare results: {error}")


if __name__ == "__main__":
    main()
