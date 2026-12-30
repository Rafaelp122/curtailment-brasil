with silver_motivo as (
    select
        fonte,
        id_subsistema,
        competencia,
        cod_razaorestricao,
        coalesce(sum(corte_mwh), 0) as corte_mwh,
        sum(geracao_mwh) as geracao_mwh,
        cast(sum(case when has_telemetry_gap then 1 else 0 end) as bigint) as n_gap_slots
    from {{ ref('stg_ons_curtailment') }}
    group by
        fonte,
        id_subsistema,
        competencia,
        cod_razaorestricao
),

gold_motivo as (
    select
        fonte,
        id_subsistema,
        strftime(data_hora_brt, '%Y-%m') as competencia,
        cod_razaorestricao,
        coalesce(sum(corte_mwh_hora), 0) as corte_mwh,
        sum(geracao_mwh_hora) as geracao_mwh,
        cast(sum(n_telemetry_gap_slots) as bigint) as n_gap_slots
    from {{ ref('gold_curtailment_hourly') }}
    group by
        fonte,
        id_subsistema,
        strftime(data_hora_brt, '%Y-%m'),
        cod_razaorestricao
),

gold_pld_totals as (
    select
        case
            when is_dual_source_window then 'dual_source'
            else 'eol_historico'
        end as janela_tipo,
        strftime(data_hora_brt, '%Y-%m') as competencia,
        id_subsistema,
        fonte,
        coalesce(sum(corte_mwh_hora), 0) as corte_mwh,
        sum(geracao_mwh_hora) as geracao_mwh,
        cast(sum(n_telemetry_gap_slots) as bigint) as n_gap_slots
    from {{ ref('gold_curtailment_hourly') }}
    where has_pld = true
    group by
        janela_tipo,
        competencia,
        id_subsistema,
        fonte
)

select
    'negative_silver_corte' as check_name,
    fonte,
    id_subsistema,
    competencia,
    cod_razaorestricao,
    cast(corte_mwh as double) as diff_val
from {{ ref('stg_ons_curtailment') }}
where corte_mwh < 0

union all

select
    'negative_silver_geracao' as check_name,
    fonte,
    id_subsistema,
    competencia,
    cod_razaorestricao,
    cast(geracao_mwh as double) as diff_val
from {{ ref('stg_ons_curtailment') }}
where geracao_mwh < 0

union all

select
    'negative_gold_corte' as check_name,
    fonte,
    id_subsistema,
    strftime(data_hora_brt, '%Y-%m') as competencia,
    cod_razaorestricao,
    cast(corte_mwh_hora as double) as diff_val
from {{ ref('gold_curtailment_hourly') }}
where corte_mwh_hora < 0

union all

select
    'negative_gold_geracao' as check_name,
    fonte,
    id_subsistema,
    strftime(data_hora_brt, '%Y-%m') as competencia,
    cod_razaorestricao,
    cast(geracao_mwh_hora as double) as diff_val
from {{ ref('gold_curtailment_hourly') }}
where geracao_mwh_hora < 0

union all

select
    'silver_vs_gold_corte_motivo' as check_name,
    coalesce(s.fonte, g.fonte) as fonte,
    coalesce(s.id_subsistema, g.id_subsistema) as id_subsistema,
    coalesce(s.competencia, g.competencia) as competencia,
    coalesce(s.cod_razaorestricao, g.cod_razaorestricao) as cod_razaorestricao,
    abs(cast(coalesce(s.corte_mwh, 0) - coalesce(g.corte_mwh, 0) as double)) as diff_val
from silver_motivo as s
full outer join gold_motivo as g
    on
        s.fonte = g.fonte
        and s.id_subsistema = g.id_subsistema
        and s.competencia = g.competencia
        and s.cod_razaorestricao = g.cod_razaorestricao
where abs(cast(coalesce(s.corte_mwh, 0) - coalesce(g.corte_mwh, 0) as double)) > 0.001

union all

select
    'silver_vs_gold_geracao_motivo' as check_name,
    coalesce(s.fonte, g.fonte) as fonte,
    coalesce(s.id_subsistema, g.id_subsistema) as id_subsistema,
    coalesce(s.competencia, g.competencia) as competencia,
    coalesce(s.cod_razaorestricao, g.cod_razaorestricao) as cod_razaorestricao,
    abs(cast(coalesce(s.geracao_mwh, 0) - coalesce(g.geracao_mwh, 0) as double)) as diff_val
from silver_motivo as s
full outer join gold_motivo as g
    on
        s.fonte = g.fonte
        and s.id_subsistema = g.id_subsistema
        and s.competencia = g.competencia
        and s.cod_razaorestricao = g.cod_razaorestricao
where abs(cast(coalesce(s.geracao_mwh, 0) - coalesce(g.geracao_mwh, 0) as double)) > 0.001

union all

select
    'silver_vs_gold_gap_motivo' as check_name,
    coalesce(s.fonte, g.fonte) as fonte,
    coalesce(s.id_subsistema, g.id_subsistema) as id_subsistema,
    coalesce(s.competencia, g.competencia) as competencia,
    coalesce(s.cod_razaorestricao, g.cod_razaorestricao) as cod_razaorestricao,
    abs(cast(coalesce(s.n_gap_slots, 0) - coalesce(g.n_gap_slots, 0) as double)) as diff_val
from silver_motivo as s
full outer join gold_motivo as g
    on
        s.fonte = g.fonte
        and s.id_subsistema = g.id_subsistema
        and s.competencia = g.competencia
        and s.cod_razaorestricao = g.cod_razaorestricao
where coalesce(s.n_gap_slots, 0) <> coalesce(g.n_gap_slots, 0)

union all

select
    'gold_vs_mart_corte' as check_name,
    coalesce(p.fonte, m.fonte) as fonte,
    coalesce(p.id_subsistema, m.id_subsistema) as id_subsistema,
    coalesce(p.competencia, m.competencia) as competencia,
    'ALL' as cod_razaorestricao,
    abs(cast(coalesce(p.corte_mwh, 0) - coalesce(m.corte_mwh, 0) as double)) as diff_val
from gold_pld_totals as p
full outer join {{ ref('gold_aggregation_error') }} as m
    on
        p.janela_tipo = m.janela_tipo
        and p.competencia = m.competencia
        and p.id_subsistema = m.id_subsistema
        and p.fonte = m.fonte
where abs(cast(coalesce(p.corte_mwh, 0) - coalesce(m.corte_mwh, 0) as double)) > 0.001

union all

select
    'gold_vs_mart_geracao' as check_name,
    coalesce(p.fonte, m.fonte) as fonte,
    coalesce(p.id_subsistema, m.id_subsistema) as id_subsistema,
    coalesce(p.competencia, m.competencia) as competencia,
    'ALL' as cod_razaorestricao,
    abs(cast(coalesce(p.geracao_mwh, 0) - coalesce(m.geracao_mwh, 0) as double)) as diff_val
from gold_pld_totals as p
full outer join {{ ref('gold_aggregation_error') }} as m
    on
        p.janela_tipo = m.janela_tipo
        and p.competencia = m.competencia
        and p.id_subsistema = m.id_subsistema
        and p.fonte = m.fonte
where abs(cast(coalesce(p.geracao_mwh, 0) - coalesce(m.geracao_mwh, 0) as double)) > 0.001

union all

select
    'gold_vs_mart_gap' as check_name,
    coalesce(p.fonte, m.fonte) as fonte,
    coalesce(p.id_subsistema, m.id_subsistema) as id_subsistema,
    coalesce(p.competencia, m.competencia) as competencia,
    'ALL' as cod_razaorestricao,
    abs(cast(coalesce(p.n_gap_slots, 0) - coalesce(m.n_telemetry_gap_slots, 0) as double))
        as diff_val
from gold_pld_totals as p
full outer join {{ ref('gold_aggregation_error') }} as m
    on
        p.janela_tipo = m.janela_tipo
        and p.competencia = m.competencia
        and p.id_subsistema = m.id_subsistema
        and p.fonte = m.fonte
where coalesce(p.n_gap_slots, 0) <> coalesce(m.n_telemetry_gap_slots, 0)
