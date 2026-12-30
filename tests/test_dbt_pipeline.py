"""Testes offline do pipeline dbt-duckdb, contratos ODCS, manifest e SCD2 ANEEL."""

from __future__ import annotations

import json
import os
import shutil
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest.mock import patch

import duckdb
import pytest
import yaml
from dbt.cli.main import dbtRunner, dbtRunnerResult

from ingestion.config import DATASET_SPECS
from ingestion.storage import validate_with_duckdb
from tests.factories.ingestion import make_ons_parquet

REPO_ROOT = Path(__file__).resolve().parents[1]
DBT_DIR = REPO_ROOT / "dbt"
FIXTURES_DBT = REPO_ROOT / "tests" / "fixtures" / "dbt"
CONTRACTS_DIR = REPO_ROOT / "docs" / "data" / "contracts"
FAKE_SHA = "a" * 64
FAKE_SCHEMA_HASH = "b" * 64

ODCS_TO_DUCKDB_TYPE: dict[str, str] = {
    "varchar(4)": "VARCHAR",
    "varchar(8)": "VARCHAR",
    "varchar(16)": "VARCHAR",
    "varchar(32)": "VARCHAR",
    "char(7)": "VARCHAR",
    "timestamp": "TIMESTAMP",
    "boolean": "BOOLEAN",
    "integer": "INTEGER",
    "double": "DOUBLE",
    "decimal(10,6)": "DECIMAL(10,6)",
    "decimal(18,2)": "DECIMAL(18,2)",
    "decimal(18,4)": "DECIMAL(18,4)",
    "decimal(18,6)": "DECIMAL(18,6)",
}


@contextmanager
def _dbt_env(db_path: Path):
    prev_cwd = Path.cwd()
    os.chdir(REPO_ROOT)
    try:
        with patch.dict(os.environ, {"DBT_DUCKDB_PATH": str(db_path)}):
            yield
    finally:
        os.chdir(prev_cwd)


def _copy_dbt_project(dest: Path) -> Path:
    shutil.copytree(DBT_DIR, dest, ignore=shutil.ignore_patterns("target", "logs", "dbt_packages"))
    return dest


def _run_dbt(args: list[str], *, db_path: Path, project_dir: Path) -> dbtRunnerResult:
    with _dbt_env(db_path):
        return dbtRunner().invoke(
            [*args, "--project-dir", str(project_dir), "--profiles-dir", str(project_dir)]
        )


def _result_statuses(res: dbtRunnerResult) -> dict[str, str]:
    statuses: dict[str, str] = {}
    if isinstance(res.result, list) or hasattr(res.result, "results"):
        items: Any = getattr(res.result, "results", res.result)
        for item in items:
            node = getattr(item, "node", None)
            name = getattr(node, "name", "")
            if name:
                statuses[name] = str(getattr(item, "status", ""))
    return statuses


@pytest.fixture(scope="module")
def built_duckdb(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path, Path]:
    work = tmp_path_factory.mktemp("dbt_work")
    proj = _copy_dbt_project(work / "dbt_proj")
    raw_copy = work / "raw"
    shutil.copytree(FIXTURES_DBT / "raw", raw_copy)
    manifest_copy = work / "manifest.jsonl"

    # Arquivo legado órfão na mesma pasta: inicialmente "ok", depois superado por "revised",
    # seguido por "skipped" e "quarantined" — apenas o "revised" deve ser lido.
    legacy_bad = raw_copy / "ons_eol" / "2025-08" / "RESTRICAO_COFF_EOLICA_2025_08_LEGACY.parquet"
    make_ons_parquet(
        legacy_bad,
        overrides={
            "id_ons": "'LEGACY_BAD'",
            "din_instante": "TIMESTAMP '2025-08-15 12:00:00'",
        },
    )

    base_lines = [
        json.loads(line)
        for line in (FIXTURES_DBT / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    real_eol_2025 = next(
        e for e in base_lines if e["source"] == "ons_eol" and e["competencia"] == "2025-08"
    )
    others = [
        e for e in base_lines if not (e["source"] == "ons_eol" and e["competencia"] == "2025-08")
    ]
    url_prefix = "https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/restricao_coff_eolica_tm"
    timeline = [
        *others,
        {
            **real_eol_2025,
            "source_url": f"{url_prefix}/{legacy_bad.name}",
            "local_sha256": FAKE_SHA,
            "row_count": 1,
            "status": "ok",
            "fetched_at_utc": "2026-12-29T00:00:00Z",
        },
        {
            **real_eol_2025,
            "status": "revised",
            "fetched_at_utc": "2026-12-30T00:00:00Z",
        },
        {
            **real_eol_2025,
            "source_url": f"{url_prefix}/{legacy_bad.name}",
            "status": "skipped",
            "fetched_at_utc": "2026-12-30T01:00:00Z",
        },
        {
            **real_eol_2025,
            "source_url": f"{url_prefix}/{legacy_bad.name}",
            "local_sha256": None,
            "row_count": None,
            "schema_hash": None,
            "status": "quarantined",
            "fetched_at_utc": "2026-12-30T02:00:00Z",
        },
    ]
    manifest_copy.write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in timeline) + "\n",
        encoding="utf-8",
    )

    db_path = work / "curtailment.duckdb"
    vars_json = json.dumps({"manifest_path": str(manifest_copy), "raw_dir": str(raw_copy)})
    res = _run_dbt(
        ["build", "--target", "ci", "--vars", vars_json], db_path=db_path, project_dir=proj
    )
    failed = {k: v for k, v in _result_statuses(res).items() if v not in {"pass", "success"}}
    assert res.success, f"dbt build falhou: exc={res.exception}, falhas={failed}"
    return db_path, manifest_copy, raw_copy


def test_dbt_fixtures_pass_ingestion_validation() -> None:
    manifest_lines = (FIXTURES_DBT / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    entries = [json.loads(line) for line in manifest_lines if line.strip()]
    assert len(entries) == 7
    for entry in entries:
        src = entry["source"]
        comp = entry["competencia"]
        spec = DATASET_SPECS[src]
        fname = (
            f"pld_horario_{comp}.csv"
            if src == "ccee_pld"
            else entry["source_url"].rsplit("/", 1)[-1]
        )
        path = FIXTURES_DBT / "raw" / src / comp / fname
        assert path.is_file(), f"Fixture ausente: {path}"
        val = validate_with_duckdb(path, spec)
        assert val.row_count == entry["row_count"]
        assert val.schema_hash == entry["schema_hash"]


def test_manifest_guided_read_prefers_revised_and_ignores_legacy(
    built_duckdb: tuple[Path, Path, Path],
) -> None:
    db_path, _, _ = built_duckdb
    # dbt-duckdb mantém handle read-write em cache no processo sob dbtRunner.
    con = duckdb.connect(str(db_path))
    try:
        count = con.execute(
            "SELECT COUNT(*) FROM gold.gold_curtailment_hourly WHERE id_ons = 'LEGACY_BAD'"
        ).fetchone()
        assert count == (0,)
        cju = con.execute(
            "SELECT COUNT(*) FROM gold.gold_curtailment_hourly WHERE id_ons = 'CJU_BABAB'"
        ).fetchone()
        assert cju is not None and cju[0] > 0
    finally:
        con.close()


def test_gold_curtailment_hourly_sttm_and_edge_cases(
    built_duckdb: tuple[Path, Path, Path],
) -> None:
    db_path, _, _ = built_duckdb
    con = duckdb.connect(str(db_path))
    try:
        cols = [r[0] for r in con.execute("DESCRIBE gold.gold_curtailment_hourly").fetchall()]
        assert "ceg" not in cols

        sttm_row = con.execute(
            """
            SELECT geracao_mwh_hora, corte_mwh_hora, n_telemetry_gap_slots,
                   pld_hora_rs_mwh, has_pld, valor_estimado_rs
            FROM gold.gold_curtailment_hourly
            WHERE fonte = 'EOL' AND id_ons = 'CJU_BABAB'
              AND data_hora_brt = TIMESTAMP '2025-08-01 00:00:00'
              AND cod_razaorestricao = 'REL'
            """
        ).fetchone()
        assert sttm_row == (
            Decimal("73.950500"),
            Decimal("54.149500"),
            0,
            Decimal("306.74"),
            True,
            Decimal("16609.82"),
        )

        full_gap = con.execute(
            """
            SELECT corte_mwh_hora, n_telemetry_gap_slots
            FROM gold.gold_curtailment_hourly
            WHERE id_ons = 'CJU_BABAB'
              AND data_hora_brt = TIMESTAMP '2025-08-01 01:00:00'
              AND cod_razaorestricao = 'ENE'
            """
        ).fetchone()
        assert full_gap == (None, 2)

        partial_gap = con.execute(
            """
            SELECT corte_mwh_hora, n_telemetry_gap_slots
            FROM gold.gold_curtailment_hourly
            WHERE id_ons = 'CJU_BABAB'
              AND data_hora_brt = TIMESTAMP '2025-08-01 02:00:00'
              AND cod_razaorestricao = 'ENE'
            """
        ).fetchone()
        assert partial_gap == (Decimal("10.000000"), 1)

        or_defensive = con.execute(
            """
            SELECT cod_razaorestricao, corte_mwh_hora
            FROM gold.gold_curtailment_hourly
            WHERE id_ons = 'CJU_BABAB'
              AND data_hora_brt = TIMESTAMP '2025-08-01 03:00:00'
              AND cod_razaorestricao = 'OUT'
            """
        ).fetchone()
        assert or_defensive == ("OUT", Decimal("2.000000"))

        par_row = con.execute(
            """
            SELECT corte_mwh_hora
            FROM gold.gold_curtailment_hourly
            WHERE id_ons = 'CJU_BABAB'
              AND data_hora_brt = TIMESTAMP '2025-08-01 03:00:00'
              AND cod_razaorestricao = 'PAR'
            """
        ).fetchone()
        assert par_row == (Decimal("3.000000"),)

        fallback_rows = con.execute(
            """
            SELECT cod_razaorestricao, corte_mwh_hora
            FROM gold.gold_curtailment_hourly
            WHERE id_ons = 'CJU_BABAB'
              AND data_hora_brt = TIMESTAMP '2025-08-01 04:00:00'
            ORDER BY cod_razaorestricao
            """
        ).fetchall()
        assert fallback_rows == [
            ("CNF", Decimal("25.000000")),
            ("ENE", Decimal("25.000000")),
        ]

        open_counts = con.execute(
            """
            SELECT has_pld, COUNT(*)
            FROM gold.gold_curtailment_hourly
            WHERE strftime(data_hora_brt, '%Y-%m') = '2026-12'
            GROUP BY has_pld
            ORDER BY has_pld
            """
        ).fetchall()
        assert open_counts == [(False, 24), (True, 24)]
    finally:
        con.close()


def test_gold_aggregation_error_windows_covar_and_zero_cut(
    built_duckdb: tuple[Path, Path, Path],
) -> None:
    db_path, _, _ = built_duckdb
    con = duckdb.connect(str(db_path))
    try:
        rows = con.execute(
            """
            SELECT janela_tipo, competencia, id_subsistema, fonte, n_horas,
                   corte_mwh, pld_medio_cortado_rs_mwh, covar_pop_c_p,
                   eps_perfil_rs, n_telemetry_gap_slots
            FROM gold.gold_aggregation_error
            ORDER BY competencia, fonte, id_subsistema
            """
        ).fetchall()
        by_key = {(r[0], r[1], r[2], r[3]): r for r in rows}

        assert ("eol_historico", "2024-03", "NE", "EOL") in by_key
        assert ("dual_source", "2025-08", "NE", "EOL") in by_key
        assert ("dual_source", "2025-08", "N", "UFV") not in by_key
        assert ("dual_source", "2025-08", "S", "UFV") not in by_key

        eol_n = by_key[("dual_source", "2025-08", "N", "EOL")]
        assert eol_n[4] == 744
        assert eol_n[9] == 2

        eol_s = by_key[("dual_source", "2025-08", "S", "EOL")]
        assert eol_s[5] == Decimal("0.0000")
        assert eol_s[6] is None

        ufv_ne = by_key[("dual_source", "2025-08", "NE", "UFV")]
        assert ufv_ne[7] < 0
        assert ufv_ne[8] > Decimal("0.00")

        eol_ne = by_key[("dual_source", "2025-08", "NE", "EOL")]
        assert eol_ne[7] > 0
        assert eol_ne[8] < Decimal("0.00")
    finally:
        con.close()


def test_odcs_contracts_schema_types_and_quality(
    built_duckdb: tuple[Path, Path, Path],
) -> None:
    db_path, _, _ = built_duckdb
    con = duckdb.connect(str(db_path))
    try:
        for contract_file in (
            "gold-curtailment-hourly.odcs.yaml",
            "gold-aggregation-error.odcs.yaml",
        ):
            doc = yaml.safe_load((CONTRACTS_DIR / contract_file).read_text(encoding="utf-8"))
            table_def = doc["schema"][0]
            physical = table_def["physicalName"]
            expected_cols = [p["name"] for p in table_def["properties"]]
            actual_desc = con.execute(f"DESCRIBE {physical}").fetchall()
            assert [r[0] for r in actual_desc] == expected_cols
            actual_types = {r[0]: str(r[1]).upper() for r in actual_desc}

            for prop in table_def["properties"]:
                col_name = prop["name"]
                expected_type = ODCS_TO_DUCKDB_TYPE[str(prop["physicalType"]).lower()]
                assert actual_types[col_name] == expected_type, f"Tipo divergente: {col_name}"
                if prop.get("required"):
                    null_cnt = con.execute(
                        f"SELECT COUNT(*) FROM {physical} WHERE {col_name} IS NULL"
                    ).fetchone()
                    assert null_cnt == (0,), f"NULL inesperado em {physical}.{col_name}"
                for q in prop.get("quality", []):
                    if q.get("type") == "library" and q.get("metric") == "invalidValues":
                        allowed = tuple(q["arguments"]["validValues"])
                        placeholders = ", ".join("?" for _ in allowed)
                        bad_cnt = con.execute(
                            f"SELECT COUNT(*) FROM {physical} "
                            f"WHERE {col_name} IS NOT NULL AND {col_name} NOT IN ({placeholders})",
                            list(allowed),
                        ).fetchone()
                        assert bad_cnt == (q["mustBe"],), f"Domínio inválido em {col_name}"
            for rule in table_def.get("quality", []):
                if rule.get("type") == "sql":
                    res = con.execute(rule["query"]).fetchone()
                    assert res == (rule["mustBe"],), f"Falha SQL ODCS em {physical}: {rule}"
    finally:
        con.close()


def test_resolve_manifest_files_rejects_prod_defaults_and_unsafe_inputs(tmp_path: Path) -> None:
    proj = _copy_dbt_project(tmp_path / "dbt_neg")
    db_path = tmp_path / "neg.duckdb"

    # 1) target=prod sem --vars não pode cair silenciosamente em tests/fixtures
    res_prod = _run_dbt(
        ["compile", "--target", "prod", "--select", "stg_ons_curtailment"],
        db_path=db_path,
        project_dir=proj,
    )
    assert not res_prod.success

    # 2) Curinga glob em manifest_path deve ser bloqueado
    res_glob = _run_dbt(
        [
            "compile", "--target", "ci", "--select", "stg_ons_curtailment",
            "--vars", json.dumps({"manifest_path": "tests/fixtures/dbt/*.jsonl"}),
        ],
        db_path=db_path,
        project_dir=proj,
    )
    assert not res_glob.success

    # 3) Registro ok com local_sha256 inválido viola bronze_manifest e deve falhar
    bad_manifest = tmp_path / "bad_manifest.jsonl"
    bad_manifest.write_text(
        json.dumps({
            "run_id": "r1",
            "source": "ons_eol",
            "competencia": "2025-08",
            "source_url": "https://ons-aws-prod-opendata.s3.amazonaws.com/x/a.parquet",
            "local_sha256": "curto",
            "row_count": 1,
            "schema_hash": FAKE_SCHEMA_HASH,
            "status": "ok",
            "fetched_at_utc": "2026-12-30T00:00:00Z",
        }) + "\n",
        encoding="utf-8",
    )
    res_sha = _run_dbt(
        [
            "compile", "--target", "ci", "--select", "stg_ons_curtailment",
            "--vars", json.dumps({
                "manifest_path": str(bad_manifest),
                "raw_dir": str(FIXTURES_DBT / "raw"),
            }),
        ],
        db_path=db_path,
        project_dir=proj,
    )
    assert not res_sha.success


def test_null_geracao_restricted_never_converted_to_zero(tmp_path: Path) -> None:
    proj = _copy_dbt_project(tmp_path / "dbt_null_gen")
    raw_dir = tmp_path / "raw"
    eol_dir = raw_dir / "ons_eol" / "2025-08"
    ufv_dir = raw_dir / "ons_ufv" / "2025-08"
    eol_pq = eol_dir / "RESTRICAO_COFF_EOLICA_2025_08.parquet"
    ufv_pq = ufv_dir / "RESTRICAO_COFF_FOTOVOLTAICA_2025_08.parquet"
    eol_dir.mkdir(parents=True)
    ufv_dir.mkdir(parents=True)
    make_ons_parquet(
        eol_pq,
        overrides={
            "id_ons": "'CJU_NULL_GEN'",
            "val_geracao": "CAST(NULL AS DOUBLE)",
            "val_geracaolimitada": "10.0::DOUBLE",
            "val_geracaoreferenciafinal": "80.0::DOUBLE",
            "val_geracaonaorealizadaapuradafinal": "CAST(NULL AS DOUBLE)",
            "cod_razaorestricao": "'ENE'",
        },
    )
    make_ons_parquet(ufv_pq)
    manifest_p = tmp_path / "manifest.jsonl"
    entries = [
        {
            "run_id": "test-null-gen",
            "source": "ons_eol",
            "competencia": "2025-08",
            "source_url": f"https://ons-aws-prod-opendata.s3.amazonaws.com/x/{eol_pq.name}",
            "local_sha256": FAKE_SHA,
            "row_count": 1,
            "schema_hash": FAKE_SCHEMA_HASH,
            "status": "ok",
            "fetched_at_utc": "2026-12-30T00:00:00Z",
        },
        {
            "run_id": "test-null-gen",
            "source": "ons_ufv",
            "competencia": "2025-08",
            "source_url": f"https://ons-aws-prod-opendata.s3.amazonaws.com/x/{ufv_pq.name}",
            "local_sha256": FAKE_SHA,
            "row_count": 1,
            "schema_hash": FAKE_SCHEMA_HASH,
            "status": "ok",
            "fetched_at_utc": "2026-12-30T00:00:00Z",
        },
    ]
    manifest_p.write_text("\n".join(json.dumps(e) for e in entries) + "\n", encoding="utf-8")

    db_path = tmp_path / "null_gen.duckdb"
    vars_json = json.dumps({"manifest_path": str(manifest_p), "raw_dir": str(raw_dir)})
    res = _run_dbt(
        [
            "build", "--target", "ci",
            "--select", "stg_ons_curtailment", "assert_telemetry_gap_never_zeroed",
            "--vars", vars_json,
        ],
        db_path=db_path,
        project_dir=proj,
    )
    assert not res.success
    statuses = _result_statuses(res)
    assert statuses.get("assert_telemetry_gap_never_zeroed") == "pass"
    assert statuses.get("not_null_stg_ons_curtailment_geracao_mwh") == "fail"

    con = duckdb.connect(str(db_path))
    try:
        row = con.execute(
            """
            SELECT is_restricted, has_telemetry_gap, corte_mwh
            FROM silver.stg_ons_curtailment
            WHERE id_ons = 'CJU_NULL_GEN'
            """
        ).fetchone()
        assert row == (True, False, None)
    finally:
        con.close()


def test_snap_pld_limites_aneel_scd2_evolution(
    built_duckdb: tuple[Path, Path, Path], tmp_path: Path,
) -> None:
    built_path, manifest_copy, raw_copy = built_duckdb
    proj = _copy_dbt_project(tmp_path / "dbt_scd2")
    db_path = tmp_path / "scd2.duckdb"
    shutil.copy2(built_path, db_path)
    vars_json = json.dumps({"manifest_path": str(manifest_copy), "raw_dir": str(raw_copy)})

    # Reexecução idempotente sem mudança mantém 3 linhas ativas
    res_idem = _run_dbt(
        ["snapshot", "--target", "ci", "--vars", vars_json], db_path=db_path, project_dir=proj
    )
    assert res_idem.success, f"snapshot idempotente falhou: {res_idem.exception}"

    con = duckdb.connect(str(db_path))
    try:
        active = con.execute(
            "SELECT ano, dbt_valid_to IS NULL FROM snapshots.snap_pld_limites_aneel ORDER BY ano"
        ).fetchall()
        assert active == [(2024, True), (2025, True), (2026, True)]
    finally:
        con.close()

    # Altera o teto horário de 2026 no seed e reexecuta build -> SCD2 fecha versão antiga
    seed_csv = proj / "seeds" / "aneel_pld_limites.csv"
    seed_csv.write_text(
        seed_csv.read_text(encoding="utf-8").replace("1611.04", "1700.00"),
        encoding="utf-8",
    )
    res_upd = _run_dbt(
        [
            "build", "--target", "ci",
            "--select", "aneel_pld_limites", "snap_pld_limites_aneel",
            "--vars", vars_json,
        ],
        db_path=db_path,
        project_dir=proj,
    )
    assert res_upd.success, f"SCD2 build falhou: {res_upd.exception}"

    con = duckdb.connect(str(db_path))
    try:
        total = con.execute("SELECT COUNT(*) FROM snapshots.snap_pld_limites_aneel").fetchone()
        assert total == (4,)
        hist = con.execute(
            """
            SELECT pld_max_horario_rs_mwh, dbt_valid_to, dbt_valid_from
            FROM snapshots.snap_pld_limites_aneel
            WHERE ano = 2026
            ORDER BY dbt_valid_from
            """
        ).fetchall()
        assert len(hist) == 2
        assert hist[0][0] == Decimal("1611.04")
        assert hist[0][1] is not None
        assert hist[1][0] == Decimal("1700.00")
        assert hist[1][1] is None
        assert hist[0][1] == hist[1][2]
    finally:
        con.close()
