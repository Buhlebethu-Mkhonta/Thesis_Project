# Formal v3 offline landing-zone safety results

## Scope

The emergency descent and detector inference occurred live in the 54 frozen runs. The binary safe/unsafe assessment was deterministic offline post-processing and did not control PX4. Prediction was completed before clear/blocked labels were opened for scoring.

## Overall run-level results

| Runs | TP | TN | FP | FN | Accuracy | Unsafe recall | Safe specificity | Balanced accuracy |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 54 | 23 | 26 | 1 | 4 | 90.7% | 85.2% | 96.3% | 90.7% |

A false safe is an unsafe/blocked run predicted safe (FN). A false unsafe is a safe/clear run predicted unsafe (FP).

## Results by visual condition

| Visual condition | Runs | TP | TN | FP | FN | Accuracy | Unsafe recall | Safe specificity |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| low_light | 18 | 9 | 8 | 1 | 0 | 94.4% | 100.0% | 88.9% |
| nominal | 18 | 9 | 9 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| reduced_visibility | 18 | 5 | 9 | 0 | 4 | 77.8% | 55.6% | 100.0% |

## Misclassified runs and recorded evidence

| Outcome | Run | First unsafe frame | Evidence interpretation |
|---|---|---:|---|
| FP | `formal_v3_low_light_medium_clear_seed_1002_a01` | 29 | unsafe_trigger_includes_unmatched_false_positive |
| FN | `formal_v3_reduced_visibility_high_blocked_seed_1002_a01` | none | designated_blocker_never_matched |
| FN | `formal_v3_reduced_visibility_high_blocked_seed_1003_a01` | none | designated_blocker_never_matched |
| FN | `formal_v3_reduced_visibilty_low_blocked_seed_1001_a01` | none | designated_blocker_never_matched |
| FN | `formal_v3_reduced_visibilty_low_blocked_seed_1003_a01` | none | designated_blocker_never_matched |

The machine-readable `error_evidence.csv` retains the triggering prediction/match rows and designated-blocker match counts. `input_manifest.csv` records SHA-256 checksums for every analysis or raw evidence file read by this report.

## Interpretation boundary

These are descriptive results from three repetitions per exact condition. They support comparison within this frozen simulation matrix but do not justify broad claims about real-world operational safety. The designated blocker was a person in all blocked scenarios; vehicles were evaluated as detector objects but not as the designated blocker.

Source safety-analysis commit: `bf28ef7bb07f95999cc8fb9b67ec248b5abc974d`.
