-- The segment relation stays local to this build. Predictive calculations
-- consume clipped endpoints and durations, even for an ongoing raw interval.
CREATE TEMP TABLE hour_segments AS
WITH clipped AS (
    SELECT r.equipment_ID, interval_id, type, alarm, previous_state, downtime_episode_tick,
        start_tick, end_tick, hour_start_tick, prior_max_end_tick,
        greatest(start_tick, hour_start_tick) AS clipped_start_tick,
        least(end_tick, hour_start_tick + hour_ticks()) AS clipped_end_tick,
        start_tick >= hour_start_tick AS starts_here,
        state_transition AND starts_here AS transition_here,
        downtime_entry AND starts_here AS downtime_entry_here,
        alarm_start AND starts_here AS alarm_start_here,
        left_censored_alarm AND starts_here AS left_censored_alarm_here
    FROM raw_intervals AS r,
        LATERAL range(hour_floor(start_tick), end_tick, hour_ticks()) AS clock(hour_start_tick)
)
SELECT *,
    clipped_end_tick - clipped_start_tick AS duration_ticks,
    coalesce(prior_max_end_tick > clipped_start_tick, false) AS overlap_here,
    -- A previous interval with the furthest end covers the prefix through that end.
    greatest(0, clipped_end_tick - greatest(clipped_start_tick, prior_max_end_tick)) AS union_ticks
FROM clipped;

CREATE TABLE hourly_observed AS
WITH bounds AS (
    SELECT equipment_ID, min(hour_start_tick) AS first_hour, max(hour_start_tick) AS last_hour
    FROM hour_segments GROUP BY equipment_ID
), grid AS (
    SELECT equipment_ID, hour_start_tick
    FROM bounds, LATERAL range(first_hour, last_hour + hour_ticks(), hour_ticks()) AS clock(hour_start_tick)
), episodes_in_hour AS (
    SELECT equipment_ID, hour_start_tick, downtime_episode_tick, sum(duration_ticks) AS episode_ticks
    FROM hour_segments WHERE type = 'downtime'
    GROUP BY equipment_ID, hour_start_tick, downtime_episode_tick
), longest_stop AS (
    SELECT equipment_ID, hour_start_tick, in_seconds(max(episode_ticks)) AS max_stop_seconds
    FROM episodes_in_hour GROUP BY equipment_ID, hour_start_tick
), hour_totals AS (
    SELECT equipment_ID, hour_start_tick,
        sum(union_ticks)::BIGINT AS coverage_ticks,
        bool_or(overlap_here) AS has_overlap,
        coalesce(sum(duration_ticks) FILTER (WHERE type = 'downtime'), 0)::BIGINT AS downtime_ticks,
        coalesce(sum(duration_ticks) FILTER (WHERE type IN ('production', 'performance_loss')), 0)::BIGINT AS operating_ticks,
        in_seconds(coalesce(sum(duration_ticks) FILTER (WHERE type = 'production'), 0)) AS production_seconds,
        in_seconds(coalesce(sum(duration_ticks) FILTER (WHERE type = 'performance_loss'), 0)) AS performance_loss_seconds,
        in_seconds(coalesce(sum(duration_ticks) FILTER (WHERE type = 'idle'), 0)) AS idle_seconds,
        in_seconds(coalesce(sum(duration_ticks) FILTER (WHERE type = 'scheduled_downtime'), 0)) AS scheduled_downtime_seconds,
        in_seconds(coalesce(sum(duration_ticks) FILTER (WHERE alarm <> 'A_000'), 0)) AS active_alarm_seconds,
        count(DISTINCT alarm) FILTER (WHERE alarm <> 'A_000') AS distinct_active_alarms,
        count(*) FILTER (WHERE alarm_start_here) AS alarm_starts,
        count(*) FILTER (WHERE left_censored_alarm_here) AS left_censored_alarms,
        count(*) FILTER (WHERE downtime_entry_here) AS downtime_entries,
        max(start_tick) FILTER (WHERE downtime_entry_here) AS last_downtime_entry_tick,
        count(*) FILTER (WHERE transition_here) AS state_transitions,
        count(*) FILTER (WHERE transition_here AND previous_state = 'production' AND type = 'downtime') AS production_to_downtime,
        count(*) FILTER (WHERE transition_here AND previous_state = 'performance_loss' AND type = 'downtime') AS performance_loss_to_downtime,
        count(*) FILTER (WHERE transition_here AND previous_state = 'downtime' AND type = 'production') AS downtime_to_production,
        max(clipped_end_tick) AS last_evidence_tick,
        arg_max(type, clipped_end_tick) AS last_state
    FROM hour_segments GROUP BY equipment_ID, hour_start_tick
), status AS (
    SELECT grid.equipment_ID, grid.hour_start_tick, totals.* EXCLUDE (equipment_ID, hour_start_tick),
        CASE
            WHEN totals.has_overlap THEN 'overlap'
            WHEN totals.coverage_ticks IS NULL THEN 'unobserved'
            WHEN totals.coverage_ticks >= min_coverage_ticks() THEN 'qualified'
            ELSE 'partial'
        END AS quality,
        coalesce(stop.max_stop_seconds, 0) AS max_stop_seconds
    FROM grid
    LEFT JOIN hour_totals AS totals USING (equipment_ID, hour_start_tick)
    LEFT JOIN longest_stop AS stop USING (equipment_ID, hour_start_tick)
)
SELECT equipment_ID, hour_start_tick, utc_time(hour_start_tick) AS clock_hour_start,
    quality, quality = 'qualified' AS coverage_qualified,
    coalesce(has_overlap, false) AS has_overlap,
    coalesce(coverage_ticks, 0) AS coverage_ticks,
    in_seconds(coalesce(coverage_ticks, 0)) AS coverage_seconds,
    in_seconds(hour_ticks() - coalesce(coverage_ticks, 0)) AS uncovered_seconds,
    CASE WHEN NOT has_overlap THEN downtime_ticks END AS downtime_ticks,
    CASE WHEN NOT has_overlap THEN operating_ticks END AS operating_ticks,
    CASE WHEN NOT has_overlap THEN in_seconds(downtime_ticks) END AS downtime_seconds,
    CASE WHEN NOT has_overlap THEN production_seconds END AS production_seconds,
    CASE WHEN NOT has_overlap THEN performance_loss_seconds END AS performance_loss_seconds,
    CASE WHEN NOT has_overlap THEN idle_seconds END AS idle_seconds,
    CASE WHEN NOT has_overlap THEN scheduled_downtime_seconds END AS scheduled_downtime_seconds,
    CASE WHEN NOT has_overlap THEN active_alarm_seconds END AS active_alarm_seconds,
    CASE WHEN NOT has_overlap THEN distinct_active_alarms END AS distinct_active_alarms,
    CASE WHEN NOT has_overlap THEN alarm_starts END AS alarm_starts,
    CASE WHEN NOT has_overlap THEN left_censored_alarms END AS left_censored_alarms,
    CASE WHEN NOT has_overlap THEN downtime_entries END AS downtime_entries,
    CASE WHEN NOT has_overlap THEN last_downtime_entry_tick END AS last_downtime_entry_tick,
    CASE WHEN NOT has_overlap THEN max_stop_seconds END AS max_stop_seconds,
    CASE WHEN NOT has_overlap THEN state_transitions END AS state_transitions,
    CASE WHEN NOT has_overlap THEN production_to_downtime END AS production_to_downtime,
    CASE WHEN NOT has_overlap THEN performance_loss_to_downtime END AS performance_loss_to_downtime,
    CASE WHEN NOT has_overlap THEN downtime_to_production END AS downtime_to_production,
    last_evidence_tick,
    CASE WHEN NOT has_overlap THEN last_evidence_tick END AS last_usable_evidence_tick,
    CASE WHEN NOT has_overlap AND last_evidence_tick = hour_start_tick + hour_ticks() THEN last_state END AS state_at_hour_end_left
FROM status;

CREATE TABLE hourly_alarm_summary AS
WITH totals AS (
    SELECT segments.equipment_ID, hours.clock_hour_start, segments.alarm,
        count(*) FILTER (WHERE alarm_start_here) AS activation_starts,
        count(*) FILTER (WHERE left_censored_alarm_here) AS left_censored_starts,
        count(*) AS intersecting_interval_rows,
        sum(duration_ticks)::BIGINT AS active_ticks,
        coalesce(sum(duration_ticks) FILTER (WHERE type = 'downtime'), 0)::BIGINT AS downtime_ticks
    FROM hour_segments AS segments
    JOIN hourly_observed AS hours USING (equipment_ID, hour_start_tick)
    WHERE NOT hours.has_overlap AND segments.alarm <> 'A_000'
    GROUP BY segments.equipment_ID, hours.clock_hour_start, segments.alarm
)
SELECT *, in_seconds(active_ticks) AS active_seconds, in_seconds(downtime_ticks) AS downtime_seconds
FROM totals;

CREATE TABLE hourly_transition_summary AS
SELECT segments.equipment_ID, hours.clock_hour_start, segments.previous_state AS from_state,
    segments.type AS to_state, count(*) AS transitions
FROM hour_segments AS segments
JOIN hourly_observed AS hours USING (equipment_ID, hour_start_tick)
WHERE NOT hours.has_overlap AND transition_here
GROUP BY segments.equipment_ID, hours.clock_hour_start, from_state, to_state;
