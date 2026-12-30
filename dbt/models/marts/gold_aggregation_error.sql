with hourly_series as (
    select
        case
            when is_dual_source_window then 'dual_source'
            else 'eol_historico'
        end as janela_tipo,
        strftime(data_hora_brt, '%Y-%m') as competencia,
        id_subsistema,
        fonte,
        data_hora_brt,
        cast(coalesce(sum(corte_mwh_hora), 0) as decimal(18, 6)) as c_h,
        cast(sum(geracao_mwh_hora) as decimal(18, 6)) as g_h,
        max(pld_hora_rs_mwh) as p_h,
        cast(sum(n_telemetry_gap_slots) as integer) as gap_slots_h
    from {{ ref('gold_curtailment_hourly') }}
    where has_pld = true
    group by
        janela_tipo,
        competencia,
        id_subsistema,
        fonte,
        data_hora_brt
),

aggregated as (
    select
        janela_tipo,
        competencia,
        id_subsistema,
        fonte,
        cast(count(*) as integer) as n_horas,
        coalesce(sum(c_h), cast(0 as decimal(18, 6))) as corte_mwh_raw,
        sum(g_h) as geracao_mwh_raw,
        avg(cast(p_h as double)) as p_mean,
        sum(cast(c_h as double)) as sum_c_double,
        sum(cast(c_h as decimal(38, 6)) * p_h) as v_real_raw,
        sum(cast(c_h as double)) * avg(cast(p_h as double)) as v_unif_raw,
        covar_pop(cast(c_h as double), cast(p_h as double)) as covar_pop_c_p,
        cast(sum(gap_slots_h) as integer) as n_telemetry_gap_slots
    from hourly_series
    group by
        janela_tipo,
        competencia,
        id_subsistema,
        fonte
)

select
    cast(janela_tipo as varchar) as janela_tipo,
    cast(competencia as varchar) as competencia,
    cast(id_subsistema as varchar) as id_subsistema,
    cast(fonte as varchar) as fonte,
    cast(n_horas as integer) as n_horas,
    cast(round(corte_mwh_raw, 4) as decimal(18, 4)) as corte_mwh,
    cast(round(geracao_mwh_raw, 4) as decimal(18, 4)) as geracao_mwh,
    cast(
        round(
            cast(corte_mwh_raw as double)
            / nullif(cast(geracao_mwh_raw + corte_mwh_raw as double), 0),
            6
        ) as decimal(10, 6)
    ) as taxa_curtailment_pct,
    cast(round(p_mean, 4) as decimal(18, 4)) as pld_medio_simples_rs_mwh,
    cast(
        round(cast(v_real_raw as double) / nullif(sum_c_double, 0), 4)
        as decimal(18, 4)
    ) as pld_medio_cortado_rs_mwh,
    cast(round(v_real_raw, 2) as decimal(18, 2)) as v_real_rs,
    cast(round(v_unif_raw, 2) as decimal(18, 2)) as v_unif_rs,
    cast(covar_pop_c_p as double) as covar_pop_c_p,
    cast(round(v_unif_raw - cast(v_real_raw as double), 2) as decimal(18, 2)) as eps_perfil_rs,
    cast(n_telemetry_gap_slots as integer) as n_telemetry_gap_slots
from aggregated
