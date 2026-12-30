select
    'silver_inactive_nonzero' as check_name,
    fonte,
    id_ons,
    cast(din_instante as varchar) as ts_ref
from {{ ref('stg_ons_curtailment') }}
where
    not is_restricted
    and (corte_mwh is distinct from 0 or cod_razaorestricao <> 'SEM_RESTRICAO')

union all

select
    'silver_limit_not_restricted' as check_name,
    fonte,
    id_ons,
    cast(din_instante as varchar) as ts_ref
from {{ ref('stg_ons_curtailment') }}
where
    not is_restricted
    and (val_geracaolimitada is not null or cod_razaorestricao_raw is not null)

union all

select
    'silver_restricted_labeled_sem_restricao' as check_name,
    fonte,
    id_ons,
    cast(din_instante as varchar) as ts_ref
from {{ ref('stg_ons_curtailment') }}
where
    is_restricted
    and cod_razaorestricao = 'SEM_RESTRICAO'

union all

select
    'gold_sem_restricao_nonzero' as check_name,
    fonte,
    id_ons,
    cast(data_hora_brt as varchar) as ts_ref
from {{ ref('gold_curtailment_hourly') }}
where
    cod_razaorestricao = 'SEM_RESTRICAO'
    and corte_mwh_hora is distinct from 0
