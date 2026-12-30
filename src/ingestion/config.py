"""Configuração via ambiente, allowlists de hosts e esquemas explícitos."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

SourceName = Literal["ons_eol", "ons_ufv", "ccee_pld"]
ALLOWED_HOSTS: frozenset[str] = frozenset({
    "ons-aws-prod-opendata.s3.amazonaws.com",
    "raw.githubusercontent.com",
    "github.com",
    "release-assets.githubusercontent.com",
    "objects.githubusercontent.com",
})

ONS_ALLOWLIST_COLUMNS: tuple[str, ...] = (
    "id_subsistema", "nom_subsistema", "id_estado", "nom_estado", "nom_usina",
    "id_ons", "ceg", "din_instante", "val_geracao", "val_geracaolimitada",
    "val_disponibilidade", "val_geracaoreferencia", "val_geracaoreferenciafinal",
    "cod_razaorestricao", "cod_origemrestricao", "dsc_restricao",
    "id_pontoconexao", "nom_pontoconexao", "nom_agenteoperador",
    "val_geracaonaorealizadaapurada", "val_geracaonaorealizadaapuradafinal",
    "num_minutos_rel", "num_minutos_cnf", "num_minutos_ene", "num_minutos_restricao",
)
CCEE_ALLOWLIST_COLUMNS: tuple[str, ...] = (
    "MES_REFERENCIA", "SUBMERCADO", "PERIODO_COMERCIALIZACAO", "DIA", "HORA", "PLD_HORA",
)


@dataclass(frozen=True, slots=True)
class DatasetSpec:
    name: SourceName
    portal: Literal["ons", "ccee"]
    file_format: Literal["parquet", "csv"]
    allowlist_columns: tuple[str, ...]
    prefix_or_slug: str
    filename_pattern: str


DATASET_SPECS: dict[SourceName, DatasetSpec] = {
    "ons_eol": DatasetSpec(
        "ons_eol", "ons", "parquet", ONS_ALLOWLIST_COLUMNS,
        "dataset/restricao_coff_eolica_tm/", r"RESTRICAO_COFF_EOLICA_(\d{4})_(\d{2})\.parquet$",
    ),
    "ons_ufv": DatasetSpec(
        "ons_ufv", "ons", "parquet", ONS_ALLOWLIST_COLUMNS,
        "dataset/restricao_coff_fotovoltaica_tm/",
        r"RESTRICAO_COFF_FOTOVOLTAICA_(\d{4})_(\d{2})\.parquet$",
    ),
    "ccee_pld": DatasetSpec(
        "ccee_pld", "ccee", "csv", CCEE_ALLOWLIST_COLUMNS,
        "pld_horario", r"^pld_horario_(\d{4})$",
    ),
}


@dataclass(frozen=True, slots=True)
class Settings:
    data_dir: Path
    raw_dir: Path
    timeout_s: float = 30.0
    max_retries: int = 3
    max_bytes: int = 50 * 1024 * 1024


def load_settings(data_dir: Path | None = None) -> Settings:
    base = data_dir if data_dir is not None else Path(os.getenv("CURTAILMENT_DATA_DIR", "data"))
    raw = Path(os.getenv("CURTAILMENT_RAW_DIR", str(base / "raw")))
    return Settings(
        data_dir=base,
        raw_dir=raw,
        timeout_s=float(os.getenv("CURTAILMENT_TIMEOUT_S", "30")),
        max_retries=int(os.getenv("CURTAILMENT_MAX_RETRIES", "3")),
        max_bytes=int(os.getenv("CURTAILMENT_MAX_BYTES", str(50 * 1024 * 1024))),
    )
