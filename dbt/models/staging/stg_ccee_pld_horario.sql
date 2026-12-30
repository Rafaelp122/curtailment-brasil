with raw_ccee as (
    select
        mes_referencia,
        submercado,
        periodo_comercializacao,
        dia,
        hora,
        pld_hora
    from read_csv(
        {{ resolve_manifest_files('ccee_pld') }},
        delim = ';',
        header = true,
        all_varchar = true
    )
)

select
    trim(mes_referencia) as mes_referencia,
    cast(substring(trim(mes_referencia), 1, 4) as integer) as ano,
    substring(trim(mes_referencia), 1, 4)
    || '-'
    || substring(trim(mes_referencia), 5, 2) as competencia_mes,
    case upper(trim(submercado))
        when 'NORTE' then 'N'
        when 'NORDESTE' then 'NE'
        when 'SUDESTE' then 'SE'
        when 'SUL' then 'S'
    end as id_subsistema,
    cast(trim(periodo_comercializacao) as integer) as periodo_comercializacao,
    cast(trim(dia) as integer) as dia,
    cast(trim(hora) as integer) as hora,
    make_timestamp(
        cast(substring(trim(mes_referencia), 1, 4) as integer),
        cast(substring(trim(mes_referencia), 5, 2) as integer),
        cast(trim(dia) as integer),
        cast(trim(hora) as integer),
        0,
        0
    ) as data_hora_brt,
    case
        when isfinite(try_cast(trim(pld_hora) as double))
            then cast(trim(pld_hora) as decimal(18, 2))
    end as pld_hora_rs_mwh
from raw_ccee
