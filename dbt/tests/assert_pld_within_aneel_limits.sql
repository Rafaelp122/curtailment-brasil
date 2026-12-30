select
    case
        when p.ano >= 2024 and l.ano is null then 'missing_aneel_seed_row'
        when p.ano < 2024 and p.pld_hora_rs_mwh <= 0 then 'nonpositive_pre_2024_pld'
        when l.ano is not null and (
            l.pld_min_rs_mwh <= 0
            or l.pld_min_rs_mwh > l.pld_max_estrutural_rs_mwh
            or l.pld_max_estrutural_rs_mwh > l.pld_max_horario_rs_mwh
        ) then 'invalid_aneel_seed_order'
        else 'out_of_aneel_bounds'
    end as check_name,
    p.ano,
    p.id_subsistema,
    p.data_hora_brt,
    p.pld_hora_rs_mwh,
    l.pld_min_rs_mwh,
    l.pld_max_horario_rs_mwh
from {{ ref('stg_ccee_pld_horario') }} as p
left join {{ ref('snap_pld_limites_aneel') }} as l
    on
        p.ano = l.ano
        and l.dbt_valid_to is null
where
    (p.ano >= 2024 and l.ano is null)
    or (p.ano < 2024 and p.pld_hora_rs_mwh <= 0)
    or (
        l.ano is not null
        and (
            l.pld_min_rs_mwh <= 0
            or l.pld_min_rs_mwh > l.pld_max_estrutural_rs_mwh
            or l.pld_max_estrutural_rs_mwh > l.pld_max_horario_rs_mwh
            or p.pld_hora_rs_mwh < l.pld_min_rs_mwh
            or p.pld_hora_rs_mwh > l.pld_max_horario_rs_mwh
        )
    )
