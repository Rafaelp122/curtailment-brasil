"""Gerador determinístico de fixtures sintéticas offline para dbt-duckdb."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import duckdb

from ingestion.config import (
    CCEE_ALLOWLIST_COLUMNS,
    DATASET_SPECS,
    ONS_ALLOWLIST_COLUMNS,
    SourceName,
)
from ingestion.storage import validate_with_duckdb

SUBMERCADO_TO_SIGLA: tuple[tuple[str, str], ...] = (
    ("NORTE", "N"),
    ("NORDESTE", "NE"),
    ("SUDESTE", "SE"),
    ("SUL", "S"),
)
DEFAULT_FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "dbt"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _pld_curve_value(year: int, hour: int, sigla: str) -> float:
    base_by_sub = {"N": -5.0, "NE": 0.0, "SE": 12.0, "S": 8.0}[sigla]
    if year == 2024:
        floor, ceil = 61.07, 1470.57
        raw = 95.0 if 9 <= hour <= 15 else (420.0 if 18 <= hour <= 22 else 185.0)
    elif year == 2025:
        floor, ceil = 58.60, 1542.23
        if hour == 0 and sigla == "NE":
            return 306.74
        raw = 72.0 if 10 <= hour <= 15 else (680.0 if 18 <= hour <= 22 else 280.0)
    else:
        floor, ceil = 57.31, 1611.04
        raw = 65.0 if 10 <= hour <= 15 else (590.0 if 18 <= hour <= 22 else 240.0)
    return round(min(ceil, max(floor, raw + base_by_sub)), 2)


def _write_ccee_csv(path: Path, year: int, days: list[date], *, zero_pad_hour: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [";".join(CCEE_ALLOWLIST_COLUMNS)]
    for day in days:
        mes_ref = day.strftime("%Y%m")
        dia_str = f"{day.day:02d}"
        for submercado, sigla in SUBMERCADO_TO_SIGLA:
            for hour in range(24):
                pc = (day.day - 1) * 24 + hour + 1
                hora_str = f"{hour:02d}" if zero_pad_hour else str(hour)
                pld = _pld_curve_value(year, hour, sigla)
                lines.append(f"{mes_ref};{submercado};{pc};{dia_str};{hora_str};{pld:.2f}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _ons_row(
    *,
    id_subsistema: str,
    nom_subsistema: str,
    id_ons: str,
    din_instante: datetime,
    val_geracao: float,
    val_geracaolimitada: float | None = None,
    val_geracaoreferenciafinal: float | None = None,
    cod_razaorestricao: str | None = None,
    val_geracaonaorealizadaapuradafinal: float | None = None,
    ceg: str = "-",
) -> tuple[Any, ...]:
    restricted = val_geracaolimitada is not None or cod_razaorestricao is not None
    mins = 30 if restricted else 0
    return (
        id_subsistema,
        nom_subsistema,
        "BA" if id_subsistema == "NE" else ("MG" if id_subsistema == "SE" else id_subsistema),
        "BAHIA" if id_subsistema == "NE" else nom_subsistema,
        id_ons,
        id_ons,
        ceg,
        din_instante,
        val_geracao,
        val_geracaolimitada,
        max(val_geracao, val_geracaoreferenciafinal or val_geracao),
        val_geracaoreferenciafinal,
        val_geracaoreferenciafinal,
        cod_razaorestricao,
        "LOC" if restricted else None,
        "fixture" if restricted else None,
        "P1",
        "SE P1",
        "AG1",
        val_geracaonaorealizadaapuradafinal,
        val_geracaonaorealizadaapuradafinal,
        mins if cod_razaorestricao == "REL" else 0,
        mins if cod_razaorestricao == "CNF" else 0,
        mins if cod_razaorestricao == "ENE" else 0,
        mins,
    )


def _write_ons_parquet(path: Path, rows: list[tuple[Any, ...]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    try:
        con.execute(
            """
            CREATE TABLE staging_rows (
                id_subsistema VARCHAR,
                nom_subsistema VARCHAR,
                id_estado VARCHAR,
                nom_estado VARCHAR,
                nom_usina VARCHAR,
                id_ons VARCHAR,
                ceg VARCHAR,
                din_instante TIMESTAMP,
                val_geracao DOUBLE,
                val_geracaolimitada DOUBLE,
                val_disponibilidade DOUBLE,
                val_geracaoreferencia DOUBLE,
                val_geracaoreferenciafinal DOUBLE,
                cod_razaorestricao VARCHAR,
                cod_origemrestricao VARCHAR,
                dsc_restricao VARCHAR,
                id_pontoconexao VARCHAR,
                nom_pontoconexao VARCHAR,
                nom_agenteoperador VARCHAR,
                val_geracaonaorealizadaapurada DOUBLE,
                val_geracaonaorealizadaapuradafinal DOUBLE,
                num_minutos_rel BIGINT,
                num_minutos_cnf BIGINT,
                num_minutos_ene BIGINT,
                num_minutos_restricao BIGINT
            )
            """
        )
        placeholders = ", ".join("?" for _ in ONS_ALLOWLIST_COLUMNS)
        con.executemany(f"INSERT INTO staging_rows VALUES ({placeholders})", rows)
        escaped = str(path).replace("'", "''")
        con.execute(f"COPY staging_rows TO '{escaped}' (FORMAT PARQUET)")
    finally:
        con.close()


def _month_days(year: int, month: int) -> list[date]:
    cur = date(year, month, 1)
    days: list[date] = []
    while cur.month == month:
        days.append(cur)
        cur += timedelta(days=1)
    return days


def _iter_slots(days: list[date]) -> list[datetime]:
    slots: list[datetime] = []
    for day in days:
        start = datetime(day.year, day.month, day.day, 0, 0)
        for idx in range(48):
            slots.append(start + timedelta(minutes=30 * idx))
    return slots


def _build_eol_2024_03() -> list[tuple[Any, ...]]:
    rows: list[tuple[Any, ...]] = []
    for ts in _iter_slots(_month_days(2024, 3)):
        if 18 <= ts.hour <= 22:
            rows.append(
                _ons_row(
                    id_subsistema="NE",
                    nom_subsistema="NORDESTE",
                    id_ons="CJU_EOL_NE_HIST",
                    din_instante=ts,
                    val_geracao=40.0,
                    val_geracaolimitada=40.0,
                    val_geracaoreferenciafinal=65.0,
                    cod_razaorestricao="ENE",
                    val_geracaonaorealizadaapuradafinal=25.0,
                )
            )
        else:
            rows.append(
                _ons_row(
                    id_subsistema="NE",
                    nom_subsistema="NORDESTE",
                    id_ons="CJU_EOL_NE_HIST",
                    din_instante=ts,
                    val_geracao=55.0,
                )
            )
    return rows


def _build_eol_2025_08() -> list[tuple[Any, ...]]:
    rows: list[tuple[Any, ...]] = []
    for ts in _iter_slots(_month_days(2025, 8)):
        # CJU_BABAB (NE): casos de borda explícitos + exemplo exato do STTM
        if ts == datetime(2025, 8, 1, 0, 0):
            rows.append(
                _ons_row(
                    id_subsistema="NE", nom_subsistema="NORDESTE", id_ons="CJU_BABAB",
                    din_instante=ts, val_geracao=73.746, val_geracaolimitada=73.746,
                    val_geracaoreferenciafinal=128.100, cod_razaorestricao="REL",
                    val_geracaonaorealizadaapuradafinal=54.354,
                )
            )
        elif ts == datetime(2025, 8, 1, 0, 30):
            rows.append(
                _ons_row(
                    id_subsistema="NE", nom_subsistema="NORDESTE", id_ons="CJU_BABAB",
                    din_instante=ts, val_geracao=74.155, val_geracaolimitada=74.155,
                    val_geracaoreferenciafinal=128.100, cod_razaorestricao="REL",
                    val_geracaonaorealizadaapuradafinal=53.945,
                )
            )
        elif ts in {datetime(2025, 8, 1, 1, 0), datetime(2025, 8, 1, 1, 30)}:
            # Lacuna completa nas duas meias-horas (corte_mwh_hora = NULL, n_gap = 2)
            rows.append(
                _ons_row(
                    id_subsistema="NE", nom_subsistema="NORDESTE", id_ons="CJU_BABAB",
                    din_instante=ts, val_geracao=30.0, val_geracaolimitada=10.0,
                    val_geracaoreferenciafinal=None, cod_razaorestricao="ENE",
                    val_geracaonaorealizadaapuradafinal=None,
                )
            )
        elif ts == datetime(2025, 8, 1, 2, 0):
            # Lacuna parcial (:00 nulo, :30 válido -> soma 10.0 MWh, n_gap = 1)
            rows.append(
                _ons_row(
                    id_subsistema="NE", nom_subsistema="NORDESTE", id_ons="CJU_BABAB",
                    din_instante=ts, val_geracao=30.0, val_geracaolimitada=10.0,
                    val_geracaoreferenciafinal=None, cod_razaorestricao="ENE",
                    val_geracaonaorealizadaapuradafinal=None,
                )
            )
        elif ts == datetime(2025, 8, 1, 2, 30):
            rows.append(
                _ons_row(
                    id_subsistema="NE", nom_subsistema="NORDESTE", id_ons="CJU_BABAB",
                    din_instante=ts, val_geracao=30.0, val_geracaolimitada=10.0,
                    val_geracaoreferenciafinal=50.0, cod_razaorestricao="ENE",
                    val_geracaonaorealizadaapuradafinal=20.0,
                )
            )
        elif ts == datetime(2025, 8, 1, 3, 0):
            # OR defensivo: val_geracaolimitada != NULL e cod_razaorestricao == NULL -> OUT
            rows.append(
                _ons_row(
                    id_subsistema="NE", nom_subsistema="NORDESTE", id_ons="CJU_BABAB",
                    din_instante=ts, val_geracao=20.0, val_geracaolimitada=10.0,
                    val_geracaoreferenciafinal=24.0, cod_razaorestricao=None,
                    val_geracaonaorealizadaapuradafinal=4.0,
                )
            )
        elif ts == datetime(2025, 8, 1, 3, 30):
            # Razão PAR (Parecer de Acesso)
            rows.append(
                _ons_row(
                    id_subsistema="NE", nom_subsistema="NORDESTE", id_ons="CJU_BABAB",
                    din_instante=ts, val_geracao=15.0, val_geracaolimitada=5.0,
                    val_geracaoreferenciafinal=21.0, cod_razaorestricao="PAR",
                    val_geracaonaorealizadaapuradafinal=6.0,
                )
            )
        elif ts == datetime(2025, 8, 1, 4, 0):
            # Fallback determinístico (GNRaf NULL, ref_final não nulo)
            rows.append(
                _ons_row(
                    id_subsistema="NE", nom_subsistema="NORDESTE", id_ons="CJU_BABAB",
                    din_instante=ts, val_geracao=30.0, val_geracaolimitada=30.0,
                    val_geracaoreferenciafinal=80.0, cod_razaorestricao="CNF",
                    val_geracaonaorealizadaapuradafinal=None,
                )
            )
        elif ts == datetime(2025, 8, 1, 4, 30):
            # Comando de corte total (val_geracaolimitada = 0.0)
            rows.append(
                _ons_row(
                    id_subsistema="NE", nom_subsistema="NORDESTE", id_ons="CJU_BABAB",
                    din_instante=ts, val_geracao=0.0, val_geracaolimitada=0.0,
                    val_geracaoreferenciafinal=50.0, cod_razaorestricao="ENE",
                    val_geracaonaorealizadaapuradafinal=50.0,
                )
            )
        elif 18 <= ts.hour <= 22:
            rows.append(
                _ons_row(
                    id_subsistema="NE", nom_subsistema="NORDESTE", id_ons="CJU_BABAB",
                    din_instante=ts, val_geracao=50.0, val_geracaolimitada=50.0,
                    val_geracaoreferenciafinal=90.0, cod_razaorestricao="ENE",
                    val_geracaonaorealizadaapuradafinal=40.0,
                )
            )
        else:
            rows.append(
                _ons_row(
                    id_subsistema="NE", nom_subsistema="NORDESTE", id_ons="CJU_BABAB",
                    din_instante=ts, val_geracao=60.0,
                )
            )

        # CJU_EOL_N (N): testa hora com lacuna total em todo o subsistema (2025-08-02 15:00/15:30)
        if ts in {datetime(2025, 8, 2, 15, 0), datetime(2025, 8, 2, 15, 30)}:
            rows.append(
                _ons_row(
                    id_subsistema="N", nom_subsistema="NORTE", id_ons="CJU_EOL_N",
                    din_instante=ts, val_geracao=22.0, val_geracaolimitada=15.0,
                    val_geracaoreferenciafinal=None, cod_razaorestricao="CNF",
                    val_geracaonaorealizadaapuradafinal=None,
                )
            )
        elif ts.hour in {19, 20}:
            rows.append(
                _ons_row(
                    id_subsistema="N", nom_subsistema="NORTE", id_ons="CJU_EOL_N",
                    din_instante=ts, val_geracao=25.0, val_geracaolimitada=25.0,
                    val_geracaoreferenciafinal=35.0, cod_razaorestricao="CNF",
                    val_geracaonaorealizadaapuradafinal=10.0,
                )
            )
        else:
            rows.append(
                _ons_row(
                    id_subsistema="N", nom_subsistema="NORTE", id_ons="CJU_EOL_N",
                    din_instante=ts, val_geracao=30.0,
                )
            )

        # CJU_EOL_SE (SE): CEG preenchido (permanece apenas até a Silver)
        if ts.hour in {18, 19}:
            rows.append(
                _ons_row(
                    id_subsistema="SE", nom_subsistema="SUDESTE", id_ons="CJU_EOL_SE",
                    din_instante=ts, val_geracao=18.0, val_geracaolimitada=18.0,
                    val_geracaoreferenciafinal=26.0, cod_razaorestricao="REL",
                    val_geracaonaorealizadaapuradafinal=8.0, ceg="EOL.CV.MG.000001-1",
                )
            )
        else:
            rows.append(
                _ons_row(
                    id_subsistema="SE", nom_subsistema="SUDESTE", id_ons="CJU_EOL_SE",
                    din_instante=ts, val_geracao=20.0, ceg="EOL.CV.MG.000001-1",
                )
            )

        # CJU_EOL_S (S): corte zero no mês inteiro (pld_medio_cortado_rs_mwh = NULL)
        rows.append(
            _ons_row(
                id_subsistema="S", nom_subsistema="SUL", id_ons="CJU_EOL_S",
                din_instante=ts, val_geracao=40.0,
            )
        )
    return rows


def _build_ufv_2025_08() -> list[tuple[Any, ...]]:
    rows: list[tuple[Any, ...]] = []
    for ts in _iter_slots(_month_days(2025, 8)):
        # Apenas NE e SE (como na spike real); pico de corte no vale solar do meio-dia
        for sigla, nome, asset in (
            ("NE", "NORDESTE", "CJU_UFV_NE"),
            ("SE", "SUDESTE", "CJU_UFV_SE"),
        ):
            if 10 <= ts.hour <= 15:
                rows.append(
                    _ons_row(
                        id_subsistema=sigla, nom_subsistema=nome, id_ons=asset,
                        din_instante=ts, val_geracao=35.0, val_geracaolimitada=35.0,
                        val_geracaoreferenciafinal=85.0, cod_razaorestricao="ENE",
                        val_geracaonaorealizadaapuradafinal=50.0,
                    )
                )
            else:
                gen = 15.0 if 6 <= ts.hour <= 17 else 0.0
                rows.append(
                    _ons_row(
                        id_subsistema=sigla, nom_subsistema=nome, id_ons=asset,
                        din_instante=ts, val_geracao=gen,
                    )
                )
    return rows


def _build_eol_2026_12_open() -> list[tuple[Any, ...]]:
    rows: list[tuple[Any, ...]] = []
    open_days = [date(2026, 12, 1), date(2026, 12, 2)]
    for ts in _iter_slots(open_days):
        if ts.hour == 20:
            rows.append(
                _ons_row(
                    id_subsistema="NE", nom_subsistema="NORDESTE", id_ons="CJU_BABAB",
                    din_instante=ts, val_geracao=40.0, val_geracaolimitada=40.0,
                    val_geracaoreferenciafinal=58.0, cod_razaorestricao="ENE",
                    val_geracaonaorealizadaapuradafinal=18.0,
                )
            )
        else:
            rows.append(
                _ons_row(
                    id_subsistema="NE", nom_subsistema="NORDESTE", id_ons="CJU_BABAB",
                    din_instante=ts, val_geracao=50.0,
                )
            )
    return rows


def generate_dbt_fixtures(output_dir: Path = DEFAULT_FIXTURES_DIR) -> Path:
    raw_dir = output_dir / "raw"
    ons_files: list[tuple[SourceName, str, str, list[tuple[Any, ...]]]] = [
        (
            "ons_eol", "2024-03", "RESTRICAO_COFF_EOLICA_2024_03.parquet",
            _build_eol_2024_03(),
        ),
        (
            "ons_eol", "2025-08", "RESTRICAO_COFF_EOLICA_2025_08.parquet",
            _build_eol_2025_08(),
        ),
        (
            "ons_ufv", "2025-08", "RESTRICAO_COFF_FOTOVOLTAICA_2025_08.parquet",
            _build_ufv_2025_08(),
        ),
        (
            "ons_eol", "2026-12", "RESTRICAO_COFF_EOLICA_2026_12.parquet",
            _build_eol_2026_12_open(),
        ),
    ]
    manifest_entries: list[dict[str, Any]] = []
    for source, comp, fname, rows in ons_files:
        target = raw_dir / source / comp / fname
        _write_ons_parquet(target, rows)
        spec = DATASET_SPECS[source]
        val = validate_with_duckdb(target, spec)
        manifest_entries.append({
            "run_id": "fixture-fatia-2",
            "source": source,
            "competencia": comp,
            "source_url": f"https://ons-aws-prod-opendata.s3.amazonaws.com/{spec.prefix_or_slug}{fname}",
            "remote_etag": "fixture-etag",
            "remote_last_modified": "Wed, 23 Dec 2026 13:33:33 GMT",
            "local_sha256": _sha256_file(target),
            "row_count": val.row_count,
            "schema_hash": val.schema_hash,
            "status": "ok",
            "fetched_at_utc": "2026-12-30T00:00:00Z",
        })

    ccee_files = [
        ("2024", _month_days(2024, 3), True),
        ("2025", _month_days(2025, 8), False),
        ("2026", [date(2026, 12, 1)], False),
    ]
    for year_str, days, pad in ccee_files:
        target = raw_dir / "ccee_pld" / year_str / f"pld_horario_{year_str}.csv"
        _write_ccee_csv(target, int(year_str), days, zero_pad_hour=pad)
        spec = DATASET_SPECS["ccee_pld"]
        val = validate_with_duckdb(target, spec)
        manifest_entries.append({
            "run_id": "fixture-fatia-2",
            "source": "ccee_pld",
            "competencia": year_str,
            "source_url": f"https://pda-download.ccee.org.br/fixture-{year_str}/content",
            "remote_etag": None,
            "remote_last_modified": None,
            "local_sha256": _sha256_file(target),
            "row_count": val.row_count,
            "schema_hash": val.schema_hash,
            "status": "ok",
            "fetched_at_utc": "2026-12-30T00:00:00Z",
        })

    manifest_path = output_dir / "manifest.jsonl"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in manifest_entries) + "\n",
        encoding="utf-8",
    )
    return manifest_path


if __name__ == "__main__":
    out = generate_dbt_fixtures()
    print(f"Fixtures geradas em {out}")
