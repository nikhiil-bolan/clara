"""Offline, abstention-aware metrics for CLARA detector evaluation.

Use independently labeled, representative evaluation records. These metrics do
not calibrate Claude scores or establish authorship in an individual case.
"""
from collections.abc import Iterable, Mapping

LABELS = ("ai", "human")
PREDICTIONS = ("ai", "human", "mixed", "uncertain")


def evaluate_detector_records(records: Iterable[Mapping[str, str]]) -> dict:
    confusion = {actual: {predicted: 0 for predicted in (*LABELS, "abstain")} for actual in LABELS}
    total = covered = correct = 0
    for index, record in enumerate(records, start=1):
        actual = record.get("true_label")
        predicted = record.get("predicted_label")
        if actual not in LABELS:
            raise ValueError(f"Record {index}: true_label must be ai or human.")
        if predicted not in PREDICTIONS:
            raise ValueError(f"Record {index}: predicted_label is invalid.")
        total += 1
        bucket = predicted if predicted in LABELS else "abstain"
        confusion[actual][bucket] += 1
        if bucket != "abstain":
            covered += 1
            correct += int(actual == predicted)

    if not total:
        raise ValueError("At least one labeled evaluation record is required.")
    per_class = {}
    f1_values = []
    for label in LABELS:
        tp = confusion[label][label]
        fp = sum(confusion[other][label] for other in LABELS if other != label)
        fn = sum(confusion[label][other] for other in (*LABELS, "abstain") if other != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4), "support": sum(confusion[label].values())}
        f1_values.append(f1)
    return {
        "records": total,
        "coverage": round(covered / total, 4),
        "selective_accuracy": round(correct / covered, 4) if covered else None,
        "accuracy_including_abstentions_as_incorrect": round(correct / total, 4),
        "macro_f1": round(sum(f1_values) / len(f1_values), 4),
        "per_class": per_class,
        "confusion_matrix": confusion,
        "warning": "Offline dataset metrics only. They do not calibrate detector scores or prove authorship.",
    }
