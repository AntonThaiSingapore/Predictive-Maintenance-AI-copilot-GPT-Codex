-- Numeric endpoints are exact to 100 ns. The publisher's ISO start and elapsed
-- are audited separately from the endpoints used for clipping.
CREATE TABLE raw_intervals AS
WITH endpoints AS (
    SELECT *, (start::DECIMAL(28,7) * second_ticks())::BIGINT AS start_tick,
        ("end"::DECIMAL(28,7) * second_ticks())::BIGINT AS end_tick
    FROM raw_events
), history AS (
    SELECT *,
        lag(end_tick) OVER event_order AS previous_end_tick,
        lag(type) OVER event_order AS previous_state,
        lag(alarm) OVER event_order AS previous_alarm,
        max(end_tick) OVER (event_order ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_max_end_tick,
        max(end_tick) OVER (event_order ROWS BETWEEN UNBOUNDED PRECEDING AND 2 PRECEDING) AS older_max_end_tick
    FROM endpoints
    WINDOW event_order AS (PARTITION BY equipment_ID ORDER BY start_tick)
), adjacency AS (
    SELECT *, coalesce(
        abs(start_tick - previous_end_tick) <= adjacency_ticks()
        AND start_tick >= prior_max_end_tick
        AND (older_max_end_tick IS NULL OR older_max_end_tick < previous_end_tick),
        false
    ) AS contiguous_previous
    FROM history
), annotations AS (
    SELECT *,
        equipment_ID || ':' || start_tick AS interval_id,
        utc_time(start_tick) AS start_utc,
        utc_time(end_tick) AS end_utc,
        abs(epoch_us(interval_start) * 10 - start_tick) AS text_start_error_ticks,
        abs(end_tick - start_tick - elapsed * ms_ticks()) AS elapsed_error_ticks,
        greatest(0, start_tick - prior_max_end_tick) AS gap_ticks,
        greatest(0, least(end_tick, coalesce(prior_max_end_tick, start_tick)) - start_tick) AS overlap_ticks,
        contiguous_previous AND type <> previous_state AS state_transition,
        contiguous_previous AND type = 'downtime' AND previous_state <> 'downtime' AS downtime_entry,
        contiguous_previous AND alarm <> 'A_000' AND alarm <> previous_alarm AS alarm_start,
        NOT contiguous_previous AND alarm <> 'A_000' AS left_censored_alarm
    FROM adjacency
)
SELECT * EXCLUDE (older_max_end_tick),
    CASE WHEN type = 'downtime' THEN max(
        CASE WHEN type = 'downtime' AND (NOT contiguous_previous OR downtime_entry) THEN start_tick END
    ) OVER (PARTITION BY equipment_ID ORDER BY start_tick ROWS UNBOUNDED PRECEDING) END AS downtime_episode_tick
FROM annotations;
