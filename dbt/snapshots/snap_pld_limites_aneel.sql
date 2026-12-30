{% snapshot snap_pld_limites_aneel %}

{{
    config(
        target_schema='snapshots',
        unique_key='ano',
        strategy='check',
        check_cols=[
            'ato_oficial',
            'pld_min_rs_mwh',
            'pld_max_estrutural_rs_mwh',
            'pld_max_horario_rs_mwh',
        ],
        invalidate_hard_deletes=True,
    )
}}

    select
        ano,
        ato_oficial,
        pld_min_rs_mwh,
        pld_max_estrutural_rs_mwh,
        pld_max_horario_rs_mwh
    from {{ ref('aneel_pld_limites') }}

{% endsnapshot %}
