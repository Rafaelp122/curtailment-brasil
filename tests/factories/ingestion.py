"""Factories puras para payloads ONS S3, CCEE CKAN, Parquet e CSV de teste."""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
from typing import Any

import duckdb

from ingestion.config import CCEE_ALLOWLIST_COLUMNS, ONS_ALLOWLIST_COLUMNS, Settings


def make_settings(tmp_path: Path, max_bytes: int = 1024 * 1024) -> Settings:
    return Settings(data_dir=tmp_path, raw_dir=tmp_path / "raw", max_bytes=max_bytes)


def make_s3_list_xml(
    keys: list[str], *, truncated: bool = False, next_token: str | None = None,
) -> bytes:
    contents = "".join(f"<Contents><Key>{k}</Key></Contents>" for k in keys)
    trunc = "true" if truncated else "false"
    tok = f"<NextContinuationToken>{next_token}</NextContinuationToken>" if next_token else ""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
        f"<IsTruncated>{trunc}</IsTruncated>{tok}{contents}</ListBucketResult>"
    ).encode()


def make_ccee_mirror_json(
    entries: dict[str, dict[str, Any]],
) -> bytes:
    return json.dumps({"arquivos": entries}).encode("utf-8")


def make_ccee_gz_entry(
    raw_bytes: bytes,
    *,
    release: str = "dados-2026-12",
    anexo: str | None = None,
    sha256: str | None = None,
) -> tuple[bytes, dict[str, Any]]:
    digest = hashlib.sha256(raw_bytes).hexdigest()
    gz_bytes = gzip.compress(raw_bytes, mtime=0)
    return gz_bytes, {
        "release": release,
        "anexo": anexo or f"pld_horario_2026.{digest[:12]}.csv.gz",
        "sha256": sha256 or digest,
        "bytes": len(raw_bytes),
    }


def make_ons_sql_exprs(overrides: dict[str, str] | None = None) -> str:
    defaults: dict[str, str] = {
        "id_subsistema": "'NE'",
        "nom_subsistema": "'NORDESTE'",
        "id_estado": "'BA'",
        "nom_estado": "'BAHIA'",
        "nom_usina": "'CJU_BABAB'",
        "id_ons": "'CJU_BABAB'",
        "ceg": "'-'",
        "din_instante": "TIMESTAMP '2025-08-01 00:00:00'",
        "val_geracao": "73.746::DOUBLE",
        "val_geracaolimitada": "20.0::DOUBLE",
        "val_disponibilidade": "80.0::DOUBLE",
        "val_geracaoreferencia": "75.0::DOUBLE",
        "val_geracaoreferenciafinal": "75.0::DOUBLE",
        "cod_razaorestricao": "'REL'",
        "cod_origemrestricao": "'LOC'",
        "dsc_restricao": "'teste'",
        "id_pontoconexao": "'P1'",
        "nom_pontoconexao": "'SE P1'",
        "nom_agenteoperador": "'AG1'",
        "val_geracaonaorealizadaapurada": "1.254::DOUBLE",
        "val_geracaonaorealizadaapuradafinal": "1.254::DOUBLE",
        "num_minutos_rel": "30::BIGINT",
        "num_minutos_cnf": "0::BIGINT",
        "num_minutos_ene": "0::BIGINT",
        "num_minutos_restricao": "30::BIGINT",
    }
    if overrides:
        defaults.update(overrides)
    return ", ".join(f"{defaults[c]} AS {c}" for c in ONS_ALLOWLIST_COLUMNS)


def make_ons_parquet(
    path: Path,
    *,
    overrides: dict[str, str] | None = None,
    extra_col: bool = False,
    empty: bool = False,
) -> Path:
    exprs = make_ons_sql_exprs(overrides)
    if extra_col:
        exprs = f"{exprs}, 'y' AS extra_col"
    where = "WHERE FALSE" if empty else ""
    con = duckdb.connect()
    try:
        con.execute(f"COPY (SELECT {exprs} {where}) TO '{path}' (FORMAT PARQUET)")
    finally:
        con.close()
    return path


def make_ccee_csv(rows: list[dict[str, str]] | None = None) -> bytes:
    header = ";".join(CCEE_ALLOWLIST_COLUMNS)
    data = rows if rows is not None else [
        {
            "MES_REFERENCIA": "202508",
            "SUBMERCADO": "NORDESTE",
            "PERIODO_COMERCIALIZACAO": "1",
            "DIA": "01",
            "HORA": "0",
            "PLD_HORA": "306.74",
        }
    ]
    lines = [header, *(";".join(r[c] for c in CCEE_ALLOWLIST_COLUMNS) for r in data)]
    return ("\n".join(lines) + "\n").encode("utf-8")
