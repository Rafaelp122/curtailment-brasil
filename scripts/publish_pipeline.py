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
    revisions_src = data_dir / "audit_revisions.jsonl"
    revisions_dest = out_dir / "audit_revisions.jsonl"
    if revisions_src.is_file():
        shutil.copy2(revisions_src, revisions_dest)
    else:
        revisions_dest.write_text("", encoding="utf-8")
    revision_count = len(_read_jsonl(revisions_dest))

    assets = [
        "gold_curtailment_hourly.parquet",
        "gold_aggregation_error.parquet",
        "manifest.jsonl",
        "audit_revisions.jsonl",
    ]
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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "verify-raw":
            info = verify_raw(args.data_dir, args.raw_dir, run_id=args.run_id)
            print(f"OK verify-raw: run_id={info['run_id']} arquivos={info['verified_files']}")
        else:
            info = export_release(args.duckdb_path, args.data_dir, args.out_dir, tag=args.tag)
            print(
                f"OK export-release: tag={info['tag']} "
                f"hourly={info['hourly_rows']} error={info['error_rows']} "
                f"revisoes={info['revision_count']}"
            )
    except ValueError as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
