"""Armazenamento atômico, validação via DuckDB e quarentena."""

from __future__ import annotations

import gzip
import hashlib
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from ingestion.config import DatasetSpec
from ingestion.http import InvalidPayloadError, SecurityValidationError


@dataclass(frozen=True, slots=True)
class ValidationResult:
    row_count: int
    schema_hash: str


def resolve_safe_path(base_dir: Path, *parts: str) -> Path:
    base = base_dir.resolve()
    candidate = (base.joinpath(*parts)).resolve()
    if not candidate.is_relative_to(base):
        raise SecurityValidationError(f"Path traversal bloqueado: {parts}")
    return candidate


def validate_with_duckdb(file_path: Path, spec: DatasetSpec) -> ValidationResult:
    import duckdb  # dependência opcional [analytics] — mantém [project].dependencies enxuto

    con = duckdb.connect()
    try:
        escaped = str(file_path).replace("'", "''")
        if spec.file_format == "parquet":
            reader = f"read_parquet('{escaped}')"
        else:
            reader = f"read_csv('{escaped}', delim=';', header=true, all_varchar=true)"
        schema_rows = con.execute(f"DESCRIBE SELECT * FROM {reader}").fetchall()
        actual_cols = [str(row[0]) for row in schema_rows]
        if set(actual_cols) != set(spec.allowlist_columns) or len(actual_cols) != len(
            spec.allowlist_columns
        ):
            raise InvalidPayloadError(
                f"Schema fora da allowlist em {spec.name}: "
                f"extras={sorted(set(actual_cols) - set(spec.allowlist_columns))}, "
                f"ausentes={sorted(set(spec.allowlist_columns) - set(actual_cols))}"
            )
        count_row = con.execute(f"SELECT COUNT(*) FROM {reader}").fetchone()
        row_count = int(count_row[0]) if count_row else 0
        if row_count <= 0:
            raise InvalidPayloadError(f"Arquivo vazio (0 linhas) em {spec.name}")
        if spec.portal == "ons":
            for n_o, t_o, *_ in schema_rows:
                n, t = str(n_o), str(t_o).upper()
                bad_ts = n == "din_instante" and not t.startswith(("TIMESTAMP", "DATE"))
                ok_val = t.startswith(("DOUBLE", "FLOAT", "DECIMAL")) or t in {"BIGINT", "INTEGER"}
                bad_val = n.startswith("val_") and not ok_val
                bad_min = n.startswith("num_minutos_") and "INT" not in t
                if bad_ts or bad_val or bad_min:
                    raise InvalidPayloadError(f"Tipo inválido em {spec.name}.{n}: {t}")
        else:
            bad = con.execute(
                f"SELECT COUNT(*) FILTER (WHERE TRY_CAST(HORA AS INTEGER) IS NULL "
                f"OR TRY_CAST(HORA AS INTEGER) NOT BETWEEN 0 AND 23 "
                f"OR UPPER(TRIM(SUBMERCADO)) NOT IN ('NORTE','NORDESTE','SUDESTE','SUL') "
                f"OR TRY_CAST(PLD_HORA AS DOUBLE) IS NULL "
                f"OR NOT ISFINITE(TRY_CAST(PLD_HORA AS DOUBLE))) FROM {reader}"
            ).fetchone()
            if bad and int(bad[0]) > 0:
                raise InvalidPayloadError(f"Domínio inválido em {spec.name}: {int(bad[0])} linha")
        canonical = sorted((str(r[0]), str(r[1])) for r in schema_rows)
        schema_hash = hashlib.sha256(repr(canonical).encode("utf-8")).hexdigest()
        return ValidationResult(row_count=row_count, schema_hash=schema_hash)
    except InvalidPayloadError:
        raise
    except Exception as exc:
        raise InvalidPayloadError(f"Falha ao validar {file_path.name}: {exc}") from exc
    finally:
        con.close()


def quarantine_file(tmp_path: Path, quarantine_dir: Path, source: str, competencia: str) -> Path:
    dest = resolve_safe_path(quarantine_dir, source, f"{competencia}-{tmp_path.name}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if tmp_path.exists():
        shutil.move(str(tmp_path), str(dest))
    return dest


def atomic_replace(tmp_path: Path, final_path: Path) -> None:
    final_path.parent.mkdir(parents=True, exist_ok=True)
    os.replace(tmp_path, final_path)


def gunzip_bounded(gz_path: Path, dest_path: Path, max_bytes: int) -> str:
    hasher, total = hashlib.sha256(), 0
    try:
        with gzip.open(gz_path, "rb") as src, dest_path.open("wb") as dst:
            while chunk := src.read(65536):
                total += len(chunk)
                if total > max_bytes:
                    raise InvalidPayloadError(f"Gzip descomprimido excedeu max_bytes={max_bytes}")
                hasher.update(chunk)
                dst.write(chunk)
    except InvalidPayloadError:
        dest_path.unlink(missing_ok=True)
        raise
    except (OSError, EOFError) as exc:
        dest_path.unlink(missing_ok=True)
        raise InvalidPayloadError(f"Gzip inválido em {gz_path.name}: {exc}") from exc
    return hasher.hexdigest()
