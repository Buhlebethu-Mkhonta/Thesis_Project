# Safety Results Reporting Protocol

## Purpose

The reporting command converts the frozen files in `results/safety_analysis_v1`
into thesis-ready descriptive tables and permanent error evidence. It does not
recalculate or alter any safe/unsafe prediction.

## Required inputs

- the original formal-run directory (`results`);
- `results/safety_analysis_v1/run_predictions.csv`;
- `results/safety_analysis_v1/run_scoring.csv`; and
- `results/safety_analysis_v1/summary.json`.

Raw predictions and detection matches are read only for the runs already marked
FP or FN. They explain the recorded error after scoring; they cannot change the
prediction or outcome.

## Generated outputs

- `condition_metrics.csv`: overall, visual-condition, obstacle-density, and
  visual-by-density descriptive run-level metrics;
- `misclassified_runs.csv`: the complete FP/FN list joined with run-decision
  details;
- `error_evidence.csv`: recorded detection/match evidence for each error;
- `input_manifest.csv`: SHA-256 and size of every source file read;
- `report_summary.json`: provenance and overall metrics; and
- `SAFETY_RESULTS_REPORT.md`: a concise thesis-ready narrative and tables.

The report must be written to a new, empty output directory. Existing analysis
outputs are never overwritten.

Run the reporting stage from the repository root after committing the reporting
code:

```bash
uv run python -m experimental_pipeline.report_safety \
    results \
    results/safety_analysis_v1 \
    analysis/results/formal_v3_safety_v1/safety_report
```

The retained report is stored at
`analysis/results/formal_v3_safety_v1/safety_report`. The byte-identical copy
formerly at `results/safety_report_v1` was removed during directory cleanup.
The command above documents the retained output location; because that directory
already contains the frozen report, choose a new, empty output directory when
rerunning it. Original safety-analysis input paths remain unchanged.

## Interpretation

FP/FN evidence is diagnostic and is generated after the blind prediction and
ground-truth scoring stages. The run remains the unit of analysis. Subgroup
results are descriptive because only three repetitions exist for each exact
experimental condition.
