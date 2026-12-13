-- Each forecast row sees the trailing hour ending at T and earlier hours for
-- the same machine. The archival target tables are never joined here.
CREATE TABLE prediction_origins AS
WITH past AS (
    SELECT hours.*,
        max(last_evidence_tick) OVER all_past AS latest_evidence_tick,
        max(last_usable_evidence_tick) OVER all_past AS latest_usable_evidence_tick,
        max(last_downtime_entry_tick) OVER all_past AS latest_downtime_entry_tick,
        count(*) FILTER (WHERE coverage_qualified) OVER last_3h AS qualified_hours_3h,
        count(*) FILTER (WHERE coverage_qualified) OVER last_6h AS qualified_hours_6h,
        count(*) FILTER (WHERE coverage_qualified) OVER last_24h AS qualified_hours_24h,
        sum(coverage_seconds) FILTER (WHERE NOT has_overlap) OVER last_3h AS observed_seconds_3h,
        sum(coverage_seconds) FILTER (WHERE NOT has_overlap) OVER last_6h AS observed_seconds_6h,
        sum(coverage_seconds) FILTER (WHERE NOT has_overlap) OVER last_24h AS observed_seconds_24h,
        avg(downtime_seconds) FILTER (WHERE coverage_qualified) OVER last_3h AS mean_downtime_seconds_3h,
        avg(downtime_seconds) FILTER (WHERE coverage_qualified) OVER last_6h AS mean_downtime_seconds_6h,
        avg(downtime_seconds) FILTER (WHERE coverage_qualified) OVER last_24h AS mean_downtime_seconds_24h,
        stddev_pop(downtime_seconds) FILTER (WHERE coverage_qualified) OVER last_6h AS stddev_downtime_seconds_6h,
        sum(alarm_starts) FILTER (WHERE coverage_qualified) OVER last_3h AS alarm_starts_3h,
        sum(alarm_starts) FILTER (WHERE coverage_qualified) OVER last_6h AS alarm_starts_6h,
        sum(alarm_starts) FILTER (WHERE coverage_qualified) OVER last_24h AS alarm_starts_24h
    FROM hourly_observed AS hours
    WINDOW machine_clock AS (PARTITION BY equipment_ID ORDER BY hour_start_tick),
        all_past AS (machine_clock RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW),
        last_3h AS (machine_clock RANGE BETWEEN 2 * hour_ticks() PRECEDING AND CURRENT ROW),
        last_6h AS (machine_clock RANGE BETWEEN 5 * hour_ticks() PRECEDING AND CURRENT ROW),
        last_24h AS (machine_clock RANGE BETWEEN 23 * hour_ticks() PRECEDING AND CURRENT ROW)
)
SELECT h.equipment_ID, h.hour_start_tick + hour_ticks() AS origin_tick,
    utc_time(origin_tick) AS prediction_origin,
    h.coverage_qualified AND coalesce(h.operating_ticks >= min_operating_ticks(), false) AS eligible_at_origin,
    CASE
        WHEN NOT h.coverage_qualified THEN h.quality
        WHEN h.operating_ticks < min_operating_ticks() THEN 'insufficient_operation'
        ELSE 'eligible'
    END AS eligibility_status,
    utc_time(h.latest_evidence_tick) AS max_feature_evidence_at,
    h.state_at_hour_end_left AS state_before_origin,
    in_seconds(origin_tick - h.latest_usable_evidence_tick) AS observation_age_seconds,
    in_seconds(origin_tick - h.latest_downtime_entry_tick) AS last_stop_entry_age_seconds,
    h.coverage_seconds AS coverage_seconds_1h,
    h.downtime_seconds AS downtime_seconds_1h,
    h.production_seconds AS production_seconds_1h,
    h.performance_loss_seconds AS performance_loss_seconds_1h,
    h.idle_seconds AS idle_seconds_1h,
    h.scheduled_downtime_seconds AS scheduled_downtime_seconds_1h,
    h.downtime_seconds / nullif(h.coverage_seconds, 0) AS downtime_share_known_1h,
    h.production_seconds / nullif(h.coverage_seconds, 0) AS production_share_known_1h,
    h.performance_loss_seconds / nullif(h.coverage_seconds, 0) AS performance_loss_share_known_1h,
    h.idle_seconds / nullif(h.coverage_seconds, 0) AS idle_share_known_1h,
    h.scheduled_downtime_seconds / nullif(h.coverage_seconds, 0) AS scheduled_downtime_share_known_1h,
    h.alarm_starts AS alarm_starts_1h,
    h.distinct_active_alarms AS distinct_active_alarms_1h,
    h.active_alarm_seconds AS active_alarm_seconds_1h,
    h.left_censored_alarms AS left_censored_alarms_1h,
    h.downtime_entries AS downtime_entries_1h,
    h.max_stop_seconds AS max_stop_seconds_1h,
    h.production_to_downtime AS production_to_downtime_1h,
    h.performance_loss_to_downtime AS performance_loss_to_downtime_1h,
    h.downtime_to_production AS downtime_to_production_1h,
    h.state_transitions * 3600.0 / nullif(h.coverage_seconds, 0) AS transitions_per_observed_hour_1h,
    lag2.quality AS quality_2h,
    lag3.quality AS quality_3h,
    CASE WHEN lag2.coverage_qualified THEN lag2.downtime_seconds END AS downtime_seconds_2h,
    CASE WHEN lag3.coverage_qualified THEN lag3.downtime_seconds END AS downtime_seconds_3h,
    CASE WHEN h.coverage_qualified AND lag2.coverage_qualified THEN h.downtime_seconds - lag2.downtime_seconds END AS downtime_change_seconds,
    h.qualified_hours_3h, h.qualified_hours_6h, h.qualified_hours_24h,
    coalesce(h.observed_seconds_3h, 0) / (3 * 3600.0) AS observed_fraction_3h,
    coalesce(h.observed_seconds_6h, 0) / (6 * 3600.0) AS observed_fraction_6h,
    coalesce(h.observed_seconds_24h, 0) / (24 * 3600.0) AS observed_fraction_24h,
    h.mean_downtime_seconds_3h, h.mean_downtime_seconds_6h, h.mean_downtime_seconds_24h,
    h.stddev_downtime_seconds_6h,
    h.alarm_starts_3h::BIGINT AS alarm_starts_3h,
    h.alarm_starts_6h::BIGINT AS alarm_starts_6h,
    h.alarm_starts_24h::BIGINT AS alarm_starts_24h
FROM past AS h
LEFT JOIN hourly_observed AS lag2
    ON lag2.equipment_ID = h.equipment_ID AND lag2.hour_start_tick = h.hour_start_tick - hour_ticks()
LEFT JOIN hourly_observed AS lag3
    ON lag3.equipment_ID = h.equipment_ID AND lag3.hour_start_tick = h.hour_start_tick - 2 * hour_ticks();

CREATE TABLE labeled_origins AS
WITH joined AS (
    SELECT origins.equipment_ID, origins.prediction_origin, origins.eligible_at_origin,
        utc_time(origins.origin_tick + hour_ticks()) AS target_end,
        coalesce(target.quality, 'outside_span') AS target_quality,
        coalesce(target.coverage_qualified, false) AS label_available,
        CASE WHEN target.coverage_qualified THEN in_seconds(target.downtime_ticks) END AS next_downtime_seconds,
        CASE WHEN target.coverage_qualified THEN (target.downtime_ticks >= label_threshold_ticks())::UTINYINT END AS label
    FROM prediction_origins AS origins
    LEFT JOIN hourly_observed AS target
        ON target.equipment_ID = origins.equipment_ID AND target.hour_start_tick = origins.origin_tick
), partitioned AS (
    SELECT *, CASE
        WHEN prediction_origin < valid_from() AND target_end <= valid_from() THEN 'train'
        WHEN prediction_origin >= valid_from() AND target_end <= test_from() THEN 'validation'
        WHEN prediction_origin >= test_from() AND target_end <= test_until() THEN 'test'
    END AS split
    FROM joined
)
SELECT *, label_version() AS label_version, 3600 AS horizon_seconds,
    CASE
        WHEN split = 'validation' AND target_end <= policy_from() THEN 'calibration'
        WHEN split = 'validation' AND prediction_origin >= policy_from() THEN 'threshold'
        WHEN split <> 'validation' THEN split
    END AS evaluation_role,
    eligible_at_origin AND label_available AND split IS NOT NULL AS evaluable
FROM partitioned;

-- Sensitivity under interval-close availability, restricted to the primary
-- eligible cohort. This table is for cohort comparison and stays outside X.
CREATE TABLE availability_sensitivity AS
WITH completed AS (
    SELECT equipment_ID, hour_start_tick + hour_ticks() AS origin_tick,
        sum(duration_ticks)::BIGINT AS covered_ticks,
        coalesce(sum(duration_ticks) FILTER (WHERE type IN ('production', 'performance_loss')), 0)::BIGINT AS active_ticks
    FROM hour_segments
    WHERE end_tick <= hour_start_tick + hour_ticks()
    GROUP BY equipment_ID, origin_tick
)
SELECT p.equipment_ID, p.prediction_origin,
    in_seconds(coalesce(c.covered_ticks, 0)) AS completed_coverage_seconds,
    in_seconds(coalesce(c.active_ticks, 0)) AS completed_operating_seconds,
    coalesce(c.covered_ticks >= min_coverage_ticks() AND c.active_ticks >= min_operating_ticks(), false) AS retained_eligibility
FROM prediction_origins AS p
LEFT JOIN completed AS c USING (equipment_ID, origin_tick)
WHERE p.eligible_at_origin;
