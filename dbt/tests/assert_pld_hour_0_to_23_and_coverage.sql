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

pld_hours as (
    select
        id_subsistema,
        cast(data_hora_brt as date) as dia,
        min(hora) as min_hora,
        max(hora) as max_hora,
        count(*) as n_rows,
        count(distinct hora) as n_distinct_horas
    from {{ ref('stg_ccee_pld_horario') }}
    group by
        id_subsistema,
        cast(data_hora_brt as date)
),

expected_hourly_groups as (
    select count(*) as n_groups
    from (
        select distinct
            fonte,
            id_ons,
            data_hora_brt,
            cod_razaorestricao
        from {{ ref('stg_ons_curtailment') }}
    )
),

actual_hourly_rows as (
    select count(*) as n_rows
    from {{ ref('gold_curtailment_hourly') }}
)

select
    'incomplete_historical_month' as check_name,
    fonte as detail_key,
    competencia as detail_period
from month_stats
where
    competencia < max_competencia
    and n_dias <> expected_dias

union all

select
    'pld_hora_range' as check_name,
    id_subsistema as detail_key,
    cast(dia as varchar) as detail_period
from pld_hours
where
    min_hora <> 0
    or max_hora <> 23
    or n_rows <> 24
    or n_distinct_horas <> 24

union all

select
    'missing_pld_closed_month' as check_name,
    g.fonte || ':' || g.id_ons as detail_key,
    cast(g.data_hora_brt as varchar) as detail_period
from {{ ref('gold_curtailment_hourly') }} as g
inner join closed_months as c
    on
        g.fonte = c.fonte
        and strftime(g.data_hora_brt, '%Y-%m') = c.competencia
where g.has_pld is distinct from true

union all

select
    'join_fanout' as check_name,
    cast(a.n_rows as varchar) as detail_key,
    cast(e.n_groups as varchar) as detail_period
from actual_hourly_rows as a
cross join expected_hourly_groups as e
where a.n_rows <> e.n_groups
