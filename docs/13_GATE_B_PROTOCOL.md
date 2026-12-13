# Gate B evaluation protocol

Anton Thai approved the Gate A cohort and event-at-start assumption. This protocol fixes the model comparison, probability calibration, operating policy and release check before any test scoring. The target is at least 600 seconds of logged downtime in `[T,T+1h)` on an eligible machine. Continued stops can satisfy the target.

## Time partitions

- The fixed training, calibration, threshold-selection and test periods follow the Gate A split manifest. A label is available for a modeling period only when its entire target hour ends inside that period, including an exclusive endpoint equal to its cutoff.
- Expanding folds validate from 1 November through 31 December 2020, from 1 January through 28 February 2021, and from 1 March through 30 April 2021. Each fold fits on earlier eligible, labeled origins. Gapped machine histories can leave individual machines absent from a fold's validation period. Both classes must be represented in each pooled fold.
- May–June 2021 fits one fleet-wide sigmoid per fitted model and persistence score. July–August 2021 sets the policy. September 2021 through 2 January 2022 is the final test. Earlier observations can contribute to features at split boundaries if they precede `T`.

## Candidates and selection

The prevalence baseline is the applicable training mean. Persistence uses prior-hour downtime divided by 3,600 seconds as a continuous score. The fixed persistence rule alerts at 600 observed downtime seconds in the preceding hour. The continuous score is also sigmoid-calibrated for Brier and common-policy comparisons. Fits and metrics share the same labeled origins, and unknown labels stay in separate coverage counts.

Regularized logistic regression uses fold-fitted median values, missing flags, standardization and one-hot categories. XGBoost uses CPU histogram training, native numeric missing values and fold-fitted categories. Each family compares recent-hour and trailing features, pooled and machine-ID variants, and two settings for regularization or tree complexity. All splits and random operations use the fixed settings recorded in the lock. The compact inputs reflect operating mix, stop persistence, recurrence, alarms and observation quality. Raw counters, publish-hour aggregates, target metadata and absolute timestamps are outside the candidate feature set.

Select the largest mean average precision across the three training folds. The deterministic tie order favors logistic, recent features, pooled inputs and the first setting. Select each comparator family's best configuration using the same training folds. Fit the final estimators once on the training period. Apply sigmoid calibration to native margins with a fixed weak regularization setting. Review raw and calibrated scores on the policy period. The selection rule has no validation or test reselection step.

For leave-one-machine-out transfer, repeat fold selection with the other four machines, use pooled features, calibrate on those four in May–June and choose a threshold on those four in July–August. Score the excluded machine only in the final period. This avoids selecting hyperparameters or calibrators from its labels.

## Policy and utility criteria

Choose the highest-recall calibrated cutoff with at most **10 false alerts per 100 eligible, labeled hours** in July–August. Resolve recall ties using precision and then the higher cutoff. Include a no-alert policy when the validation period has no feasible cutoff that captures a positive. Report predictions for every eligible origin, then evaluate known labels. Report false-alert burden with the labeled denominator and unknown future labels with the past-eligible denominator.

The proposed utility gate passes if the selected model exceeds both baselines in test average precision, its calibrated Brier score is no worse than prevalence, and the frozen threshold achieves at least **20% recall** at no more than **10 false alerts per 100 eligible, labeled hours** on test. One in five positives is the fixed Gate B interpretation of nontrivial recall. The owner can decide another cost or workload policy for a later experiment with a new holdout. If any criterion fails, the recommendation is a transparent benchmark and anomaly/evidence explorer.

## Held-out evidence

Report fleet and machine metrics, unweighted machine macro averages, monthly performance and strata for ongoing downtime, another known state and unknown state immediately before the origin. Compute 95% percentile intervals with 400 paired resamples of nonempty seven-day UTC blocks within each machine, anchored to the Unix epoch. This reflects within-block time dependence and has limited support for rare machine-period strata.

Use grouped permutation on the held-out cohort. Keep each group's variables together and permute within machine, with machine identity permuted across origins if selected. Fit the local explanation reference on training only. Use native TreeSHAP in raw margin for XGBoost and exact additive contributions relative to the transformed training mean for logistic. Verify the displayed contributions sum to each raw margin, and store the calibrated probability separately. State and alarm context for examples ends at the prediction origin. [XGBoost prediction API](https://xgboost.readthedocs.io/en/release_3.2.0/python/python_api.html#xgboost.Booster.predict)

Fit a separate Isolation Forest on all past-eligible training origins with numeric features and training-fitted medians. Tune its illustrative cutoff at the upper five percent of July–August eligible scores. Score direction is higher for more unusual feature combinations. Report flag rate, stability, sample evidence and overlap with known downtime burden. Verified anomaly labels are unavailable.

## Audit trail

The fit command reads only the first three roles. It writes the candidate grid, cohort sizes, fold results, validation metrics, threshold sweep, model and checksummed lock. The evaluation command verifies the lock and records its checksum before reading the test. Reproduction with a new output directory reruns the frozen protocol without model or threshold changes. Predictive artifacts contain no retrospective target fields. The exact same origin key joins separately stored outcomes for scoring.
