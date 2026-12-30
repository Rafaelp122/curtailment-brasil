with hourly_curtailment as (
    select
        fonte,
        id_ons,
        data_hora_brt,
        cod_razaorestricao,
        id_subsistema,
        is_dual_source_window,
        cast(sum(geracao_mwh) as decimal(18, 6)) as geracao_mwh_hora,
        cast(sum(corte_mwh) as decimal(18, 6)) as corte_mwh_hora,
        cast(
            sum(case when has_telemetry_gap then 1 else 0 end)
            as integer
        ) as n_telemetry_gap_slots
    from {{ ref('stg_ons_curtailment') }}
    group by
        fonte,
        id_ons,
        data_hora_brt,
        cod_razaorestricao,
        id_subsistema,
        is_dual_source_window
)

select
    h.fonte,
    h.id_ons,
    h.data_hora_brt,
    h.cod_razaorestricao,
    h.id_subsistema,
    h.is_dual_source_window,
    h.geracao_mwh_hora,
    h.corte_mwh_hora,
    h.n_telemetry_gap_slots,
    p.pld_hora_rs_mwh,
    p.pld_hora_rs_mwh is not null as has_pld,
    cast(
        round(cast(h.corte_mwh_hora as decimal(38, 6)) * p.pld_hora_rs_mwh, 2)
        as decimal(18, 2)
    ) as valor_estimado_rs
from hourly_curtailment as h
left join {{ ref('stg_ccee_pld_horario') }} as p
    on
        h.id_subsistema = p.id_subsistema
        and h.data_hora_brt = p.data_hora_brt
