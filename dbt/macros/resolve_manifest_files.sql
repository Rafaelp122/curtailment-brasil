{% macro resolve_manifest_files(source_name) -%}
    {%- if not execute -%}
        {{ return([]) }}
    {%- endif -%}

    {%- set allowed_sources = ['ons_eol', 'ons_ufv', 'ccee_pld'] -%}
    {%- if source_name not in allowed_sources -%}
        {% do exceptions.raise_compiler_error(
            "source_name inválido em resolve_manifest_files: " ~ source_name
        ) %}
    {%- endif -%}

    {%- set manifest_path = var('manifest_path', '') | string -%}
    {%- set raw_dir = var('raw_dir', '') | string -%}

    {%- if target.name == 'prod' -%}
        {%- if manifest_path == '' or raw_dir == ''
            or 'tests/fixtures' in manifest_path or 'tests/fixtures' in raw_dir -%}
            {% do exceptions.raise_compiler_error(
                "target=prod exige --vars explícito apontando para manifest.jsonl e raw_dir "
                ~ "de produção (nunca tests/fixtures)."
            ) %}
        {%- endif -%}
    {%- endif -%}

    {%- for label, candidate in [('manifest_path', manifest_path), ('raw_dir', raw_dir)] -%}
        {%- if candidate == '' -%}
            {% do exceptions.raise_compiler_error(label ~ " não pode ser vazio.") %}
        {%- endif -%}
        {%- for ch in ['*', '?', '[', ']', '\n', '\r', "'"] -%}
            {%- if ch in candidate -%}
                {% do exceptions.raise_compiler_error(
                    label ~ " contém caractere não permitido: " ~ candidate
                ) %}
            {%- endif -%}
        {%- endfor -%}
    {%- endfor -%}

    {%- set manifest_escaped = manifest_path | replace("'", "''") -%}
    {%- set source_escaped = source_name | replace("'", "''") -%}
    {%- set comp_regex = '^\\d{4}$' if source_name == 'ccee_pld' else '^\\d{4}-\\d{2}$' -%}

    {%- set manifest_exists_sql -%}
        select count(*) from glob('{{ manifest_escaped }}')
    {%- endset -%}
    {%- set manifest_exists = run_query(manifest_exists_sql).columns[0].values()[0] -%}
    {%- if manifest_exists != 1 -%}
        {% do exceptions.raise_compiler_error(
            "Manifest ausente ou ambíguo: " ~ manifest_path
        ) %}
    {%- endif -%}

    {# Depende de preserve_insertion_order=true (padrão DuckDB) para ordem append-only. #}
    {%- set query_sql -%}
        with raw_lines as (
            select
                row_number() over () as row_seq,
                run_id,
                source,
                competencia,
                source_url,
                local_sha256,
                row_count,
                schema_hash,
                status,
                fetched_at_utc
            from read_json(
                '{{ manifest_escaped }}',
                format = 'newline_delimited',
                columns = {
                    run_id: 'VARCHAR',
                    source: 'VARCHAR',
                    competencia: 'VARCHAR',
                    source_url: 'VARCHAR',
                    local_sha256: 'VARCHAR',
                    row_count: 'BIGINT',
                    schema_hash: 'VARCHAR',
                    status: 'VARCHAR',
                    fetched_at_utc: 'VARCHAR'
                }
            )
        ),
        latest as (
            select
                run_id,
                source,
                competencia,
                source_url,
                local_sha256,
                row_count,
                schema_hash,
                fetched_at_utc
            from raw_lines
            where source = '{{ source_escaped }}'
              and status in ('ok', 'revised')
            qualify row_number() over (
                partition by source, competencia
                order by row_seq desc
            ) = 1
        ),
        resolved as (
            select
                coalesce(competencia, '') as competencia,
                case
                    when source = 'ccee_pld'
                        then 'pld_horario_' || coalesce(competencia, '') || '.csv'
                    else regexp_extract(
                        split_part(split_part(coalesce(source_url, ''), '#', 1), '?', 1),
                        '[^/]+$',
                        0
                    )
                end as filename,
                run_id,
                source_url,
                local_sha256,
                row_count,
                schema_hash,
                fetched_at_utc
            from latest
        )
        select
            competencia,
            filename,
            case
                when run_id is null or trim(run_id) = '' then 'run_id nulo/vazio'
                when source_url is null or trim(source_url) = '' then 'source_url nulo/vazio'
                when fetched_at_utc is null or trim(fetched_at_utc) = ''
                    then 'fetched_at_utc nulo/vazio'
                when not regexp_matches(competencia, '{{ comp_regex }}')
                    then 'competencia inválida'
                when filename = '' or not regexp_matches(filename, '^[A-Za-z0-9._-]+$')
                    or contains(filename, '..')
                    then 'filename inválido'
                when local_sha256 is null or length(local_sha256) <> 64
                    then 'local_sha256 inválido'
                when schema_hash is null or length(schema_hash) <> 64
                    then 'schema_hash inválido'
                when row_count is null or row_count <= 0
                    then 'row_count inválido'
                else ''
            end as invalid_reason
        from resolved
        order by competencia
    {%- endset -%}

    {%- set result = run_query(query_sql) -%}
    {%- if result | length == 0 -%}
        {% do exceptions.raise_compiler_error(
            "Nenhum registro ok/revised no manifest para source=" ~ source_name
        ) %}
    {%- endif -%}

    {%- set paths = [] -%}
    {%- set raw_trimmed = raw_dir.rstrip('/') -%}
    {%- for row in result.rows -%}
        {%- set comp = row[0] | string -%}
        {%- set fname = row[1] | string -%}
        {%- set invalid_reason = row[2] | string -%}
        {%- if invalid_reason != '' -%}
            {% do exceptions.raise_compiler_error(
                "Registro inválido no manifest (" ~ source_name ~ "/" ~ comp ~ "): "
                ~ invalid_reason ~ " (arquivo=" ~ fname ~ ")"
            ) %}
        {%- endif -%}
        {%- set full_path = raw_trimmed ~ '/' ~ source_name ~ '/' ~ comp ~ '/' ~ fname -%}
        {%- set file_escaped = full_path | replace("'", "''") -%}
        {%- set exists_sql -%}
            select count(*) from glob('{{ file_escaped }}')
        {%- endset -%}
        {%- set exists_count = run_query(exists_sql).columns[0].values()[0] -%}
        {%- if exists_count != 1 -%}
            {% do exceptions.raise_compiler_error(
                "Arquivo comprometido no manifest ausente ou ambíguo: " ~ full_path
            ) %}
        {%- endif -%}
        {% do paths.append("'" ~ file_escaped ~ "'") %}
    {%- endfor -%}

    {{ return('[' ~ (paths | join(', ')) ~ ']') }}
{%- endmacro %}
