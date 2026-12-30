"""Pipeline auxiliar da Fatia 3: verificação pré-dbt, exportação Gold e SHA256SUMS."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import duckdb

EXPECTED_GOLD_FILES: tuple[tuple[str, str], ...] = (
    ("gold.gold_curtailment_hourly", "gold_curtailment_hourly.parquet"),
    ("gold.gold_aggregation_error", "gold_aggregation_error.parquet"),
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    entries: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if line:
                entries.append(json.loads(line))
    return entries


def _latest_committed_entries(
    entries: list[dict[str, Any]],
) -> dict[tuple[str, str], dict[str, Any]]:
    latest: dict[tuple[str, str], dict[str, Any]] = {}
    for entry in entries:
        if entry.get("status") in {"ok", "revised"}:
            src, comp = entry.get("source"), entry.get("competencia")
            if isinstance(src, str) and isinstance(comp, str):
                latest[(src, comp)] = entry
    return latest


def _expected_filename(entry: dict[str, Any]) -> str:
    src = str(entry["source"])
    comp = str(entry["competencia"])
    if src == "ccee_pld":
        return f"pld_horario_{comp}.csv"
    clean_url = str(entry["source_url"]).split("#", 1)[0].split("?", 1)[0]
    return clean_url.rsplit("/", 1)[-1]


def verify_raw(data_dir: Path, raw_dir: Path, *, run_id: str | None = None) -> dict[str, Any]:
    """Revalida manifest.jsonl, quarentena e SHA-256 local antes do dbt build."""
    manifest_path = data_dir / "manifest.jsonl"
    if not manifest_path.is_file():
        raise ValueError(f"Manifest não encontrado: {manifest_path}")

    entries = _read_jsonl(manifest_path)
    if not entries:
        raise ValueError(f"Manifest vazio: {manifest_path}")

    active_run_id = run_id or str(entries[-1].get("run_id", ""))
    quarantined = [
        e for e in entries
        if e.get("run_id") == active_run_id and e.get("status") == "quarantined"
    ]
    if quarantined:
        items = ", ".join(f"{e.get('source')}/{e.get('competencia')}" for e in quarantined)
        raise ValueError(f"Execução {active_run_id} possui recurso(s) em quarentena: {items}")

    committed = _latest_committed_entries(entries)
    if not committed:
        raise ValueError("Nenhum registro ok/revised encontrado no manifest.")

    # Detecta renomeação remota com status=skipped em runner efêmero.
    for entry in entries:
        if entry.get("run_id") == active_run_id and entry.get("status") == "skipped":
            key = (str(entry.get("source")), str(entry.get("competencia")))
            prev = committed.get(key)
            if prev is not None and entry.get("source") != "ccee_pld":
                prev_name = _expected_filename(prev)
                cur_name = _expected_filename(entry)
                if cur_name != prev_name:
                    raise ValueError(
                        f"Renomeação remota com status=skipped em {key[0]}/{key[1]}: "
                        f"manifest={prev_name}, atual={cur_name}"
                    )

    verified = 0
    for (src, comp), entry in sorted(committed.items()):
        expected_sha = entry.get("local_sha256")
        if not isinstance(expected_sha, str) or len(expected_sha) != 64:
            raise ValueError(f"local_sha256 inválido para {src}/{comp}")
        fname = _expected_filename(entry)
        file_path = raw_dir / src / comp / fname
        if not file_path.is_file():
            raise ValueError(f"Arquivo comprometido ausente em disco: {file_path}")
        actual_sha = _sha256_file(file_path)
        if actual_sha != expected_sha:
            raise ValueError(
                f"Divergência de SHA-256 em {src}/{comp} ({fname}): "
                f"esperado={expected_sha}, atual={actual_sha}"
            )
        verified += 1

    return {"run_id": active_run_id, "verified_files": verified}


def _validate_exported_parquets(con: duckdb.DuckDBPyConnection, out_dir: Path) -> dict[str, Any]:
    hourly_p = str(out_dir / "gold_curtailment_hourly.parquet").replace("'", "''")
    error_p = str(out_dir / "gold_aggregation_error.parquet").replace("'", "''")

    hourly_row = con.execute(f"SELECT COUNT(*) FROM read_parquet('{hourly_p}')").fetchone()
    error_row = con.execute(f"SELECT COUNT(*) FROM read_parquet('{error_p}')").fetchone()
    hourly_rows = int(hourly_row[0]) if hourly_row else 0
    error_rows = int(error_row[0]) if error_row else 0
    if hourly_rows <= 0 or error_rows <= 0:
        raise ValueError(
            f"Parquet Gold vazio: hourly={hourly_rows}, aggregation_error={error_rows}"
        )

    checks = (
        (
            "sem_restricao_nonzero",
            f"SELECT COUNT(*) FROM read_parquet('{hourly_p}') "
            "WHERE cod_razaorestricao = 'SEM_RESTRICAO' AND corte_mwh_hora IS DISTINCT FROM 0",
        ),
        (
            "negative_energy",
            f"SELECT COUNT(*) FROM read_parquet('{hourly_p}') "
            "WHERE corte_mwh_hora < 0 OR geracao_mwh_hora < 0",
        ),
        (
            "covariance_identity",
            f"SELECT COUNT(*) FROM read_parquet('{error_p}') "
            "WHERE ABS(v_real_rs - (v_unif_rs + n_horas * covar_pop_c_p)) > "
            "GREATEST(0.02, 1e-9 * GREATEST(ABS(v_real_rs), "
            "ABS(v_unif_rs + n_horas * covar_pop_c_p)))",
        ),
    )
    for name, sql in checks:
        bad_row = con.execute(sql).fetchone()
        bad = int(bad_row[0]) if bad_row else 0
        if bad != 0:
            raise ValueError(f"Validação do Parquet exportado falhou ({name}): {bad} violação(ões)")

    window_rows = con.execute(
        f"""
        SELECT
            janela_tipo,
            fonte,
            MIN(competencia) AS min_comp,
            MAX(competencia) AS max_comp,
            ROUND(SUM(corte_mwh) / 1e6, 3) AS corte_twh,
            ROUND(SUM(geracao_mwh) / 1e6, 3) AS geracao_twh,
            ROUND(SUM(v_real_rs) / 1e6, 2) AS v_real_mi_rs,
            ROUND(SUM(v_unif_rs) / 1e6, 2) AS v_unif_mi_rs,
            ROUND(SUM(eps_perfil_rs) / 1e6, 2) AS eps_perfil_mi_rs,
            SUM(n_telemetry_gap_slots) AS gap_slots
        FROM read_parquet('{error_p}')
        GROUP BY janela_tipo, fonte
        ORDER BY janela_tipo, fonte
        """
    ).fetchall()
    return {"hourly_rows": hourly_rows, "error_rows": error_rows, "window_rows": window_rows}


def _render_summary_md(tag: str, stats: dict[str, Any], revision_count: int) -> str:
    lines = [
        f"## Snapshot Analítico — `{tag}`",
        "",
        f"- **Linhas `gold_curtailment_hourly.parquet`:** `{stats['hourly_rows']:,}`",
        f"- **Linhas `gold_aggregation_error.parquet`:** `{stats['error_rows']:,}`",
        f"- **Revisões registradas (`audit_revisions.jsonl`):** `{revision_count}`",
        "",
        "| Janela | Fonte | Período | Corte (TWh) | Geração (TWh) "
        "| V_real (R$ mi) | V_unif (R$ mi) | eps_perfil (R$ mi) | Lacunas (slots 30 min) |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in stats["window_rows"]:
        janela, fonte, min_c, max_c, c_twh, g_twh, vr, vu, eps, gaps = row
        lines.append(
            f"| `{janela}` | `{fonte}` | `{min_c}` a `{max_c}` | {c_twh} | {g_twh} | "
            f"{vr} | {vu} | {eps} | {gaps} |"
        )
    lines.extend([
        "",
        "> *Nota:* `v_real_rs` representa exposição marginal bruta ao PLD horário "
        "(não equivale a ressarcimento oficial `ESS` da CCEE). "
        "Verifique a integridade dos artefatos com `sha256sum -c SHA256SUMS.txt`.",
        "",
    ])
    return "\n".join(lines)


def export_release(
    db_path: Path,
    data_dir: Path,
    out_dir: Path,
    *,
    tag: str,
    read_only: bool = True,
) -> dict[str, Any]:
    """Exporta Parquets Gold, trilha de manifest/revisões, SHA256SUMS.txt e resumo."""
    if not db_path.is_file():
        raise ValueError(f"Banco DuckDB não encontrado: {db_path}")
    manifest_src = data_dir / "manifest.jsonl"
    if not manifest_src.is_file():
        raise ValueError(f"Manifest não encontrado: {manifest_src}")

    out_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path), read_only=read_only)
    try:
        for relation, filename in EXPECTED_GOLD_FILES:
            dest_escaped = str(out_dir / filename).replace("'", "''")
            con.execute(
                f"COPY {relation} TO '{dest_escaped}' (FORMAT PARQUET, COMPRESSION ZSTD)"
            )
        stats = _validate_exported_parquets(con, out_dir)
    finally:
        con.close()

    shutil.copy2(manifest_src, out_dir / "manifest.jsonl")
    assets = [
        "gold_curtailment_hourly.parquet",
        "gold_aggregation_error.parquet",
        "manifest.jsonl",
    ]
    revisions_src = data_dir / "audit_revisions.jsonl"
    revisions_entries = _read_jsonl(revisions_src)
    revision_count = len(revisions_entries)
    # GitHub Releases rejeita assets de 0 bytes (HTTP 400 Bad Content-Length).
    if revision_count > 0:
        shutil.copy2(revisions_src, out_dir / "audit_revisions.jsonl")
        assets.append("audit_revisions.jsonl")
    checksum_lines = [f"{_sha256_file(out_dir / name)}  {name}" for name in assets]
    (out_dir / "SHA256SUMS.txt").write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")

    summary = _render_summary_md(tag, stats, revision_count)
    (out_dir / "release_summary.md").write_text(summary, encoding="utf-8")
    return {
        "tag": tag,
        "hourly_rows": stats["hourly_rows"],
        "error_rows": stats["error_rows"],
        "revision_count": revision_count,
    }


def _fmt_ptbr(value: float | int | None, decimals: int = 2) -> str:
    if value is None:
        return "N/A"
    if isinstance(value, int):
        return f"{value:,}".replace(",", ".")
    return f"{value:,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def render_report(release_dir: Path, *, tag: str, out_path: Path) -> dict[str, Any]:
    """Gera analysis/README.md a partir dos Parquets Gold e manifests da Release."""
    hourly_file = release_dir / "gold_curtailment_hourly.parquet"
    error_file = release_dir / "gold_aggregation_error.parquet"
    manifest_file = release_dir / "manifest.jsonl"
    revisions_file = release_dir / "audit_revisions.jsonl"
    for req in (hourly_file, error_file, manifest_file):
        if not req.is_file():
            raise ValueError(f"Artefato obrigatório ausente na Release: {req}")

    committed = _latest_committed_entries(_read_jsonl(manifest_file))
    revisions = _read_jsonl(revisions_file)
    by_source: dict[str, int] = {}
    for (src, _), _ in committed.items():
        by_source[src] = by_source.get(src, 0) + 1

    hourly_p = str(hourly_file).replace("'", "''")
    error_p = str(error_file).replace("'", "''")

    con = duckdb.connect()
    try:
        window_stats = con.execute(
            f"""
            WITH month_meta AS (
                SELECT
                    janela_tipo,
                    fonte,
                    competencia,
                    n_horas,
                    24 * DAY(LAST_DAY(STRPTIME(competencia || '-01', '%Y-%m-%d')))
                        AS expected_horas,
                    corte_mwh,
                    geracao_mwh,
                    v_real_rs,
                    v_unif_rs,
                    eps_perfil_rs,
                    pld_medio_simples_rs_mwh,
                    n_telemetry_gap_slots
                FROM read_parquet('{error_p}')
            )
            SELECT
                janela_tipo,
                fonte,
                MIN(competencia),
                MAX(competencia),
                COUNT(DISTINCT competencia) FILTER (WHERE n_horas = expected_horas),
                COUNT(DISTINCT competencia) FILTER (WHERE n_horas < expected_horas),
                CAST(SUM(corte_mwh) / 1e6 AS DOUBLE),
                CAST(SUM(geracao_mwh) / 1e6 AS DOUBLE),
                CAST(SUM(corte_mwh) / NULLIF(SUM(geracao_mwh + corte_mwh), 0) * 100 AS DOUBLE),
                CAST(SUM(pld_medio_simples_rs_mwh * n_horas) / NULLIF(SUM(n_horas), 0) AS DOUBLE),
                CAST(SUM(v_real_rs) / NULLIF(SUM(corte_mwh), 0) AS DOUBLE),
                CAST(SUM(v_real_rs) / 1e6 AS DOUBLE),
                CAST(SUM(v_unif_rs) / 1e6 AS DOUBLE),
                CAST(SUM(eps_perfil_rs) / 1e6 AS DOUBLE),
                CAST(SUM(n_telemetry_gap_slots) AS BIGINT)
            FROM month_meta
            GROUP BY janela_tipo, fonte
            ORDER BY janela_tipo, fonte
            """
        ).fetchall()

        sub_stats = con.execute(
            f"""
            SELECT
                janela_tipo,
                fonte,
                id_subsistema,
                CAST(SUM(corte_mwh) / 1e6 AS DOUBLE),
                CAST(SUM(corte_mwh) / NULLIF(SUM(geracao_mwh + corte_mwh), 0) * 100 AS DOUBLE),
                CAST(SUM(pld_medio_simples_rs_mwh * n_horas) / NULLIF(SUM(n_horas), 0) AS DOUBLE),
                CAST(SUM(v_real_rs) / NULLIF(SUM(corte_mwh), 0) AS DOUBLE),
                CAST(SUM(v_real_rs) / 1e6 AS DOUBLE),
                CAST(SUM(v_unif_rs) / 1e6 AS DOUBLE),
                CAST(SUM(eps_perfil_rs) / 1e6 AS DOUBLE),
                AVG(covar_pop_c_p),
                CAST(SUM(n_telemetry_gap_slots) AS BIGINT)
            FROM read_parquet('{error_p}')
            GROUP BY janela_tipo, fonte, id_subsistema
            ORDER BY janela_tipo, fonte, id_subsistema
            """
        ).fetchall()

        motivo_stats = con.execute(
            f"""
            WITH filtered AS (
                SELECT
                    cod_razaorestricao,
                    corte_mwh_hora,
                    valor_estimado_rs,
                    n_telemetry_gap_slots
                FROM read_parquet('{hourly_p}')
                WHERE is_dual_source_window = TRUE
                  AND has_pld = TRUE
                  AND cod_razaorestricao <> 'SEM_RESTRICAO'
            ),
            totals AS (
                SELECT COALESCE(SUM(corte_mwh_hora), 0) AS total_corte FROM filtered
            )
            SELECT
                f.cod_razaorestricao,
                CAST(COALESCE(SUM(f.corte_mwh_hora), 0) / 1e6 AS DOUBLE) AS corte_twh,
                CAST(
                    COALESCE(SUM(f.corte_mwh_hora), 0) / NULLIF(MAX(t.total_corte), 0) * 100
                    AS DOUBLE
                ) AS share_pct,
                CAST(COALESCE(SUM(f.valor_estimado_rs), 0) / 1e6 AS DOUBLE) AS valor_mi_rs,
                CAST(SUM(f.n_telemetry_gap_slots) AS BIGINT) AS gap_slots
            FROM filtered AS f
            CROSS JOIN totals AS t
            GROUP BY f.cod_razaorestricao
            ORDER BY corte_twh DESC, f.cod_razaorestricao
            """
        ).fetchall()

        hourly_profile = con.execute(
            f"""
            WITH hora_fonte AS (
                SELECT
                    fonte,
                    data_hora_brt,
                    EXTRACT(HOUR FROM data_hora_brt)::INTEGER AS hora_brt,
                    COALESCE(SUM(corte_mwh_hora), 0) AS corte_mwh_total
                FROM read_parquet('{hourly_p}')
                WHERE is_dual_source_window = TRUE
                  AND has_pld = TRUE
                GROUP BY fonte, data_hora_brt, EXTRACT(HOUR FROM data_hora_brt)::INTEGER
            ),
            hora_pld AS (
                SELECT
                    id_subsistema,
                    data_hora_brt,
                    EXTRACT(HOUR FROM data_hora_brt)::INTEGER AS hora_brt,
                    MAX(pld_hora_rs_mwh) AS pld_h
                FROM read_parquet('{hourly_p}')
                WHERE is_dual_source_window = TRUE
                  AND has_pld = TRUE
                GROUP BY id_subsistema, data_hora_brt, EXTRACT(HOUR FROM data_hora_brt)::INTEGER
            ),
            corte_avg AS (
                SELECT
                    hora_brt,
                    AVG(CASE WHEN fonte = 'EOL' THEN corte_mwh_total END) AS eol_avg,
                    AVG(CASE WHEN fonte = 'UFV' THEN corte_mwh_total END) AS ufv_avg
                FROM hora_fonte
                GROUP BY hora_brt
            ),
            pld_avg AS (
                SELECT
                    hora_brt,
                    AVG(CAST(pld_h AS DOUBLE)) AS pld_medio
                FROM hora_pld
                GROUP BY hora_brt
            )
            SELECT
                p.hora_brt,
                CAST(COALESCE(c.eol_avg, 0) AS DOUBLE),
                CAST(COALESCE(c.ufv_avg, 0) AS DOUBLE),
                CAST(p.pld_medio AS DOUBLE)
            FROM pld_avg AS p
            LEFT JOIN corte_avg AS c ON p.hora_brt = c.hora_brt
            ORDER BY p.hora_brt
            """
        ).fetchall()

        total_slots_row = con.execute(
            f"""
            SELECT
                COUNT(*) AS n_groups,
                SUM(n_telemetry_gap_slots) AS gap_slots
            FROM read_parquet('{hourly_p}')
            WHERE is_dual_source_window = TRUE AND has_pld = TRUE
            """
        ).fetchone()
    finally:
        con.close()

    src_summary = ", ".join(f"`{k}`: `{v}`" for k, v in sorted(by_source.items()))
    gap_total = int(total_slots_row[1] or 0) if total_slots_row else 0
    hours_labels = ", ".join(f'"{int(r[0]):02d}"' for r in hourly_profile)
    eol_series = ", ".join(f"{float(r[1]):.1f}" for r in hourly_profile)
    ufv_series = ", ".join(f"{float(r[2]):.1f}" for r in hourly_profile)
    pld_series = ", ".join(f"{float(r[3]):.2f}" for r in hourly_profile)

    md: list[str] = [
        f"# Relatório Analítico — Curtailment Renovável no Brasil (`{tag}`)",
        "",
        "Relatório gerado de forma determinística a partir dos Parquets Gold publicados na "
        f"GitHub Release **`{tag}`** (`scripts/publish_pipeline.py render-report`).",
        "",
        "## 1. Metadados e Reprodutibilidade",
        "",
        f"- **Release:** `{tag}`",
        f"- **Recursos comprometidos (`manifest.jsonl`):** `{len(committed)}` ({src_summary})",
        f"- **Revisões retroativas (`audit_revisions.jsonl`):** `{len(revisions)}`",
        f"- **Lacunas de telemetria (`dual_source` com PLD):** "
        f"`{_fmt_ptbr(gap_total, 0)}` slots de 30 min",
        "",
        "```bash",
        f"gh release download {tag} --dir /tmp/curtailment-{tag}",
        f"(cd /tmp/curtailment-{tag} && sha256sum -c SHA256SUMS.txt)",
        f"uv run python scripts/publish_pipeline.py render-report "
        f"--release-dir /tmp/curtailment-{tag} --tag {tag} --out analysis/README.md",
        "```",
        "",
        "## 2. Resumo por Janela Temporal e Fonte",
        "",
        "A janela **`dual_source`** (`>= 2024-04`) é mantida segregada de **`eol_historico`** "
        "(`2021-10` a `2024-03`).",
        "",
        "| Janela | Fonte | Período | Meses fech./abertos | Corte (TWh) | Geração (TWh) "
        "| Taxa (%) | PLD Simples (R$/MWh) | PLD Cortado (R$/MWh) | V_real (R$ mi) "
        "| V_unif (R$ mi) | eps_perfil (R$ mi) | Lacunas (slots 30 min) |",
        "| --- | --- | --- | :---: | ---: | ---: | ---: "
        "| ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in window_stats:
        (
            janela, fonte, min_c, max_c, m_closed, m_open, c_twh, g_twh, taxa,
            pld_s, pld_c, vr, vu, eps, gaps,
        ) = r
        md.append(
            f"| `{janela}` | `{fonte}` | `{min_c}` a `{max_c}` | {m_closed}/{m_open} | "
            f"{_fmt_ptbr(c_twh, 3)} | {_fmt_ptbr(g_twh, 3)} | {_fmt_ptbr(taxa, 2)} | "
            f"{_fmt_ptbr(pld_s, 2)} | {_fmt_ptbr(pld_c, 2)} | {_fmt_ptbr(vr, 2)} | "
            f"{_fmt_ptbr(vu, 2)} | {_fmt_ptbr(eps, 2)} | {_fmt_ptbr(int(gaps), 0)} |"
        )

    md.extend([
        "",
        "## 3. Erro de Perfil por Subsistema (`eps_perfil_rs = V_unif - V_real`)",
        "",
        "Sinal positivo indica que a média simples **superestima** a exposição marginal "
        "(típico de cortes concentrados no vale solar do meio-dia). Sinal negativo indica "
        "**subestimação** (cortes mais intensos em horas caras). `COVAR_POP` médio reportado "
        "apenas para inspeção de sinal; a identidade exata vale em cada mês/recorte.",
        "",
        "| Janela | Fonte | Subsistema | Corte (TWh) | Taxa (%) | PLD Simples | PLD Cortado "
        "| V_real (R$ mi) | V_unif (R$ mi) | eps_perfil (R$ mi) | COVAR_POP médio | Lacunas |",
        "| --- | --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for r in sub_stats:
        janela, fonte, sub, c_twh, taxa, pld_s, pld_c, vr, vu, eps, cov_avg, gaps = r
        md.append(
            f"| `{janela}` | `{fonte}` | `{sub}` | {_fmt_ptbr(c_twh, 3)} | {_fmt_ptbr(taxa, 2)} | "
            f"{_fmt_ptbr(pld_s, 2)} | {_fmt_ptbr(pld_c, 2)} | {_fmt_ptbr(vr, 2)} | "
            f"{_fmt_ptbr(vu, 2)} | {_fmt_ptbr(eps, 2)} | {_fmt_ptbr(cov_avg, 2)} | "
            f"{_fmt_ptbr(int(gaps), 0)} |"
        )

    md.extend([
        "",
        "## 4. Decomposição por Razão de Restrição (`dual_source`, com PLD)",
        "",
        "| Razão (`RO-AO.BR.13`) | Corte (TWh) | Participação (%) "
        "| Exposição Marginal (R$ mi) | Lacunas |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for r in motivo_stats:
        cod, c_twh, share, val_mi, gaps = r
        md.append(
            f"| `{cod}` | {_fmt_ptbr(c_twh, 3)} | {_fmt_ptbr(share, 2)} | "
            f"{_fmt_ptbr(val_mi, 2)} | {_fmt_ptbr(int(gaps), 0)} |"
        )

    md.extend([
        "",
        "## 5. Perfil Horário Médio (`dual_source`, `America/Sao_Paulo`)",
        "",
        "```mermaid",
        "xychart-beta",
        '    title "Corte medio horario por fonte (dual_source, MWh/h)"',
        f"    x-axis [{hours_labels}]",
        '    y-axis "MWh/h"',
        f"    line [{eol_series}]",
        f"    line [{ufv_series}]",
        "```",
        "",
        "*(Linha 1: `EOL`; Linha 2: `UFV`.)*",
        "",
        "```mermaid",
        "xychart-beta",
        '    title "PLD medio horario entre submercados (dual_source, R$/MWh)"',
        f"    x-axis [{hours_labels}]",
        '    y-axis "R$/MWh"',
        f"    bar [{pld_series}]",
        "```",
        "",
        "| Hora (BRT) | EOL médio (MWh/h) | UFV médio (MWh/h) | PLD médio (R$/MWh) |",
        "| :---: | ---: | ---: | ---: |",
    ])
    for r in hourly_profile:
        hora, eol_v, ufv_v, pld_v = r
        md.append(
            f"| `{int(hora):02d}h` | {_fmt_ptbr(eol_v, 1)} | {_fmt_ptbr(ufv_v, 1)} | "
            f"{_fmt_ptbr(pld_v, 2)} |"
        )

    md.extend([
        "",
        "## 6. Escopo, Limitações e Tese Transferível",
        "",
        "- **Não equivale a `ESS`:** `valor_estimado_rs` e `v_real_rs` representam exposição "
        "marginal bruta ao PLD horário no MCP, sem franquias (`REN 1.030/2022`), contratos "
        "bilaterais (`PPA`/`ECONT`) nem medições individuais do `SMF`.",
        "- **Escopo físico centralizado:** cobre `Conjuntos`, `TIPO I`, `TIPO II-B` e "
        "`TIPO II-C` (fora `Tipo III` e `MMGD`). Lacunas de telemetria (`has_telemetry_gap`) "
        "são preservadas como `NULL` na Silver e contabilizadas em `n_telemetry_gap_slots`, "
        "tornando o volume cortado o **limite inferior apurado**.",
        "- **Razão `PAR`:** significa Restrição Indicada no Parecer de Acesso (não parada "
        "programada).",
        "- **Tese transferível:** ilustra **precificação dinâmica sob restrição de capacidade** — "
        "multiplicar volume agregado por preço médio esconde a covariância "
        "`N * COVAR_POP(C_h, P_h)` e pode errar o impacto financeiro em sinais opostos "
        "conforme o perfil horário de cada ativo.",
        "",
    ])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(md), encoding="utf-8")
    return {"tag": tag, "committed": len(committed), "revisions": len(revisions)}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Verificação e empacotamento Gold para Release.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    ver_p = sub.add_parser("verify-raw", help="Revalida quarentena e SHA-256 antes do dbt build.")
    ver_p.add_argument("--data-dir", type=Path, default=Path("data"))
    ver_p.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    ver_p.add_argument("--run-id", default=None)

    exp_p = sub.add_parser("export-release", help="Exporta Parquets Gold e SHA256SUMS.txt.")
    exp_p.add_argument("--duckdb-path", type=Path, default=Path("data/curtailment.duckdb"))
    exp_p.add_argument("--data-dir", type=Path, default=Path("data"))
    exp_p.add_argument("--out-dir", type=Path, default=Path("release"))
    exp_p.add_argument("--tag", required=True)

    rep_p = sub.add_parser("render-report", help="Gera analysis/README.md da Release publicada.")
    rep_p.add_argument("--release-dir", type=Path, required=True)
    rep_p.add_argument("--tag", required=True)
    rep_p.add_argument("--out", type=Path, default=Path("analysis/README.md"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "verify-raw":
            info = verify_raw(args.data_dir, args.raw_dir, run_id=args.run_id)
            print(f"OK verify-raw: run_id={info['run_id']} arquivos={info['verified_files']}")
        elif args.cmd == "export-release":
            info = export_release(args.duckdb_path, args.data_dir, args.out_dir, tag=args.tag)
            print(
                f"OK export-release: tag={info['tag']} "
                f"hourly={info['hourly_rows']} error={info['error_rows']} "
                f"revisoes={info['revision_count']}"
            )
        else:
            info = render_report(args.release_dir, tag=args.tag, out_path=args.out)
            print(
                f"OK render-report: tag={info['tag']} "
                f"recursos={info['committed']} revisoes={info['revisions']}"
            )
    except ValueError as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
