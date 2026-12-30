select
    cast(fonte as varchar) as fonte,
    cast(id_ons as varchar) as id_ons,
    cast(data_hora_brt as timestamp) as data_hora_brt,
    cast(cod_razaorestricao as varchar) as cod_razaorestricao,
    cast(id_subsistema as varchar) as id_subsistema,
    cast(is_dual_source_window as boolean) as is_dual_source_window,
    cast(geracao_mwh_hora as decimal(18, 6)) as geracao_mwh_hora,
    cast(corte_mwh_hora as decimal(18, 6)) as corte_mwh_hora,
    cast(n_telemetry_gap_slots as integer) as n_telemetry_gap_slots,
    cast(pld_hora_rs_mwh as decimal(18, 2)) as pld_hora_rs_mwh,
    cast(has_pld as boolean) as has_pld,
    cast(valor_estimado_rs as decimal(18, 2)) as valor_estimado_rs
from {{ ref('int_curtailment_hourly') }}
