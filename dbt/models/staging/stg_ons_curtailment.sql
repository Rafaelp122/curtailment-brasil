with raw_ons as (
    select
        'EOL' as fonte,
        id_subsistema,
        id_ons,
        ceg,
        din_instante,
        val_geracao,
        val_geracaolimitada,
        val_geracaoreferencia,
        val_geracaoreferenciafinal,
        cod_razaorestricao,
        val_geracaonaorealizadaapurada,
        val_geracaonaorealizadaapuradafinal
    from read_parquet({{ resolve_manifest_files('ons_eol') }}, union_by_name = false)

    union all

    select
        'UFV' as fonte,
        id_subsistema,
        id_ons,
        ceg,
        din_instante,
        val_geracao,
        val_geracaolimitada,
        val_geracaoreferencia,
        val_geracaoreferenciafinal,
        cod_razaorestricao,
        val_geracaonaorealizadaapurada,
        val_geracaonaorealizadaapuradafinal
    from read_parquet({{ resolve_manifest_files('ons_ufv') }}, union_by_name = false)
),

normalized as (
    select
        cast(fonte as varchar) as fonte,
        upper(trim(id_subsistema)) as id_subsistema,
        trim(id_ons) as id_ons,
        nullif(nullif(trim(ceg), ''), '-') as ceg,
        cast(din_instante as timestamp) as din_instante,
        date_trunc('hour', cast(din_instante as timestamp)) as data_hora_brt,
        strftime(cast(din_instante as timestamp), '%Y-%m') as competencia,
        cast(din_instante as timestamp) >= timestamp '2024-04-01 00:00:00' as is_dual_source_window,
        val_geracao,
        val_geracaolimitada,
        val_geracaoreferencia,
        val_geracaoreferenciafinal,
        nullif(upper(trim(cod_razaorestricao)), '') as cod_razaorestricao_raw,
        val_geracaonaorealizadaapurada,
        val_geracaonaorealizadaapuradafinal,
        (
            val_geracaolimitada is not null
            or nullif(upper(trim(cod_razaorestricao)), '') is not null
        ) as is_restricted
    from raw_ons
),

enriched as (
    select
        fonte,
        id_subsistema,
        id_ons,
        ceg,
        din_instante,
        data_hora_brt,
        competencia,
        is_dual_source_window,
        is_restricted,
        (
            is_restricted
            and val_geracaonaorealizadaapuradafinal is null
            and val_geracaoreferenciafinal is null
        ) as has_telemetry_gap,
        case
            when not is_restricted then 'SEM_RESTRICAO'
            else coalesce(cod_razaorestricao_raw, 'OUT')
        end as cod_razaorestricao,
        cod_razaorestricao_raw,
        val_geracao,
        val_geracaolimitada,
        val_geracaoreferencia,
        val_geracaoreferenciafinal,
        val_geracaonaorealizadaapurada,
        val_geracaonaorealizadaapuradafinal
    from normalized
)

select
    fonte,
    id_subsistema,
    id_ons,
    ceg,
    din_instante,
    data_hora_brt,
    competencia,
    is_dual_source_window,
    is_restricted,
    has_telemetry_gap,
    cod_razaorestricao,
    cod_razaorestricao_raw,
    val_geracao,
    val_geracaolimitada,
    val_geracaoreferencia,
    val_geracaoreferenciafinal,
    val_geracaonaorealizadaapurada,
    val_geracaonaorealizadaapuradafinal,
    case
        when val_geracao is not null and isfinite(val_geracao)
            then cast(cast(val_geracao as decimal(18, 6)) * 0.5 as decimal(18, 6))
    end as geracao_mwh,
    case
        when not is_restricted then cast(0 as decimal(18, 6))
        when has_telemetry_gap or val_geracao is null or not isfinite(val_geracao) then null
        when val_geracaonaorealizadaapuradafinal is not null
            then case
                when isfinite(val_geracaonaorealizadaapuradafinal)
                    then cast(
                        cast(val_geracaonaorealizadaapuradafinal as decimal(18, 6)) * 0.5
                        as decimal(18, 6)
                    )
            end
        when val_geracaoreferenciafinal is not null and isfinite(val_geracaoreferenciafinal)
            then cast(
                cast(
                    greatest(0, val_geracaoreferenciafinal - val_geracao) as decimal(18, 6)
                ) * 0.5
                as decimal(18, 6)
            )
    end as corte_mwh
from enriched
