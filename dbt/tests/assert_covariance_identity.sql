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
        max(pld_hora_rs_mwh) as p_h
    from {{ ref('gold_curtailment_hourly') }}
    where has_pld = true
    group by
        janela_tipo,
        competencia,
        id_subsistema,
        fonte,
        data_hora_brt
),

unrounded as (
    select
        janela_tipo,
        competencia,
        id_subsistema,
        fonte,
        cast(count(*) as integer) as n_horas,
        sum(cast(c_h as double) * cast(p_h as double)) as v_real,
        sum(cast(c_h as double)) * avg(cast(p_h as double)) as v_unif,
        covar_pop(cast(c_h as double), cast(p_h as double)) as covar_val
    from hourly_series
    group by
        janela_tipo,
        competencia,
        id_subsistema,
        fonte
),

joined as (
    select
        coalesce(u.janela_tipo, m.janela_tipo) as janela_tipo,
        coalesce(u.competencia, m.competencia) as competencia,
        coalesce(u.id_subsistema, m.id_subsistema) as id_subsistema,
        coalesce(u.fonte, m.fonte) as fonte,
        u.n_horas as exp_n_horas,
        u.v_real as exp_v_real,
        u.v_unif as exp_v_unif,
        u.v_unif + u.n_horas * u.covar_val as exp_rhs,
        m.n_horas,
        m.v_real_rs as v_real_dec,
        m.v_unif_rs as v_unif_dec,
        m.eps_perfil_rs as eps_perfil_dec,
        cast(m.v_real_rs as double) as v_real_rs,
        cast(m.v_unif_rs as double) as v_unif_rs,
        m.covar_pop_c_p,
        cast(m.eps_perfil_rs as double) as eps_perfil_rs
    from unrounded as u
    full outer join {{ ref('gold_aggregation_error') }} as m
        on
            u.janela_tipo = m.janela_tipo
            and u.competencia = m.competencia
            and u.id_subsistema = m.id_subsistema
            and u.fonte = m.fonte
)

select
    'nonfinite_covar_pop' as check_mode,
    janela_tipo,
    competencia,
    id_subsistema,
    fonte,
    covar_pop_c_p as abs_diff
from joined
where
    covar_pop_c_p is null
    or not isfinite(covar_pop_c_p)

union all

select
    'mart_n_horas_mismatch' as check_mode,
    janela_tipo,
    competencia,
    id_subsistema,
    fonte,
    abs(cast(coalesce(n_horas, -1) - coalesce(exp_n_horas, -2) as double)) as abs_diff
from joined
where n_horas is distinct from exp_n_horas

union all

select
    'unrounded_identity' as check_mode,
    janela_tipo,
    competencia,
    id_subsistema,
    fonte,
    abs(exp_v_real - exp_rhs) as abs_diff
from joined
where
    abs(exp_v_real - exp_rhs)
    > greatest(1e-3, 1e-9 * greatest(abs(exp_v_real), abs(exp_rhs)))

union all

select
    'mart_v_real_mismatch' as check_mode,
    janela_tipo,
    competencia,
    id_subsistema,
    fonte,
    abs(v_real_rs - exp_v_real) as abs_diff
from joined
where abs(v_real_rs - exp_v_real) > greatest(0.01, 1e-9 * abs(exp_v_real))

union all

select
    'mart_v_unif_mismatch' as check_mode,
    janela_tipo,
    competencia,
    id_subsistema,
    fonte,
    abs(v_unif_rs - exp_v_unif) as abs_diff
from joined
where abs(v_unif_rs - exp_v_unif) > greatest(0.01, 1e-9 * abs(exp_v_unif))

union all

select
    'mart_eps_perfil_mismatch' as check_mode,
    janela_tipo,
    competencia,
    id_subsistema,
    fonte,
    abs(eps_perfil_rs - (exp_v_unif - exp_v_real)) as abs_diff
from joined
where
    abs(eps_perfil_rs - (exp_v_unif - exp_v_real))
    > greatest(0.01, 1e-9 * greatest(abs(exp_v_unif), abs(exp_v_real)))

union all

select
    'mart_eps_perfil_vs_rounded' as check_mode,
    janela_tipo,
    competencia,
    id_subsistema,
    fonte,
    cast(abs(eps_perfil_dec - (v_unif_dec - v_real_dec)) as double) as abs_diff
from joined
where abs(eps_perfil_dec - (v_unif_dec - v_real_dec)) > cast(0.01 as decimal(18, 2))

union all

select
    'rounded_odcs' as check_mode,
    janela_tipo,
    competencia,
    id_subsistema,
    fonte,
    abs(v_real_rs - (v_unif_rs + n_horas * covar_pop_c_p)) as abs_diff
from joined
where
    abs(v_real_rs - (v_unif_rs + n_horas * covar_pop_c_p))
    > greatest(
        0.02,
        1e-9 * greatest(abs(v_real_rs), abs(v_unif_rs + n_horas * covar_pop_c_p))
    )
