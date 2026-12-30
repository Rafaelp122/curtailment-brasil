"""Testes offline do pipeline de verificação e exportação de Release (Fatia 3)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from unittest.mock import patch

import duckdb
import pytest
from dbt.cli.main import dbtRunner

REPO_ROOT = Path(__file__).resolve().parents[1]
DBT_DIR = REPO_ROOT / "dbt"
FIXTURES_DBT = REPO_ROOT / "tests" / "fixtures" / "dbt"


def _load_publish_module() -> Any:
    script = REPO_ROOT / "scripts" / "publish_pipeline.py"
    spec = importlib.util.spec_from_file_location("publish_pipeline", script)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


publish_pipeline = _load_publish_module()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@contextmanager
def _dbt_env(db_path: Path):
    prev_cwd = Path.cwd()
    os.chdir(REPO_ROOT)
    try:
        with patch.dict(os.environ, {"DBT_DUCKDB_PATH": str(db_path)}):
            yield
    finally:
        os.chdir(prev_cwd)


def test_verify_raw_ok_and_error_cases(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    raw_dir = data_dir / "raw"
    shutil.copytree(FIXTURES_DBT / "raw", raw_dir)
    manifest_path = data_dir / "manifest.jsonl"
    shutil.copy2(FIXTURES_DBT / "manifest.jsonl", manifest_path)

    info = publish_pipeline.verify_raw(data_dir, raw_dir)
    assert info["verified_files"] == 7

    # 1) Quarentena na run ativa bloqueia publicação
    entries = [
        json.loads(line)
        for line in manifest_path.read_text(encoding="utf-8").splitlines()
    ]
    entries.append({
        **entries[0],
        "run_id": "run-fail",
        "status": "quarantined",
        "local_sha256": None,
        "row_count": None,
        "schema_hash": None,
    })
    manifest_path.write_text("\n".join(json.dumps(e) for e in entries) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="quarentena"):
        publish_pipeline.verify_raw(data_dir, raw_dir, run_id="run-fail")

    # 2) Renomeação remota com status=skipped na run ativa bloqueia antes do dbt
    entries[-1] = {
        **entries[0],
        "run_id": "run-rename",
        "status": "skipped",
        "source_url": entries[0]["source_url"].replace(".parquet", "_RENAMED.parquet"),
    }
    manifest_path.write_text("\n".join(json.dumps(e) for e in entries) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Renomeação remota"):
        publish_pipeline.verify_raw(data_dir, raw_dir, run_id="run-rename")

    # 3) Corrupção de bytes em disco é detectada pelo SHA-256
    ccee_2026 = raw_dir / "ccee_pld" / "2026" / "pld_horario_2026.csv"
    ccee_2026.write_text(ccee_2026.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        publish_pipeline.verify_raw(data_dir, raw_dir, run_id="fixture-fatia-2")


def test_export_release_parquets_checksums_and_summary(tmp_path: Path) -> None:
    proj = tmp_path / "dbt_proj"
    shutil.copytree(DBT_DIR, proj, ignore=shutil.ignore_patterns("target", "logs", "dbt_packages"))
    data_dir = tmp_path / "data"
    raw_dir = data_dir / "raw"
    shutil.copytree(FIXTURES_DBT / "raw", raw_dir)
    manifest_path = data_dir / "manifest.jsonl"
    shutil.copy2(FIXTURES_DBT / "manifest.jsonl", manifest_path)
    db_path = data_dir / "curtailment.duckdb"

    vars_json = json.dumps({"manifest_path": str(manifest_path), "raw_dir": str(raw_dir)})
    with _dbt_env(db_path):
        res = dbtRunner().invoke([
            "build", "--target", "prod", "--vars", vars_json,
            "--project-dir", str(proj), "--profiles-dir", str(proj),
        ])
    assert res.success, f"dbt build prod falhou: {res.exception}"

    out_dir = tmp_path / "release"
    # dbt-duckdb mantém handle read-write em cache sob dbtRunner no mesmo processo.
    info = publish_pipeline.export_release(
        db_path, data_dir, out_dir, tag="data-v2026-12-30", read_only=False
    )
    assert info["tag"] == "data-v2026-12-30"
    assert info["hourly_rows"] > 0
    assert info["error_rows"] == 8
    assert info["revision_count"] == 0

    sums = (out_dir / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    # Sem revisões: audit_revisions.jsonl (0 bytes) é omitido (GitHub rejeita HTTP 400).
    assert len(sums) == 3
    assert not (out_dir / "audit_revisions.jsonl").exists()
    for line in sums:
        expected_hash, name = line.split("  ", 1)
        assert _sha256(out_dir / name) == expected_hash

    summary = (out_dir / "release_summary.md").read_text(encoding="utf-8")
    assert "data-v2026-12-30" in summary
    assert "dual_source" in summary
    assert "eol_historico" in summary
    assert "ESS" in summary

    report_out = tmp_path / "analysis" / "README.md"
    rep_info = publish_pipeline.render_report(out_dir, tag="data-v2026-12-30", out_path=report_out)
    assert rep_info["committed"] == 7
    report_md = report_out.read_text(encoding="utf-8")
    assert "data-v2026-12-30" in report_md
    assert "dual_source" in report_md
    assert "eol_historico" in report_md
    assert "xychart-beta" in report_md
    assert "RO-AO.BR.13" in report_md
    assert "sha256sum -c SHA256SUMS.txt" in report_md
    assert "ESS" in report_md
    assert "PAR" in report_md
    assert "[ABERTO]" not in report_md

    out_dir_rev = tmp_path / "release_with_rev"
    (data_dir / "audit_revisions.jsonl").write_text(
        json.dumps({"run_id": "r2", "source": "ccee_pld", "competencia": "2026"}) + "\n",
        encoding="utf-8",
    )
    info_rev = publish_pipeline.export_release(
        db_path, data_dir, out_dir_rev, tag="data-v2026-12-31", read_only=False
    )
    assert info_rev["revision_count"] == 1
    assert (out_dir_rev / "audit_revisions.jsonl").is_file()
    sums_rev = (out_dir_rev / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    assert len(sums_rev) == 4

    con = duckdb.connect(str(db_path))
    try:
        pq = str(out_dir / "gold_aggregation_error.parquet").replace("'", "''")
        cnt = con.execute(f"SELECT COUNT(*) FROM read_parquet('{pq}')").fetchone()
        assert cnt == (8,)
    finally:
        con.close()
