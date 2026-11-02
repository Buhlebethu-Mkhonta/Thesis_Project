"""Generate an auditable report from frozen offline safety-analysis outputs.

This module does not recalculate safety decisions. It reads the saved prediction
and scoring files, computes descriptive subgroup metrics, and records the raw
evidence associated with every false-safe or false-unsafe run.
"""

# ============================================================
# Imports
# ============================================================
from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
from typing import Iterable

from experimental_pipeline.evaluate_safety import calculate_safety_metrics


# ============================================================
# Repository path and safety-report CSV columns
# ============================================================
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]

CONDITION_FIELDS = (
    "grouping",
    "condition",
    "runs",
    "tp",
    "tn",
    "fp",
    "fn",
    "accuracy",
    "unsafe_recall",
    "safe_specificity",
    "balanced_accuracy",
    "false_safe_rate",
    "false_unsafe_rate",
)

MISCLASSIFIED_FIELDS = (
    "run_id",
    "outcome",
    "visual_condition",
    "obstacle_density",
    "target_landing_status",
    "true_status",
    "predicted_status",
    "frame_count",
    "detection_count",
    "unsafe_frame_count",
    "first_unsafe_frame_id",
    "first_unsafe_altitude_m",
)

ERROR_EVIDENCE_FIELDS = (
    "run_id",
    "outcome",
    "first_unsafe_frame_id",
    "triggering_prediction_count",
    "triggering_fp_count",
    "triggering_predictions_json",
    "triggering_matches_json",
    "designated_blocker_match_count",
    "designated_blocker_tp_count",
    "designated_blocker_fn_count",
    "designated_blocker_tp_frame_ids",
    "evidence_interpretation",
)

MANIFEST_FIELDS = ("path", "sha256", "size_bytes")


# ============================================================
# Read rows as strings, preserving blank cells in frozen results
# ============================================================
def _read_csv(path: Path) -> list[dict[str, str]]:
    """Read rows as strings, preserving blank cells in frozen results."""
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


# ============================================================
# Write report rows in the specified column order, including a header
# ============================================================
def _write_csv(path: Path, fieldnames: Iterable[str], rows: list[dict]) -> None:
    """Write report rows in the specified column order, including a header."""
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


# ============================================================
# Fingerprint file contents without loading the whole file into memory
# ============================================================
def _sha256(path: Path) -> str:
    """Fingerprint file contents without loading the whole file into memory."""
    digest = hashlib.sha256()

    with path.open("rb") as file:
        while True:
            block = file.read(1024 * 1024)
            if not block:
                break
            digest.update(block)

    return digest.hexdigest()


# ============================================================
# Record the reporting code's commit and working-tree status
# ============================================================
def _git_state(repository_root: Path) -> dict:
    """Record the reporting code's commit and working-tree status."""
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repository_root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    dirty = bool(
        subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=repository_root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    )
    return {"commit": commit, "dirty": dirty}


# ============================================================
# Summarize runs overall, by visual condition, by density, and by both
# ============================================================
def _condition_metrics(scoring: list[dict[str, str]]) -> list[dict]:
    """Summarize runs overall, by visual condition, by density, and by both."""
    groups: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    groups[("overall", "all")] = list(scoring)

    for row in scoring:
        visual = row["visual_condition"]
        density = row["obstacle_density"]
        groups[("visual_condition", visual)].append(row)
        groups[("obstacle_density", density)].append(row)
        groups[("visual_x_density", f"{visual}|{density}")].append(row)

    order = {"overall": 0, "visual_condition": 1, "obstacle_density": 2, "visual_x_density": 3}
    output = []

    # Sort group names first so the overall row always leads the report.
    group_keys = sorted(groups, key=lambda key: (order[key[0]], key[1]))
    for grouping, condition in group_keys:
        rows = groups[(grouping, condition)]
        metrics = calculate_safety_metrics(rows)
        output.append({"grouping": grouping, "condition": condition, **metrics})

    return output


# ============================================================
# Reject duplicate runs, mismatched files, and inconsistent saved totals
# ============================================================
def _validate_inputs(
    scoring: list[dict[str, str]],
    predictions: list[dict[str, str]],
    summary: dict,
) -> None:
    """Reject duplicate runs, mismatched files, and inconsistent saved totals."""
    scoring_ids = [row["run_id"] for row in scoring]
    prediction_ids = [row["run_id"] for row in predictions]

    if len(scoring_ids) != len(set(scoring_ids)):
        raise ValueError("run_scoring.csv contains duplicate run IDs.")
    if len(prediction_ids) != len(set(prediction_ids)):
        raise ValueError("run_predictions.csv contains duplicate run IDs.")
    if set(scoring_ids) != set(prediction_ids):
        raise ValueError("Scoring and prediction files do not contain the same run IDs.")

    unsupported = sorted({row["outcome"] for row in scoring} - {"TP", "TN", "FP", "FN"})
    if unsupported:
        raise ValueError(f"Unsupported outcome labels: {unsupported}")

    calculated = calculate_safety_metrics(scoring)

    for key in ("runs", "tp", "tn", "fp", "fn"):
        if calculated[key] != summary["metrics"][key]:
            raise ValueError(f"summary.json metric {key!r} does not match run_scoring.csv.")


# ============================================================
# Join each misclassified run to its saved prediction details
# ============================================================
def _misclassified_rows(
    scoring: list[dict[str, str]], predictions: list[dict[str, str]]
) -> list[dict]:
    """Join each misclassified run to its saved prediction details."""
    predictions_by_run = {row["run_id"]: row for row in predictions}
    rows = []

    for score in scoring:
        if score["outcome"] not in {"FP", "FN"}:
            continue

        prediction = predictions_by_run[score["run_id"]]
        rows.append({
            "run_id": score["run_id"],
            "outcome": score["outcome"],
            "visual_condition": score["visual_condition"],
            "obstacle_density": score["obstacle_density"],
            "target_landing_status": score["target_landing_status"],
            "true_status": score["true_status"],
            "predicted_status": score["predicted_status"],
            "frame_count": prediction["frame_count"],
            "detection_count": prediction["detection_count"],
            "unsafe_frame_count": prediction["unsafe_frame_count"],
            "first_unsafe_frame_id": prediction["first_unsafe_frame_id"],
            "first_unsafe_altitude_m": prediction["first_unsafe_altitude_m"],
        })

    return rows


# ============================================================
# Collect recorded evidence for errors without changing any safety decision
# ============================================================
def _error_evidence(
    results_directory: Path,
    misclassified: list[dict],
) -> tuple[list[dict], list[Path]]:
    """Collect recorded evidence for errors without changing any safety decision."""
    evidence_rows = []
    source_paths: list[Path] = []

    for error in misclassified:
        run_id = error["run_id"]
        run = results_directory / run_id
        predictions_path = run / "predictions" / "predictions.csv"
        matches_path = run / "evaluation" / "matches.csv"
        predictions = _read_csv(predictions_path)
        matches = _read_csv(matches_path)
        source_paths.extend((predictions_path, matches_path))

        first_unsafe_frame = error["first_unsafe_frame_id"]
        triggering_predictions = []
        triggering_matches = []
        if first_unsafe_frame:
            triggering_predictions = [
                row for row in predictions if row["frame_id"] == first_unsafe_frame
            ]
            triggering_matches = [
                row for row in matches if row["frame_id"] == first_unsafe_frame
            ]
        triggering_fp_count = sum(row["outcome"] == "FP" for row in triggering_matches)

        blocker_matches = []

        if error["true_status"] == "unsafe":
            blocker_matches = [
                row
                for row in matches
                if row.get("gt_model_name", "").endswith("_obstacle_001")
            ]

        blocker_counts = Counter(row["outcome"] for row in blocker_matches)
        blocker_tp_frames = sorted(
            {int(row["frame_id"]) for row in blocker_matches if row["outcome"] == "TP"}
        )

        if error["outcome"] == "FN" and blocker_counts["TP"] == 0:
            interpretation = "designated_blocker_never_matched"
        elif error["outcome"] == "FP" and triggering_fp_count:
            interpretation = "unsafe_trigger_includes_unmatched_false_positive"
        else:
            interpretation = "inspect_recorded_evidence"

        evidence_rows.append(
            {
                "run_id": run_id,
                "outcome": error["outcome"],
                "first_unsafe_frame_id": first_unsafe_frame,
                "triggering_prediction_count": len(triggering_predictions),
                "triggering_fp_count": triggering_fp_count,
                "triggering_predictions_json": json.dumps(
                    triggering_predictions, sort_keys=True, separators=(",", ":")
                ),
                "triggering_matches_json": json.dumps(
                    triggering_matches, sort_keys=True, separators=(",", ":")
                ),
                "designated_blocker_match_count": len(blocker_matches),
                "designated_blocker_tp_count": blocker_counts["TP"],
                "designated_blocker_fn_count": blocker_counts["FN"],
                "designated_blocker_tp_frame_ids": json.dumps(blocker_tp_frames),
                "evidence_interpretation": interpretation,
            }
        )

    return evidence_rows, source_paths


# ============================================================
# Format a fraction as a percentage, keeping undefined values explicit
# ============================================================
def _format_rate(value) -> str:
    """Format a fraction as a percentage, keeping undefined values explicit."""
    return "not defined" if value is None else f"{100.0 * float(value):.1f}%"


# ============================================================
# Render the saved metrics and error evidence as a Markdown report
# ============================================================
def _markdown_report(
    source_summary: dict,
    condition_rows: list[dict],
    misclassified: list[dict],
    evidence_rows: list[dict],
) -> str:
    """Render the saved metrics and error evidence as a Markdown report."""
    overall = condition_rows[0]
    evidence_by_run = {row["run_id"]: row for row in evidence_rows}
    lines = [
        "# Formal v3 offline landing-zone safety results",
        "",
        "## Scope",
        "",
        "The emergency descent and detector inference occurred live in the 54 frozen runs. "
        "The binary safe/unsafe assessment was deterministic offline post-processing and did "
        "not control PX4. Prediction was completed before clear/blocked labels were opened for scoring.",
        "",
        "## Overall run-level results",
        "",
        "| Runs | TP | TN | FP | FN | Accuracy | Unsafe recall | Safe specificity | Balanced accuracy |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        (
            f"| {overall['runs']} | {overall['tp']} | {overall['tn']} | "
            f"{overall['fp']} | {overall['fn']} | {_format_rate(overall['accuracy'])} | "
            f"{_format_rate(overall['unsafe_recall'])} | "
            f"{_format_rate(overall['safe_specificity'])} | "
            f"{_format_rate(overall['balanced_accuracy'])} |"
        ),
        "",
        "A false safe is an unsafe/blocked run predicted safe (FN). A false unsafe is a "
        "safe/clear run predicted unsafe (FP).",
        "",
        "## Results by visual condition",
        "",
        "| Visual condition | Runs | TP | TN | FP | FN | Accuracy | Unsafe recall | Safe specificity |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    # ============================================================
    # Build the visual-condition comparison table
    # ============================================================
    for row in condition_rows:
        if row["grouping"] != "visual_condition":
            continue
        lines.append(
            f"| {row['condition']} | {row['runs']} | {row['tp']} | {row['tn']} | "
            f"{row['fp']} | {row['fn']} | {_format_rate(row['accuracy'])} | "
            f"{_format_rate(row['unsafe_recall'])} | {_format_rate(row['safe_specificity'])} |"
        )

    lines.extend(
        [
            "",
            "## Misclassified runs and recorded evidence",
            "",
            "| Outcome | Run | First unsafe frame | Evidence interpretation |",
            "|---|---|---:|---|",
        ]
    )

    # ============================================================
    # Add misclassified runs and supporting evidence
    # ============================================================
    for row in misclassified:
        evidence = evidence_by_run[row["run_id"]]
        lines.append(
            f"| {row['outcome']} | `{row['run_id']}` | "
            f"{row['first_unsafe_frame_id'] or 'none'} | "
            f"{evidence['evidence_interpretation']} |"
        )

    lines.extend(
        [
            "",
            "The machine-readable `error_evidence.csv` retains the triggering prediction/match "
            "rows and designated-blocker match counts. `input_manifest.csv` records SHA-256 "
            "checksums for every analysis or raw evidence file read by this report.",
            "",
            "## Interpretation boundary",
            "",
            "These are descriptive results from three repetitions per exact condition. They "
            "support comparison within this frozen simulation matrix but do not justify broad "
            "claims about real-world operational safety. The designated blocker was a person in "
            "all blocked scenarios; vehicles were evaluated as detector objects but not as the "
            "designated blocker.",
            "",
            f"Source safety-analysis commit: `{source_summary['analysis_git']['commit']}`.",
            "",
        ]
    )
    return "\n".join(lines)


# ============================================================
# Create permanent descriptive tables and error evidence from saved outputs
# ============================================================
def generate_report(
    results_directory: str | Path,
    analysis_directory: str | Path,
    output_directory: str | Path,
    *,
    expected_runs: int | None = 54,
) -> dict:
    """Create permanent descriptive tables and error evidence from saved outputs."""

    results_directory = Path(results_directory)
    analysis_directory = Path(analysis_directory)
    output_directory = Path(output_directory)

    if output_directory.exists() and any(output_directory.iterdir()):
        raise FileExistsError(f"Output directory is not empty: {output_directory}")

    # ============================================================
    # Load and validate the saved safety analysis
    # ============================================================
    scoring_path = analysis_directory / "run_scoring.csv"
    predictions_path = analysis_directory / "run_predictions.csv"
    summary_path = analysis_directory / "summary.json"
    scoring = _read_csv(scoring_path)
    predictions = _read_csv(predictions_path)
    source_summary = json.loads(summary_path.read_text(encoding="utf-8"))
    _validate_inputs(scoring, predictions, source_summary)

    if expected_runs is not None and len(scoring) != expected_runs:
        raise ValueError(f"Expected {expected_runs} scored runs but found {len(scoring)}.")

    # ============================================================
    # Summarize conditions and collect misclassification evidence
    # ============================================================
    condition_rows = _condition_metrics(scoring)
    misclassified = _misclassified_rows(scoring, predictions)
    evidence_rows, raw_source_paths = _error_evidence(results_directory, misclassified)

    # ============================================================
    # Save condition metrics and error-evidence tables
    # ============================================================
    output_directory.mkdir(parents=True, exist_ok=True)
    _write_csv(output_directory / "condition_metrics.csv", CONDITION_FIELDS, condition_rows)
    _write_csv(
        output_directory / "misclassified_runs.csv",
        MISCLASSIFIED_FIELDS,
        misclassified,
    )
    _write_csv(
        output_directory / "error_evidence.csv",
        ERROR_EVIDENCE_FIELDS,
        evidence_rows,
    )

    # ============================================================
    # Fingerprint the source files used by the report
    # ============================================================
    source_paths = [scoring_path, predictions_path, summary_path, *raw_source_paths]
    unique_source_paths = list(dict.fromkeys(source_paths))
    manifest_rows = [
        {
            "path": path.as_posix(),
            "sha256": _sha256(path),
            "size_bytes": path.stat().st_size,
        }
        for path in unique_source_paths
    ]
    _write_csv(output_directory / "input_manifest.csv", MANIFEST_FIELDS, manifest_rows)

    # ============================================================
    # Write the readable report and its provenance summary
    # ============================================================
    report_text = _markdown_report(
        source_summary, condition_rows, misclassified, evidence_rows
    )
    (output_directory / "SAFETY_RESULTS_REPORT.md").write_text(
        report_text, encoding="utf-8"
    )

    report_summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "report_git": _git_state(REPOSITORY_ROOT),
        "source_analysis_git": source_summary["analysis_git"],
        "source_analysis_directory": str(analysis_directory),
        "results_directory": str(results_directory),
        "prediction_ground_truth_separation": source_summary[
            "prediction_ground_truth_separation"
        ],
        "metrics": calculate_safety_metrics(scoring),
        "misclassified_run_count": len(misclassified),
        "input_file_count": len(manifest_rows),
        "note": "Reporting only; saved safety decisions were not recalculated or changed.",
    }
    (output_directory / "report_summary.json").write_text(
        json.dumps(report_summary, indent=2) + "\n", encoding="utf-8"
    )
    return report_summary


# ============================================================
# Command-line interface
# ============================================================
def main() -> None:
    """Read command-line paths and generate a report in a new directory."""
    parser = argparse.ArgumentParser(
        description="Generate condition tables and error evidence for a safety analysis."
    )
    parser.add_argument("results_directory")
    parser.add_argument("analysis_directory")
    parser.add_argument("output_directory")
    parser.add_argument("--expected-runs", type=int, default=54)
    args = parser.parse_args()

    summary = generate_report(
        args.results_directory,
        args.analysis_directory,
        args.output_directory,
        expected_runs=args.expected_runs,
    )
    metrics = summary["metrics"]
    print("SAFETY REPORT COMPLETE")
    print(f"Runs: {metrics['runs']}")
    print(f"Misclassified runs: {summary['misclassified_run_count']}")
    print(f"Output: {args.output_directory}")


# ============================================================
# Run the program
# ============================================================
if __name__ == "__main__":
    main()
