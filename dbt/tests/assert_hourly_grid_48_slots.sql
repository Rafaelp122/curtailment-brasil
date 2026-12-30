with month_stats as (
    select
        fonte,
        competencia,
        count(distinct cast(din_instante as date)) as n_dias,
        day(last_day(min(cast(din_instante as date)))) as expected_dias,
        max(competencia) over (partition by fonte) as max_competencia
    from {{ ref('stg_ons_curtailment') }}
    group by
        fonte,
        competencia
),

closed_months as (
    select
        fonte,
        competencia
    from month_stats
    where
        n_dias = expected_dias
        or competencia < max_competencia
),

daily_grid as (
    select
        s.fonte,
        s.competencia,
        s.id_ons,
        cast(s.din_instante as date) as dia,
        count(*) as n_rows,
        count(distinct s.din_instante) as n_distinct_ts,
        count(*) filter (
            where extract(minute from s.din_instante) not in (0, 30)
            or extract(second from s.din_instante) <> 0
        ) as n_bad_slots
    from {{ ref('stg_ons_curtailment') }} as s
    inner join closed_months as c
        on
            s.fonte = c.fonte
            and s.competencia = c.competencia
    group by
        s.fonte,
        s.competencia,
        s.id_ons,
        cast(s.din_instante as date)
)

select
    'incomplete_historical_month' as check_name,
    fonte,
    competencia,
    cast(null as varchar) as id_ons,
    cast(null as date) as dia,
    n_dias as observed_val,
    expected_dias as expected_val
from month_stats
where
    competencia < max_competencia
    and n_dias <> expected_dias

union all

select
    'bad_48_slot_grid' as check_name,
    fonte,
    competencia,
    id_ons,
    dia,
    n_rows as observed_val,
    48 as expected_val
from daily_grid
where
    n_rows <> 48
    or n_distinct_ts <> 48
    or n_bad_slots > 0
