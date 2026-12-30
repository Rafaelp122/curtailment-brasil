select
    'gap_converted_to_value' as check_name,
    fonte,
    id_ons,
    din_instante
from {{ ref('stg_ons_curtailment') }}
where
    has_telemetry_gap
    and corte_mwh is not null

union all

select
    'missing_geracao_converted_to_value' as check_name,
    fonte,
    id_ons,
    din_instante
from {{ ref('stg_ons_curtailment') }}
where
    is_restricted
    and val_geracao is null
    and corte_mwh is not null

union all

select
    'gap_flag_missing' as check_name,
    fonte,
    id_ons,
    din_instante
from {{ ref('stg_ons_curtailment') }}
where
    is_restricted
    and val_geracaonaorealizadaapuradafinal is null
    and val_geracaoreferenciafinal is null
    and not has_telemetry_gap

union all

select
    'gap_flag_false_positive' as check_name,
    fonte,
    id_ons,
    din_instante
from {{ ref('stg_ons_curtailment') }}
where
    has_telemetry_gap
    and (
        not is_restricted
        or val_geracaonaorealizadaapuradafinal is not null
        or val_geracaoreferenciafinal is not null
    )

union all

select
    'nonfinite_silver_numeric' as check_name,
    fonte,
    id_ons,
    din_instante
from {{ ref('stg_ons_curtailment') }}
where
    (val_geracao is not null and not isfinite(val_geracao))
    or (val_geracaolimitada is not null and not isfinite(val_geracaolimitada))
    or (val_geracaoreferenciafinal is not null and not isfinite(val_geracaoreferenciafinal))
    or (
        val_geracaonaorealizadaapuradafinal is not null
        and not isfinite(val_geracaonaorealizadaapuradafinal)
    )
